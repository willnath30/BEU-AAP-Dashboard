"""
fetch_djpu_raw.py
-----------------
Live data extractor for Indonesia DGCA (Direktorat Jenderal Perhubungan Udara / Kemenhub DJPU)
monthly airport traffic statistics from:
    https://hubud.kemenhub.go.id/lalu-lintas?bandara={IATA}&category={cat}&period={YYYY-MM}

Targets:
- BEJ : Bandara Kalimarau, Kabupaten Berau (Primary subject)
- AAP : Bandara Aji Pangeran Tumenggung Pranoto, Samarinda (Benchmark)

Outputs:
- Raw monthly records (CSV & JSON) with ingestion timestamp, exact source URL,
  and raw metrics in kg / counts for both Datang (Inbound) and Berangkat (Outbound).

Usage:
    python src/fetch_djpu_raw.py --start-year 2022 --end-year 2026
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import datetime as dt
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup

BASE_URL = "https://hubud.kemenhub.go.id/lalu-lintas"
DEFAULT_AIRPORTS = ["BEJ", "AAP"]
DEFAULT_CATEGORIES = ["domestik", "internasional"]
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7",
}


def parse_number(text: str) -> int | None:
    """Parse formatted integer strings like '107,909' or '1.234' or '-' safely."""
    cleaned = text.strip()
    if not cleaned or cleaned in {"-", "N/A", "null", "None"}:
        return None
    # Remove thousands separators (commas, dots, spaces)
    digits = re.sub(r"[^\d\-]", "", cleaned)
    if not digits or digits == "-":
        return None
    try:
        return int(digits)
    except ValueError:
        return None


def parse_djpu_table(html: str) -> dict[str, dict[str, int | None]] | None:
    """Extract the Datang/Berangkat breakdown table from DJPU HTML."""
    soup = BeautifulSoup(html, "html.parser")
    tables = soup.find_all("table")
    target_table = None
    for tbl in tables:
        header_cells = [th.get_text(" ", strip=True).lower() for th in tbl.find_all("th")]
        if any("datang" in h for h in header_cells) and any("berangkat" in h for h in header_cells):
            target_table = tbl
            break

    if target_table is None:
        return None

    metrics: dict[str, dict[str, int | None]] = {}
    for tr in target_table.find_all("tr"):
        cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
        if len(cells) < 3:
            continue
        label = cells[0].lower()
        if not label or label in {"datang", "berangkat", "komponen", "uraian"}:
            continue

        key = None
        if "pesawat" in label:
            key = "flights"
        elif "transit" in label:
            key = "passengers_transit"
        elif "penumpang" in label:
            key = "passengers"
        elif "kargo" in label or "barang" in label:
            key = "cargo_kg"
        elif "bagasi" in label:
            key = "baggage_kg"
        elif "pos" in label:
            key = "mail_kg"

        if key:
            metrics[key] = {
                "datang": parse_number(cells[1]),
                "berangkat": parse_number(cells[2]),
            }

    return metrics if metrics else None


def fetch_single_period(
    airport: str,
    category: str,
    year: int,
    month: int,
    max_retries: int = 3,
    timeout: int = 25,
) -> dict[str, Any]:
    """Fetch and parse one (airport, category, YYYY-MM) page from DJPU."""
    period = f"{year:04d}-{month:02d}"
    params = {"bandara": airport, "category": category, "period": period}
    url = f"{BASE_URL}?bandara={airport}&category={category}&period={period}"
    fetched_at = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")

    last_error = None
    for attempt in range(1, max_retries + 1):
        try:
            resp = requests.get(BASE_URL, params=params, headers=HEADERS, timeout=timeout)
            if resp.status_code == 200:
                parsed = parse_djpu_table(resp.text)
                if parsed is None:
                    return {
                        "airport": airport,
                        "category": category,
                        "year": year,
                        "month": month,
                        "period": period,
                        "status": "NO_TABLE",
                        "http_status": 200,
                        "source_url": url,
                        "fetched_at_utc": fetched_at,
                        "metrics": {},
                        "error": None,
                    }
                return {
                    "airport": airport,
                    "category": category,
                    "year": year,
                    "month": month,
                    "period": period,
                    "status": "OK",
                    "http_status": 200,
                    "source_url": url,
                    "fetched_at_utc": fetched_at,
                    "metrics": parsed,
                    "error": None,
                }
            last_error = f"HTTP {resp.status_code}"
        except requests.RequestException as exc:
            last_error = str(exc)

        if attempt < max_retries:
            time.sleep(1.5 * attempt)

    return {
        "airport": airport,
        "category": category,
        "year": year,
        "month": month,
        "period": period,
        "status": "ERROR",
        "http_status": None,
        "source_url": url,
        "fetched_at_utc": fetched_at,
        "metrics": {},
        "error": last_error,
    }


def flatten_record(rec: dict[str, Any]) -> dict[str, Any]:
    """Flatten nested metrics into tabular CSV columns."""
    m = rec.get("metrics") or {}

    def get_val(metric: str, direction: str) -> int | None:
        return m.get(metric, {}).get(direction)

    return {
        "airport_code": rec["airport"],
        "category": rec["category"],
        "year": rec["year"],
        "month": rec["month"],
        "period": rec["period"],
        "fetch_status": rec["status"],
        "flights_datang": get_val("flights", "datang"),
        "flights_berangkat": get_val("flights", "berangkat"),
        "passengers_datang": get_val("passengers", "datang"),
        "passengers_berangkat": get_val("passengers", "berangkat"),
        "passengers_transit_datang": get_val("passengers_transit", "datang"),
        "passengers_transit_berangkat": get_val("passengers_transit", "berangkat"),
        "cargo_kg_datang": get_val("cargo_kg", "datang"),
        "cargo_kg_berangkat": get_val("cargo_kg", "berangkat"),
        "baggage_kg_datang": get_val("baggage_kg", "datang"),
        "baggage_kg_berangkat": get_val("baggage_kg", "berangkat"),
        "mail_kg_datang": get_val("mail_kg", "datang"),
        "mail_kg_berangkat": get_val("mail_kg", "berangkat"),
        "source_url": rec["source_url"],
        "fetched_at_utc": rec["fetched_at_utc"],
        "error": rec["error"] or "",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch monthly airport traffic data from Kemenhub DJPU.")
    parser.add_argument("--airports", nargs="+", default=DEFAULT_AIRPORTS, help="IATA codes (default: BEJ AAP)")
    parser.add_argument(
        "--categories",
        nargs="+",
        default=DEFAULT_CATEGORIES,
        help="Traffic categories (default: domestik internasional)",
    )
    parser.add_argument("--start-year", type=int, default=2022, help="Start year (inclusive)")
    parser.add_argument("--end-year", type=int, default=dt.date.today().year, help="End year (inclusive)")
    parser.add_argument("--end-month", type=int, default=dt.date.today().month, help="Last month for end-year")
    parser.add_argument("--workers", type=int, default=6, help="Concurrent HTTP workers (default: 6)")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path(__file__).resolve().parent.parent / "data" / "raw",
        help="Directory for raw CSV/JSON outputs",
    )
    args = parser.parse_args()

    tasks: list[tuple[str, str, int, int]] = []
    for airport in args.airports:
        for cat in args.categories:
            for year in range(args.start_year, args.end_year + 1):
                max_m = args.end_month if year == args.end_year else 12
                for month in range(1, max_m + 1):
                    tasks.append((airport, cat, year, month))

    print(f"[DJPU] Fetching {len(tasks)} airport-category-month pages ({args.airports}, {args.start_year}-{args.end_year})...")
    results: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as executor:
        future_map = {
            executor.submit(fetch_single_period, a, c, y, m): (a, c, y, m)
            for (a, c, y, m) in tasks
        }
        done_count = 0
        for fut in concurrent.futures.as_completed(future_map):
            rec = fut.result()
            results.append(rec)
            done_count += 1
            if done_count % 24 == 0 or done_count == len(tasks):
                print(f"  Progress: {done_count}/{len(tasks)} completed")

    results.sort(key=lambda r: (r["airport"], r["category"], r["year"], r["month"]))

    args.output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = args.output_dir / "djpu_raw_monthly.csv"
    json_path = args.output_dir / "djpu_raw_monthly.json"

    flat_rows = [flatten_record(r) for r in results]
    fieldnames = list(flat_rows[0].keys()) if flat_rows else []

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(flat_rows)

    with json_path.open("w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    ok_count = sum(1 for r in results if r["status"] == "OK")
    no_table = sum(1 for r in results if r["status"] == "NO_TABLE")
    err_count = sum(1 for r in results if r["status"] == "ERROR")
    print(f"[DJPU] Done. OK={ok_count}, NO_TABLE={no_table}, ERROR={err_count}")
    print(f"[DJPU] Saved CSV : {csv_path}")
    print(f"[DJPU] Saved JSON: {json_path}")
    return 0 if err_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
