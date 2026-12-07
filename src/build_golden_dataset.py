"""
build_golden_dataset.py
-----------------------
Offline ETL & Golden Record resolver for the Berau (BEJ) & Samarinda (AAP)
Air Cargo Feasibility Study Power BI dataset.

Precedence hierarchy (Source of Truth):
    1. UPBU_OFFICIAL : Official reconciled monthly files from BLU UPBU (data/override/upbu_official_override.csv)
    2. DJPU_LIVE     : Official monthly traffic feed from Kemenhub DJPU (data/raw/djpu_raw_monthly.csv)

Annual audited benchmarks (BPS STU Kaltim, UPBU Annual, Satu Data Berau) are reconciled
separately into reconciliation_annual_audit.csv without fabricating synthetic monthly rows.

Outputs (in data/curated/ & data/audit/):
    - fact_cargo_monthly_golden.csv     (Long format for Power BI Star Schema)
    - fact_cargo_monthly_wide.csv       (Wide format for quick tabular audit)
    - dim_airport.csv                   (BEJ & AAP metadata + FS thresholds)
    - dim_date.csv                      (Continuous daily calendar 2022-01-01 to 2026-12-31)
    - dim_source.csv                    (Source metadata & tier hierarchy)
    - dim_event_annotations.csv         (Operational & regulatory milestones)
    - reconciliation_annual_audit.csv   (Annual cross-source reconciliation)
    - berau_cargo_powerbi_dataset.xlsx  (Multi-sheet Excel workbook ready for Power BI)
    - data/audit/data_audit_log.json    (Internal analyst DQ log)
    - data/audit/dq_monthly_flags.csv   (Internal analyst monthly diagnostics)
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd


MONTH_NAMES_ID = {
    1: ("Januari", "Jan"),
    2: ("Februari", "Feb"),
    3: ("Maret", "Mar"),
    4: ("April", "Apr"),
    5: ("Mei", "Mei"),
    6: ("Juni", "Jun"),
    7: ("Juli", "Jul"),
    8: ("Agustus", "Ags"),
    9: ("September", "Sep"),
    10: ("Oktober", "Okt"),
    11: ("November", "Nov"),
    12: ("Desember", "Des"),
}


def build_dim_airport() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Airport_Code": "BEJ",
                "ICAO_Code": "WAQT",
                "Airport_Name": "Bandara Kalimarau",
                "City_Regency": "Kabupaten Berau",
                "Province": "Kalimantan Timur",
                "Role_In_Study": "Subjek Utama (FS Target)",
                "Terminal_Cargo_Sqm": 592,
                "Design_Capacity_Ton_Yr": 4144,
                "Current_Operator": "Unit Kargo BLU UPBU Kalimarau",
                "BLU_Zone": "Zona II",
                "BEP_Lean_Ton_Yr": 1037.0,
                "BEP_Lean_Ton_Mo": 86.4,
                "Base_Case_Ton_Yr": 1200.0,
                "Optimistic_Ton_Yr": 1700.0,
                "Pessimistic_Ton_Yr": 800.0,
            },
            {
                "Airport_Code": "AAP",
                "ICAO_Code": "WALS",
                "Airport_Name": "Bandara APT Pranoto",
                "City_Regency": "Kota Samarinda",
                "Province": "Kalimantan Timur",
                "Role_In_Study": "Pembanding (Benchmark)",
                "Terminal_Cargo_Sqm": 1148,
                "Design_Capacity_Ton_Yr": 16000,
                "Current_Operator": "Menzies Aviation (Lini 1) & PT Anugrah Cargo (Lini 2)",
                "BLU_Zone": "Zona II",
                "BEP_Lean_Ton_Yr": None,
                "BEP_Lean_Ton_Mo": None,
                "Base_Case_Ton_Yr": None,
                "Optimistic_Ton_Yr": None,
                "Pessimistic_Ton_Yr": None,
            },
        ]
    )


def build_dim_source() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Source_ID": "UPBU_OFFICIAL",
                "Source_Name": "BLU UPBU Data Resmi (Rekonsiliasi Primer)",
                "Institution": "BLU UPBU Kelas I Kalimarau / APT Pranoto",
                "Tier": "Tier 1A",
                "Precedence_Rank": 1,
                "Granularity": "Bulanan",
                "Update_Cadence": "Bulanan / Permintaan PPID",
                "Portal_URL": "https://hubud.kemenhub.go.id/upbu/kalimarau/",
                "Notes": "Sumber hulu primer dari manifest/SMU; otomatis menggantikan DJPU bila tersedia.",
            },
            {
                "Source_ID": "BPS_STU_KALTIM",
                "Source_Name": "BPS Statistik Transportasi Udara Prov. Kaltim",
                "Institution": "Badan Pusat Statistik Provinsi Kalimantan Timur",
                "Tier": "Tier 1A",
                "Precedence_Rank": 2,
                "Granularity": "Tahunan (Audited)",
                "Update_Cadence": "Tahunan (rilis Des T+1)",
                "Portal_URL": "https://kaltim.bps.go.id/",
                "Notes": "Baseline historis terkurasi negara & acuan validasi terminologi Bongkar/Muat.",
            },
            {
                "Source_ID": "DJPU_LIVE",
                "Source_Name": "Kemenhub DJPU — Portal Lalu Lintas Angkutan Udara",
                "Institution": "Direktorat Jenderal Perhubungan Udara, Kemenhub",
                "Tier": "Tier 1B",
                "Precedence_Rank": 3,
                "Granularity": "Bulanan (T+1 bulan)",
                "Update_Cadence": "Bulanan (Otomatis via ETL)",
                "Portal_URL": "https://hubud.kemenhub.go.id/lalu-lintas",
                "Notes": "Sumber bulanan publik paling terupdate; memisahkan Kargo, Bagasi, dan Pos per arah.",
            },
            {
                "Source_ID": "SATU_DATA_BERAU",
                "Source_Name": "Portal Satu Data Kabupaten Berau",
                "Institution": "Pemerintah Kabupaten Berau",
                "Tier": "Tier 2",
                "Precedence_Rank": 4,
                "Granularity": "Tahunan",
                "Update_Cadence": "Tahunan",
                "Portal_URL": "https://data.beraukab.go.id/",
                "Notes": "Cross-check total operasional tahunan Kabupaten Berau.",
            },
        ]
    )


def build_dim_date(start_year: int = 2022, end_year: int = 2026) -> pd.DataFrame:
    dates = pd.date_range(start=f"{start_year}-01-01", end=f"{end_year}-12-31", freq="D")
    rows = []
    for d in dates:
        m_full, m_short = MONTH_NAMES_ID[d.month]
        q = (d.month - 1) // 3 + 1
        if d.month in (12, 1):
            season = "Nataru (Des-Jan)"
        elif d.month in (6, 7):
            season = "Libur Sekolah (Jun-Jul)"
        else:
            season = "Reguler"
        rows.append(
            {
                "Date": d.strftime("%Y-%m-%d"),
                "Year": d.year,
                "Quarter": q,
                "Quarter_Label": f"Q{q} {d.year}",
                "Month_Number": d.month,
                "Month_Name_ID": m_full,
                "Month_Short_ID": m_short,
                "Year_Month": d.strftime("%Y-%m"),
                "Year_Month_Label": f"{m_short} {d.year}",
                "Year_Month_Sort": d.year * 100 + d.month,
                "Season_Tag": season,
            }
        )
    return pd.DataFrame(rows)


def build_dim_events() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "Date": "2024-01-01",
                "Airport_Code": "BEJ",
                "Event_Category": "Kemitraan & NLE",
                "Event_Title": "Pertemuan UPBU Kalimarau & Lion Group Cargo",
                "Impact_Summary": "Pembahasan peningkatan kinerja kargo & pemeriksaan ekspor langsung via program NLE.",
                "Source_Ref": "InfoPublik, 4 Feb 2024",
            },
            {
                "Date": "2025-05-01",
                "Airport_Code": "AAP",
                "Event_Category": "Infrastruktur",
                "Event_Title": "Gedung Kargo Lini 2 PT Anugrah Cargo Selesai",
                "Impact_Summary": "Penambahan 10 konter lini 2 lewat kerja sama pemanfaatan lahan BLU UPBU APT Pranoto.",
                "Source_Ref": "Koran Jakarta, 6 Mei 2025",
            },
            {
                "Date": "2025-07-01",
                "Airport_Code": "BEJ",
                "Event_Category": "Ekspor Hasil Laut",
                "Event_Title": "Rekor Pengiriman 33,9 Ton Hasil Laut ke 4 Negara ASEAN",
                "Impact_Summary": "Validasi permintaan ekspor produk perikanan (kerapu, kepiting, udang, gurita) via BEJ.",
                "Source_Ref": "Berau Terkini, 22 Jul 2025",
            },
            {
                "Date": "2025-09-01",
                "Airport_Code": "BEJ",
                "Event_Category": "Armada Maskapai",
                "Event_Title": "Peralihan Rute BPN-BEJ dari ATR Wings Air ke Jet Super Air Jet",
                "Impact_Summary": "Kapasitas kursi & ruang belly meningkat (mulai 25 Sep 2025), mengubah struktur rotasi pesawat.",
                "Source_Ref": "PusaranMedia, 23 Sep 2025",
            },
            {
                "Date": "2026-01-01",
                "Airport_Code": "BEJ",
                "Event_Category": "Pasar / Operasional",
                "Event_Title": "Penurunan Tajam Kargo Masuk BEJ Awal Tahun 2026",
                "Impact_Summary": "Volume kargo masuk turun dari 90,5 t (Des 2025) menjadi 47,7 t (Jan 2026); perlu konfirmasi UPBU & GSA.",
                "Source_Ref": "Kemenhub DJPU 2026-01",
            },
            {
                "Date": "2026-06-01",
                "Airport_Code": "BEJ",
                "Event_Category": "Regulasi Tarif",
                "Event_Title": "Polemik Pungutan Jasper Rp700/kg & SGHA Rp340/kg",
                "Impact_Summary": "Asperindo mendesak pembatalan pungutan; Kemenhub menyusun Permenhub standardisasi biaya kargo.",
                "Source_Ref": "Kontan, 10 Jun 2026; Kabar Bursa, 26 Ags 2026",
            },
            {
                "Date": "2026-09-01",
                "Airport_Code": "BEJ",
                "Event_Category": "Cuaca / Force Majeure",
                "Event_Title": "Gangguan Kabut Asap Karhutla di Berau",
                "Impact_Summary": "Penurunan jarak pandang menyebabkan pembatalan penerbangan di Kalimarau (18 Sep 2026).",
                "Source_Ref": "Lingkar Kaltim, 18 Sep 2026",
            },
        ]
    )


def run_internal_dq_diagnostics(wide_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """
    Internal analyst diagnostics saved strictly to data/audit/ (not pushed as warning banners to client UI).
    Detects:
      - Low flight reporting completeness (< 60% of 2024-2025 airport median)
      - Baggage-to-passenger ratio spikes (> 3x airport median)
      - Severe YoY cargo shifts (> 45% drop while passengers stay >= 90% of prior year)
    """
    df = wide_df.copy()
    df["flights_total"] = df["flights_datang"].fillna(0) + df["flights_berangkat"].fillna(0)
    df["passengers_total"] = df["passengers_datang"].fillna(0) + df["passengers_berangkat"].fillna(0)
    df["baggage_total_kg"] = df["baggage_kg_datang"].fillna(0) + df["baggage_kg_berangkat"].fillna(0)
    df["baggage_per_pax_kg"] = df.apply(
        lambda r: (r["baggage_total_kg"] / r["passengers_total"]) if r["passengers_total"] > 0 else 0.0,
        axis=1,
    )

    baselines: dict[str, dict[str, float]] = {}
    for code, grp in df[df["year"].isin([2024, 2025])].groupby("airport_code"):
        baselines[str(code)] = {
            "median_flights_total": float(grp["flights_total"].median()),
            "median_baggage_per_pax_kg": float(grp["baggage_per_pax_kg"].median()),
        }

    # Build lookup for prior year cargo/pax
    py_lookup = {
        (r["airport_code"], int(r["year"]), int(r["month"])): (
            float(r["cargo_total_ton"]),
            float(r["passengers_total"]),
        )
        for _, r in df.iterrows()
    }

    flags_rows = []
    for _, r in df.iterrows():
        code = str(r["airport_code"])
        b = baselines.get(code, {"median_flights_total": 300.0, "median_baggage_per_pax_kg": 7.5})
        issues: list[str] = []

        if not r["is_complete_month"]:
            issues.append("PARTIAL_CURRENT_MONTH_MTD")

        if r["flights_total"] < 0.60 * b["median_flights_total"]:
            issues.append(
                f"LOW_FLIGHT_COUNT ({int(r['flights_total'])} vs median {b['median_flights_total']:.0f})"
            )

        if r["baggage_per_pax_kg"] > 3.0 * b["median_baggage_per_pax_kg"]:
            issues.append(
                f"BAGGAGE_SPIKE ({r['baggage_per_pax_kg']:.1f} kg/pax vs median {b['median_baggage_per_pax_kg']:.1f})"
            )

        py_key = (code, int(r["year"]) - 1, int(r["month"]))
        if py_key in py_lookup:
            py_cargo, py_pax = py_lookup[py_key]
            if py_cargo > 0 and py_pax > 0:
                cargo_yoy = (float(r["cargo_total_ton"]) - py_cargo) / py_cargo
                pax_yoy = (float(r["passengers_total"]) - py_pax) / py_pax
                if cargo_yoy < -0.45 and pax_yoy > -0.10:
                    issues.append(
                        f"CARGO_PAX_DECOUPLING (Cargo {cargo_yoy*100:+.1f}% YoY, Pax {pax_yoy*100:+.1f}% YoY)"
                    )

        severity = "OK"
        if any(tag.startswith(("LOW_FLIGHT_COUNT", "BAGGAGE_SPIKE", "PARTIAL_")) for tag in issues):
            severity = "AUDIT_ALERT"
        elif issues:
            severity = "REVIEW_NOTE"

        flags_rows.append(
            {
                "airport_code": code,
                "period": r["period"],
                "source_id": r["source_id"],
                "cargo_total_ton": round(float(r["cargo_total_ton"]), 3),
                "flights_total": int(r["flights_total"]),
                "passengers_total": int(r["passengers_total"]),
                "baggage_per_pax_kg": round(float(r["baggage_per_pax_kg"]), 2),
                "dq_severity": severity,
                "dq_notes": "; ".join(issues) if issues else "Clean",
            }
        )

    dq_df = pd.DataFrame(flags_rows)
    summary = {
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "airports": sorted(df["airport_code"].unique().tolist()),
        "total_monthly_records": int(len(dq_df)),
        "baselines_2024_2025": baselines,
        "severity_counts": dq_df["dq_severity"].value_counts().to_dict(),
        "flagged_records": dq_df[dq_df["dq_severity"] != "OK"].to_dict(orient="records"),
    }
    return dq_df, summary


def build_reconciliation_table(wide_df: pd.DataFrame, ref_path: Path) -> pd.DataFrame:
    """Compare annual totals across DJPU_LIVE vs BPS_STU_KALTIM vs UPBU_ANNUAL / SATU_DATA."""
    djpu_annual = (
        wide_df[wide_df["is_complete_month"]]
        .groupby(["airport_code", "year"], as_index=False)
        .agg(
            months_covered=("month", "nunique"),
            djpu_inbound_ton=("cargo_inbound_ton", "sum"),
            djpu_outbound_ton=("cargo_outbound_ton", "sum"),
            djpu_total_ton=("cargo_total_ton", "sum"),
            djpu_flights_total=("flights_total", "sum"),
            djpu_passengers_total=("passengers_total", "sum"),
        )
    )
    djpu_annual["djpu_inbound_ton"] = djpu_annual["djpu_inbound_ton"].round(3)
    djpu_annual["djpu_outbound_ton"] = djpu_annual["djpu_outbound_ton"].round(3)
    djpu_annual["djpu_total_ton"] = djpu_annual["djpu_total_ton"].round(3)

    rows = []
    if ref_path.exists():
        ref_df = pd.read_csv(ref_path)
    else:
        ref_df = pd.DataFrame(
            columns=[
                "airport_code",
                "year",
                "source_id",
                "source_name",
                "cargo_inbound_ton",
                "cargo_outbound_ton",
                "cargo_total_ton",
                "flights_total",
                "passengers_total",
                "source_url",
                "notes",
            ]
        )

    # All (airport, year) pairs from both sources
    keys = sorted(
        set(zip(djpu_annual["airport_code"], djpu_annual["year"]))
        | set(zip(ref_df["airport_code"], ref_df["year"]))
    )

    for code, yr in keys:
        dj = djpu_annual[(djpu_annual["airport_code"] == code) & (djpu_annual["year"] == yr)]
        rf = ref_df[(ref_df["airport_code"] == code) & (ref_df["year"] == yr)]

        dj_tot = float(dj["djpu_total_ton"].iloc[0]) if len(dj) else None
        dj_in = float(dj["djpu_inbound_ton"].iloc[0]) if len(dj) else None
        dj_out = float(dj["djpu_outbound_ton"].iloc[0]) if len(dj) else None
        dj_m = int(dj["months_covered"].iloc[0]) if len(dj) else 0
        dj_fl = int(dj["djpu_flights_total"].iloc[0]) if len(dj) else None
        dj_px = int(dj["djpu_passengers_total"].iloc[0]) if len(dj) else None

        if len(rf) == 0:
            rows.append(
                {
                    "Airport_Code": code,
                    "Year": yr,
                    "DJPU_Months": dj_m,
                    "DJPU_Inbound_Ton": dj_in,
                    "DJPU_Outbound_Ton": dj_out,
                    "DJPU_Total_Ton": dj_tot,
                    "DJPU_Flights": dj_fl,
                    "DJPU_Passengers": dj_px,
                    "Reference_Source_ID": "NONE_YET",
                    "Reference_Source_Name": "Belum rilis publik (tahunan menyusul)",
                    "Reference_Total_Ton": None,
                    "Variance_Ton_Ref_Minus_DJPU": None,
                    "Variance_Pct": None,
                    "Reconciliation_Note": (
                        f"Data bulanan DJPU ({dj_m} bulan penuh)" if dj_m else "Tidak tersedia"
                    ),
                }
            )
        else:
            for _, rr in rf.iterrows():
                ref_tot = float(rr["cargo_total_ton"]) if pd.notna(rr["cargo_total_ton"]) else None
                var_ton = round(ref_tot - dj_tot, 3) if (ref_tot is not None and dj_tot is not None) else None
                var_pct = (
                    round((ref_tot - dj_tot) / dj_tot * 100.0, 2)
                    if (ref_tot is not None and dj_tot is not None and dj_tot > 0)
                    else None
                )
                rows.append(
                    {
                        "Airport_Code": code,
                        "Year": yr,
                        "DJPU_Months": dj_m,
                        "DJPU_Inbound_Ton": dj_in,
                        "DJPU_Outbound_Ton": dj_out,
                        "DJPU_Total_Ton": dj_tot,
                        "DJPU_Flights": dj_fl,
                        "DJPU_Passengers": dj_px,
                        "Reference_Source_ID": rr["source_id"],
                        "Reference_Source_Name": rr["source_name"],
                        "Reference_Total_Ton": ref_tot,
                        "Variance_Ton_Ref_Minus_DJPU": var_ton,
                        "Variance_Pct": var_pct,
                        "Reconciliation_Note": rr["notes"] if pd.notna(rr["notes"]) else "",
                    }
                )

    return pd.DataFrame(rows)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Golden Power BI Dataset for BEJ and AAP air cargo.")
    parser.add_argument(
        "--project-root",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="Root directory of the berau_statistics project",
    )
    parser.add_argument(
        "--include-current-month",
        action="store_true",
        help="Include the open current calendar month (MTD partial data) in Fact_Cargo_Monthly",
    )
    parser.add_argument(
        "--cutoff-period",
        type=str,
        default=None,
        help="Optional explicit last completed YYYY-MM (defaults to previous calendar month)",
    )
    args = parser.parse_args()

    root = args.project_root
    raw_csv = root / "data" / "raw" / "djpu_raw_monthly.csv"
    override_csv = root / "data" / "override" / "upbu_official_override.csv"
    ref_csv = root / "data" / "reference" / "bps_upbu_annual_reference.csv"
    curated_dir = root / "data" / "curated"
    audit_dir = root / "data" / "audit"

    curated_dir.mkdir(parents=True, exist_ok=True)
    audit_dir.mkdir(parents=True, exist_ok=True)

    if not raw_csv.exists():
        print(f"[ERROR] Raw DJPU file not found: {raw_csv}", file=sys.stderr)
        return 1

    raw = pd.read_csv(raw_csv)
    ok_df = raw[(raw["fetch_status"] == "OK") & (raw["category"] == "domestik")].copy()

    # Determine open current month cutoff so partial MTD rows do not distort monthly charts
    today = dt.date.today()
    current_ym = f"{today.year:04d}-{today.month:02d}"
    if args.cutoff_period:
        ok_df["is_complete_month"] = ok_df["period"] <= args.cutoff_period
    else:
        ok_df["is_complete_month"] = ok_df["period"] < current_ym

    ok_df["source_id"] = "DJPU_LIVE"

    # Apply UPBU official override if user populated any rows
    override_applied = 0
    if override_csv.exists():
        ov = pd.read_csv(override_csv)
        if len(ov) > 0:
            ov = ov.dropna(subset=["airport_code", "period"])
            for _, orow in ov.iterrows():
                mask = (ok_df["airport_code"] == orow["airport_code"]) & (ok_df["period"] == orow["period"])
                cols = [
                    "cargo_kg_datang",
                    "cargo_kg_berangkat",
                    "flights_datang",
                    "flights_berangkat",
                    "passengers_datang",
                    "passengers_berangkat",
                    "baggage_kg_datang",
                    "baggage_kg_berangkat",
                    "mail_kg_datang",
                    "mail_kg_berangkat",
                ]
                if mask.any():
                    for c in cols:
                        if c in orow and pd.notna(orow[c]):
                            ok_df.loc[mask, c] = orow[c]
                    ok_df.loc[mask, "source_id"] = "UPBU_OFFICIAL"
                    ok_df.loc[mask, "is_complete_month"] = True
                    override_applied += 1
                else:
                    y, m = [int(x) for x in str(orow["period"]).split("-")]
                    new_row = {
                        "airport_code": orow["airport_code"],
                        "category": "domestik",
                        "year": y,
                        "month": m,
                        "period": orow["period"],
                        "fetch_status": "OVERRIDE",
                        "source_url": str(orow.get("source_doc_ref", "UPBU Official")),
                        "fetched_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                        "error": "",
                        "is_complete_month": True,
                        "source_id": "UPBU_OFFICIAL",
                    }
                    for c in cols:
                        new_row[c] = orow[c] if (c in orow and pd.notna(orow[c])) else 0
                    ok_df = pd.concat([ok_df, pd.DataFrame([new_row])], ignore_index=True)
                    override_applied += 1

    # Numeric cleanup
    num_cols = [
        "flights_datang",
        "flights_berangkat",
        "passengers_datang",
        "passengers_berangkat",
        "cargo_kg_datang",
        "cargo_kg_berangkat",
        "baggage_kg_datang",
        "baggage_kg_berangkat",
        "mail_kg_datang",
        "mail_kg_berangkat",
    ]
    for c in num_cols:
        ok_df[c] = pd.to_numeric(ok_df[c], errors="coerce").fillna(0).astype(int)

    ok_df["cargo_inbound_ton"] = (ok_df["cargo_kg_datang"] / 1000.0).round(3)
    ok_df["cargo_outbound_ton"] = (ok_df["cargo_kg_berangkat"] / 1000.0).round(3)
    ok_df["cargo_total_ton"] = ((ok_df["cargo_kg_datang"] + ok_df["cargo_kg_berangkat"]) / 1000.0).round(3)
    ok_df["inbound_share_pct"] = ok_df.apply(
        lambda r: round(r["cargo_inbound_ton"] / r["cargo_total_ton"] * 100.0, 2)
        if r["cargo_total_ton"] > 0
        else 0.0,
        axis=1,
    )
    ok_df["flights_total"] = ok_df["flights_datang"] + ok_df["flights_berangkat"]
    ok_df["passengers_total"] = ok_df["passengers_datang"] + ok_df["passengers_berangkat"]
    ok_df["date"] = ok_df["period"] + "-01"
    ok_df = ok_df.sort_values(["airport_code", "year", "month"]).reset_index(drop=True)

    # Run internal analyst audit diagnostics (includes partial month for full visibility in audit log)
    dq_df, audit_summary = run_internal_dq_diagnostics(ok_df)
    audit_summary["override_rows_applied"] = override_applied
    audit_summary["current_month_excluded_from_fact"] = not args.include_current_month
    audit_summary["open_current_month"] = current_ym

    dq_df.to_csv(audit_dir / "dq_monthly_flags.csv", index=False)
    with (audit_dir / "data_audit_log.json").open("w", encoding="utf-8") as f:
        json.dump(audit_summary, f, indent=2, ensure_ascii=False)

    # Filter curated Fact table to completed months unless explicitly requested
    curated_wide = ok_df if args.include_current_month else ok_df[ok_df["is_complete_month"]].copy()

    # Build Power BI Star Schema LONG Fact table (1 row per Airport x Month x Direction)
    long_rows = []
    for _, r in curated_wide.iterrows():
        for dir_code, dir_label, suffix in [
            ("IN", "Masuk (Inbound)", "datang"),
            ("OUT", "Keluar (Outbound)", "berangkat"),
        ]:
            c_kg = int(r[f"cargo_kg_{suffix}"])
            fl = int(r[f"flights_{suffix}"])
            px = int(r[f"passengers_{suffix}"])
            bg = int(r[f"baggage_kg_{suffix}"])
            ml = int(r[f"mail_kg_{suffix}"])
            long_rows.append(
                {
                    "Record_Key": f"{r['airport_code']}_{r['period']}_{dir_code}",
                    "Date": r["date"],
                    "Period": r["period"],
                    "Year": int(r["year"]),
                    "Month": int(r["month"]),
                    "Airport_Code": r["airport_code"],
                    "Category": "Domestik",
                    "Direction_Code": dir_code,
                    "Direction_Label": dir_label,
                    "Cargo_Kg": c_kg,
                    "Cargo_Ton": round(c_kg / 1000.0, 3),
                    "Flights": fl,
                    "Passengers": px,
                    "Baggage_Kg": bg,
                    "Mail_Kg": ml,
                    "Cargo_Per_Flight_Kg": round(c_kg / fl, 1) if fl > 0 else 0.0,
                    "Source_ID": r["source_id"],
                    "Source_URL": r["source_url"],
                    "Fetched_At_UTC": r["fetched_at_utc"],
                }
            )
    fact_long = pd.DataFrame(long_rows)

    wide_export_cols = [
        "date",
        "period",
        "year",
        "month",
        "airport_code",
        "cargo_kg_datang",
        "cargo_kg_berangkat",
        "cargo_inbound_ton",
        "cargo_outbound_ton",
        "cargo_total_ton",
        "inbound_share_pct",
        "flights_datang",
        "flights_berangkat",
        "flights_total",
        "passengers_datang",
        "passengers_berangkat",
        "passengers_total",
        "baggage_kg_datang",
        "baggage_kg_berangkat",
        "mail_kg_datang",
        "mail_kg_berangkat",
        "source_id",
        "fetched_at_utc",
    ]
    wide_export = curated_wide[wide_export_cols].rename(
        columns={
            "date": "Date",
            "period": "Period",
            "year": "Year",
            "month": "Month",
            "airport_code": "Airport_Code",
            "cargo_kg_datang": "Cargo_Inbound_Kg",
            "cargo_kg_berangkat": "Cargo_Outbound_Kg",
            "cargo_inbound_ton": "Cargo_Inbound_Ton",
            "cargo_outbound_ton": "Cargo_Outbound_Ton",
            "cargo_total_ton": "Cargo_Total_Ton",
            "inbound_share_pct": "Inbound_Share_Pct",
            "flights_datang": "Flights_Inbound",
            "flights_berangkat": "Flights_Outbound",
            "flights_total": "Flights_Total",
            "passengers_datang": "Passengers_Inbound",
            "passengers_berangkat": "Passengers_Outbound",
            "passengers_total": "Passengers_Total",
            "baggage_kg_datang": "Baggage_Inbound_Kg",
            "baggage_kg_berangkat": "Baggage_Outbound_Kg",
            "mail_kg_datang": "Mail_Inbound_Kg",
            "mail_kg_berangkat": "Mail_Outbound_Kg",
            "source_id": "Source_ID",
            "fetched_at_utc": "Fetched_At_UTC",
        }
    )

    dim_airport = build_dim_airport()
    dim_source = build_dim_source()
    dim_date = build_dim_date(2022, max(2026, int(curated_wide["year"].max())))
    dim_events = build_dim_events()
    recon_df = build_reconciliation_table(ok_df, ref_csv)

    # Write CSV files
    fact_long.to_csv(curated_dir / "fact_cargo_monthly_golden.csv", index=False)
    wide_export.to_csv(curated_dir / "fact_cargo_monthly_wide.csv", index=False)
    dim_airport.to_csv(curated_dir / "dim_airport.csv", index=False)
    dim_date.to_csv(curated_dir / "dim_date.csv", index=False)
    dim_source.to_csv(curated_dir / "dim_source.csv", index=False)
    dim_events.to_csv(curated_dir / "dim_event_annotations.csv", index=False)
    recon_df.to_csv(curated_dir / "reconciliation_annual_audit.csv", index=False)

    # Write single-file Excel workbook ready for 1-click Power BI import
    meta_df = pd.DataFrame(
        [
            {"Key": "Dataset_Name", "Value": "Berau (BEJ) & Samarinda (AAP) Air Cargo Feasibility Golden Dataset"},
            {"Key": "Last_Built_UTC", "Value": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")},
            {"Key": "Coverage_Monthly", "Value": f"{curated_wide['period'].min()} s.d. {curated_wide['period'].max()}"},
            {"Key": "Airports_Included", "Value": "BEJ (Kalimarau Berau), AAP (APT Pranoto Samarinda)"},
            {"Key": "Total_Fact_Rows", "Value": str(len(fact_long))},
            {"Key": "UPBU_Overrides_Applied", "Value": str(override_applied)},
            {"Key": "Primary_Live_Source", "Value": "Kemenhub DJPU (https://hubud.kemenhub.go.id/lalu-lintas)"},
            {"Key": "Audited_Reference_Source", "Value": "BPS STU Prov. Kaltim & Laporan Tahunan UPBU"},
        ]
    )

    xlsx_path = curated_dir / "berau_cargo_powerbi_dataset.xlsx"
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        fact_long.to_excel(writer, sheet_name="Fact_Cargo_Monthly", index=False)
        dim_airport.to_excel(writer, sheet_name="Dim_Airport", index=False)
        dim_date.to_excel(writer, sheet_name="Dim_Date", index=False)
        dim_source.to_excel(writer, sheet_name="Dim_Source", index=False)
        dim_events.to_excel(writer, sheet_name="Dim_Events", index=False)
        recon_df.to_excel(writer, sheet_name="Reconciliation_Annual", index=False)
        wide_export.to_excel(writer, sheet_name="Fact_Monthly_Wide", index=False)
        meta_df.to_excel(writer, sheet_name="Metadata_Refresh", index=False)

    print(f"[BUILD] Golden Dataset built successfully!")
    print(f"  Fact_Cargo_Monthly rows : {len(fact_long)} ({curated_wide['period'].min()} .. {curated_wide['period'].max()})")
    print(f"  Excel Workbook          : {xlsx_path}")
    print("\n--- Annual Summary (Completed Months in Golden Fact) ---")
    ann = (
        wide_export.groupby(["Airport_Code", "Year"], as_index=False)
        .agg(
            Months=("Month", "nunique"),
            Inbound_Ton=("Cargo_Inbound_Ton", "sum"),
            Outbound_Ton=("Cargo_Outbound_Ton", "sum"),
            Total_Ton=("Cargo_Total_Ton", "sum"),
            Flights=("Flights_Total", "sum"),
            Passengers=("Passengers_Total", "sum"),
        )
    )
    ann["Inbound_Share_%"] = (ann["Inbound_Ton"] / ann["Total_Ton"] * 100).round(1)
    print(ann.to_string(index=False))

    print("\n--- Cross-Source Annual Reconciliation ---")
    print(
        recon_df[
            [
                "Airport_Code",
                "Year",
                "DJPU_Total_Ton",
                "Reference_Source_ID",
                "Reference_Total_Ton",
                "Variance_Pct",
            ]
        ].to_string(index=False)
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
