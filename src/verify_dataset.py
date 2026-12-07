"""
verify_dataset.py
-----------------
Automated data integrity, schema, reconciliation, and Power BI readiness verifier
for the Berau (BEJ) & Samarinda (AAP) Air Cargo Feasibility Golden Dataset.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd


def assert_check(condition: bool, name: str, detail: str = "") -> bool:
    status = "PASS" if condition else "FAIL"
    msg = f"[{status}] {name}"
    if detail:
        msg += f" — {detail}"
    print(msg)
    return condition


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    curated = root / "data" / "curated"
    theme_path = root / "powerbi" / "berau_cargo_theme.json"
    xlsx_path = curated / "berau_cargo_powerbi_dataset.xlsx"

    all_ok = True

    # 1. File existence checks
    required_files = [
        curated / "fact_cargo_monthly_golden.csv",
        curated / "fact_cargo_monthly_wide.csv",
        curated / "dim_airport.csv",
        curated / "dim_date.csv",
        curated / "dim_source.csv",
        curated / "dim_event_annotations.csv",
        curated / "reconciliation_annual_audit.csv",
        xlsx_path,
        theme_path,
        root / "data" / "audit" / "data_audit_log.json",
    ]
    for f in required_files:
        all_ok &= assert_check(f.exists(), f"File exists: {f.name}", str(f))

    if not all_ok:
        return 1

    fact = pd.read_csv(curated / "fact_cargo_monthly_golden.csv")
    wide = pd.read_csv(curated / "fact_cargo_monthly_wide.csv")
    dim_airport = pd.read_csv(curated / "dim_airport.csv")
    dim_date = pd.read_csv(curated / "dim_date.csv")
    dim_source = pd.read_csv(curated / "dim_source.csv")

    # 2. Primary key uniqueness & non-nulls
    all_ok &= assert_check(
        fact["Record_Key"].is_unique,
        "Fact primary key unique",
        f"{len(fact)} rows, {fact['Record_Key'].nunique()} unique keys",
    )
    all_ok &= assert_check(
        (fact["Cargo_Kg"] >= 0).all() and (fact["Cargo_Ton"] >= 0).all(),
        "No negative cargo values",
    )

    # 3. Exact kg-to-ton conversion check
    max_conv_err = (fact["Cargo_Ton"] - (fact["Cargo_Kg"] / 1000.0).round(3)).abs().max()
    all_ok &= assert_check(
        max_conv_err < 1e-6,
        "Exact kg -> Ton conversion",
        f"max_err={max_conv_err:.8f}",
    )

    # 4. Long vs Wide total parity
    long_sum = round(fact["Cargo_Ton"].sum(), 3)
    wide_sum = round(wide["Cargo_Total_Ton"].sum(), 3)
    all_ok &= assert_check(
        abs(long_sum - wide_sum) < 0.01,
        "Long vs Wide total tonnage parity",
        f"long={long_sum:.3f} t, wide={wide_sum:.3f} t",
    )

    # 5. Referential integrity (Star Schema FK checks)
    all_ok &= assert_check(
        set(fact["Airport_Code"]).issubset(set(dim_airport["Airport_Code"])),
        "FK integrity: Airport_Code in Dim_Airport",
        f"airports={sorted(fact['Airport_Code'].unique().tolist())}",
    )
    all_ok &= assert_check(
        set(fact["Date"]).issubset(set(dim_date["Date"])),
        "FK integrity: Date in Dim_Date",
    )
    all_ok &= assert_check(
        set(fact["Source_ID"]).issubset(set(dim_source["Source_ID"])),
        "FK integrity: Source_ID in Dim_Source",
    )

    # 6. Contiguous daily calendar check for Power BI Mark as Date Table
    dates = pd.to_datetime(dim_date["Date"])
    expected_days = (dates.max() - dates.min()).days + 1
    all_ok &= assert_check(
        len(dim_date) == expected_days and dates.is_unique,
        "Dim_Date contiguous daily calendar (Power BI Time Intelligence ready)",
        f"{dates.min().date()} to {dates.max().date()} ({len(dim_date)} days)",
    )

    # 7. Coverage of both BEJ and AAP
    all_ok &= assert_check(
        set(fact["Airport_Code"]) == {"BEJ", "AAP"},
        "Both BEJ and AAP present in Fact_Cargo_Monthly",
    )

    # 8. Reconciliation sanity check vs known 2024 & 2025 BEJ benchmarks
    bej_2024 = wide[(wide["Airport_Code"] == "BEJ") & (wide["Year"] == 2024)]["Cargo_Total_Ton"].sum()
    bej_2025 = wide[(wide["Airport_Code"] == "BEJ") & (wide["Year"] == 2025)]["Cargo_Total_Ton"].sum()
    all_ok &= assert_check(
        abs(bej_2024 - 1422.34) < 0.5,
        "BEJ 2024 total matches DJPU verified benchmark (~1,422.3 t)",
        f"actual={bej_2024:.3f} t",
    )
    all_ok &= assert_check(
        abs(bej_2025 - 1643.25) < 0.5,
        "BEJ 2025 total matches DJPU verified benchmark (~1,643.3 t)",
        f"actual={bej_2025:.3f} t",
    )

    # 9. Power BI Theme JSON validity
    try:
        theme = json.loads(theme_path.read_text(encoding="utf-8"))
        theme_valid = isinstance(theme, dict) and "dataColors" in theme and "visualStyles" in theme
    except Exception as exc:
        theme_valid = False
        print(f"  Theme parse error: {exc}")
    all_ok &= assert_check(theme_valid, "Power BI Custom Theme JSON valid")

    # 10. Excel workbook sheets check
    xl = pd.ExcelFile(xlsx_path)
    expected_sheets = {
        "Fact_Cargo_Monthly",
        "Dim_Airport",
        "Dim_Date",
        "Dim_Source",
        "Dim_Events",
        "Reconciliation_Annual",
        "Fact_Monthly_Wide",
        "Metadata_Refresh",
    }
    all_ok &= assert_check(
        expected_sheets.issubset(set(xl.sheet_names)),
        "Excel workbook contains all Star Schema sheets",
        f"sheets={xl.sheet_names}",
    )

    print("\n" + ("ALL CHECKS PASSED!" if all_ok else "SOME CHECKS FAILED!"))
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
