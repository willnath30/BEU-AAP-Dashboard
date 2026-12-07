"""
refresh_all.py
--------------
One-click & automated monthly pipeline runner for Opsi A (Staging Live Refresh):
  1. Fetch latest monthly domestic traffic data from Kemenhub DJPU (BEJ & AAP, 2023..current month)
     — Automatically picks up new completed months AND any retroactive corrections by DJPU.
  2. Build Golden Star Schema CSVs & Power BI Excel workbook (applying UPBU overrides if present).
  3. Run all 22 automated verification checks.
  4. Append structured run history to data/audit/refresh_history.log.

Usage:
    python src/refresh_all.py
    python src/refresh_all.py --include-intl
"""

from __future__ import annotations

import argparse
import datetime as dt
import subprocess
import sys
import time
from pathlib import Path


def run_step(title: str, cmd: list[str], log_lines: list[str]) -> tuple[bool, str]:
    banner = f"\n{'=' * 65}\n[STEP] {title}\n{'=' * 65}"
    print(banner)
    log_lines.append(banner)

    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res.stdout:
        print(res.stdout, end="")
        log_lines.append(res.stdout.rstrip())
    if res.stderr:
        print(res.stderr, end="", file=sys.stderr)
        log_lines.append("[STDERR] " + res.stderr.rstrip())

    if res.returncode != 0:
        err = f"[FAILED] {title} exited with code {res.returncode}"
        print(err, file=sys.stderr)
        log_lines.append(err)
        return False, err

    return True, "OK"


def write_history_log(log_path: Path, started_at: dt.datetime, duration_s: float, status: str, lines: list[str]) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    header = (
        f"\n{'#' * 75}\n"
        f"RUN_TIMESTAMP : {started_at.isoformat(timespec='seconds')}\n"
        f"STATUS        : {status}\n"
        f"DURATION_SEC  : {duration_s:.1f}\n"
        f"{'#' * 75}\n"
    )
    with log_path.open("a", encoding="utf-8") as f:
        f.write(header)
        f.write("\n".join(lines) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Refresh & verify Berau (BEJ) + Samarinda (AAP) live cargo dataset.")
    parser.add_argument(
        "--include-intl",
        action="store_true",
        help="Also query international category (default: domestik only for faster monthly refresh)",
    )
    parser.add_argument("--start-year", type=int, default=2023, help="Start year for DJPU fetch (default: 2023)")
    args = parser.parse_args()

    src_dir = Path(__file__).resolve().parent
    project_root = src_dir.parent
    log_path = project_root / "data" / "audit" / "refresh_history.log"
    py = sys.executable

    started_at = dt.datetime.now(dt.timezone.utc)
    t0 = time.monotonic()
    log_lines: list[str] = []

    fetch_cmd = [
        py,
        str(src_dir / "fetch_djpu_raw.py"),
        "--start-year",
        str(args.start_year),
        "--workers",
        "6",
    ]
    if not args.include_intl:
        fetch_cmd.extend(["--categories", "domestik"])

    steps = [
        ("1/3 Fetch live monthly data from Kemenhub DJPU (BEJ & AAP)", fetch_cmd),
        ("2/3 Build Golden Dataset (CSV Star Schema + Power BI Excel)", [py, str(src_dir / "build_golden_dataset.py")]),
        ("3/3 Verify dataset schema & reconciliation integrity", [py, str(src_dir / "verify_dataset.py")]),
    ]

    for title, cmd in steps:
        ok, _ = run_step(title, cmd, log_lines)
        if not ok:
            write_history_log(log_path, started_at, time.monotonic() - t0, "FAILED", log_lines)
            return 1

    elapsed = time.monotonic() - t0
    done_msg = f"\n[SUCCESS] Live dataset refreshed & verified in {elapsed:.1f}s. Log: {log_path}"
    print(done_msg)
    log_lines.append(done_msg)
    write_history_log(log_path, started_at, elapsed, "SUCCESS", log_lines)
    return 0


if __name__ == "__main__":
    sys.exit(main())
