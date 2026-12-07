"""
run_full_uat_suite.py
---------------------
Comprehensive 5-Suite Automated UAT (User Acceptance Testing) Runner for the
Berau (BEJ) & Samarinda (AAP) Air Cargo Power BI Project:

  Suite 1 : Data Layer & Excel Workbook Integrity (verify_dataset.py)
  Suite 2 : Exact DAX Business Logic & Edge-Case Math Verification (BEJ/AAP x 2023-2026)
  Suite 3 : PBIR 3-Page UX, Zero-Overlap, Single-Select & Mobile HP Layout Contract
  Suite 4 : TMDL Semantic Model & Cloud-Refresh Readiness (100% stg_Workbook parity)
  Suite 5 : GitHub Actions Workflow & Client Confidentiality (.gitignore) Audit

Usage:
    python src/run_full_uat_suite.py
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CURATED_XLSX = ROOT / "data" / "curated" / "berau_cargo_powerbi_dataset.xlsx"
PBI_DIR = ROOT / "powerbi"
REPORT_DIR = PBI_DIR / "berau_KPI.Report"
SM_DIR = PBI_DIR / "berau_KPI.SemanticModel" / "definition"

PASS_COUNT = 0
FAIL_COUNT = 0


def check(cond: bool, label: str, detail: str = "") -> None:
    global PASS_COUNT, FAIL_COUNT
    if cond:
        PASS_COUNT += 1
        print(f"  [PASS] {label}" + (f" — {detail}" if detail else ""))
    else:
        FAIL_COUNT += 1
        print(f"  [FAIL] {label}" + (f" — {detail}" if detail else ""))


def suite_1_data_integrity() -> None:
    print("\n=== SUITE 1: Data Layer & Workbook Integrity ===")
    res = subprocess.run([sys.executable, str(ROOT / "src" / "verify_dataset.py")], capture_output=True, text=True)
    passed_lines = [l for l in res.stdout.splitlines() if l.startswith("[PASS]")]
    check(res.returncode == 0, "verify_dataset.py exited 0", f"{len(passed_lines)} sub-checks passed")


def suite_2_dax_math_parity() -> None:
    print("\n=== SUITE 2: DAX Business Logic & Edge-Case Verification ===")
    fact = pd.read_excel(CURATED_XLSX, sheet_name="Fact_Cargo_Monthly")
    dim_airport = pd.read_excel(CURATED_XLSX, sheet_name="Dim_Airport").set_index("Airport_Code")
    recon = pd.read_excel(CURATED_XLSX, sheet_name="Reconciliation_Annual")

    # Compute exact DAX parity table (apples-to-apples YoY matching active months!)
    rows = []
    totals_lookup: dict[tuple[str, int], float] = {}
    for (ap, yr), g in fact.groupby(["Airport_Code", "Year"]):
        totals_lookup[(str(ap), int(yr))] = float(g["Cargo_Ton"].sum())

    for ap in ["BEJ", "AAP"]:
        sqm = float(dim_airport.loc[ap, "Terminal_Cargo_Sqm"])
        for yr in [2023, 2024, 2025, 2026]:
            g = fact[(fact["Airport_Code"] == ap) & (fact["Year"] == yr)]
            total = float(g["Cargo_Ton"].sum())
            inb = float(g[g["Direction_Code"] == "IN"]["Cargo_Ton"].sum())
            outb = float(g[g["Direction_Code"] == "OUT"]["Cargo_Ton"].sum())
            active_months = sorted(g["Month"].unique().tolist())
            months = len(active_months)
            avg_mo = total / months if months else 0.0
            run_rate = avg_mo * 12.0
            flights = int(g["Flights"].sum())
            kg_per_fl = float(g["Cargo_Kg"].sum()) / flights if flights else 0.0
            util = run_rate / sqm
            # Apples-to-apples PY using exact same active months as current year
            g_py = fact[(fact["Airport_Code"] == ap) & (fact["Year"] == yr - 1) & (fact["Month"].isin(active_months))]
            py = float(g_py["Cargo_Ton"].sum()) if len(g_py) > 0 else None
            yoy = ((total - py) / py * 100.0) if (py and py > 0) else None
            rows.append(
                {
                    "Airport": ap,
                    "Year": yr,
                    "Months": months,
                    "Total_Ton": round(total, 1),
                    "Inbound_Ton": round(inb, 1),
                    "Outbound_Ton": round(outb, 1),
                    "In_Pct": round(inb / total * 100, 1) if total else 0.0,
                    "Out_Pct": round(outb / total * 100, 1) if total else 0.0,
                    "YoY_Pct": round(yoy, 1) if yoy is not None else None,
                    "Avg_Mo_Ton": round(avg_mo, 1),
                    "RunRate_Ton": round(run_rate, 1),
                    "Kg_Per_Flight": round(kg_per_fl, 0),
                    "Util_t_m2": round(util, 2),
                }
            )
    uat_df = pd.DataFrame(rows)
    print("\n  [UAT Truth Table — Exact Expected Values in Power BI]")
    print("  " + uat_df.to_string(index=False).replace("\n", "\n  "))
    print()

    # Exact UAT assertions (T1 - T6)
    def get_row(ap: str, yr: int) -> pd.Series:
        return uat_df[(uat_df["Airport"] == ap) & (uat_df["Year"] == yr)].iloc[0]

    r_bej25 = get_row("BEJ", 2025)
    check(r_bej25["Total_Ton"] == 1643.3 and r_bej25["In_Pct"] == 83.1 and r_bej25["YoY_Pct"] == 15.5,
          "T1 BEJ 2025 exact KPI match", f"Total={r_bej25['Total_Ton']}, In={r_bej25['In_Pct']}%, YoY=+{r_bej25['YoY_Pct']}%")

    r_bej24 = get_row("BEJ", 2024)
    check(r_bej24["Total_Ton"] == 1422.3 and r_bej24["In_Pct"] == 81.6 and r_bej24["YoY_Pct"] == 46.4,
          "T2 BEJ 2024 exact KPI match", f"Total={r_bej24['Total_Ton']}, YoY=+{r_bej24['YoY_Pct']}%")

    r_bej26 = get_row("BEJ", 2026)
    check(r_bej26["Months"] == 11 and r_bej26["Total_Ton"] == 581.7 and r_bej26["RunRate_Ton"] == 634.5 and r_bej26["YoY_Pct"] == -61.5,
          "T3 BEJ 2026 partial-year (11 mo) Run-Rate & Apples-to-Apples YoY", f"Total={r_bej26['Total_Ton']}, RunRate={r_bej26['RunRate_Ton']}, YoY={r_bej26['YoY_Pct']}%")

    r_aap25 = get_row("AAP", 2025)
    check(r_aap25["Total_Ton"] == 4209.6 and r_aap25["In_Pct"] == 89.5 and r_aap25["YoY_Pct"] == 15.7,
          "T4 AAP 2025 exact KPI match", f"Total={r_aap25['Total_Ton']}, In={r_aap25['In_Pct']}%, YoY=+{r_aap25['YoY_Pct']}%")

    scale_2025 = round(totals_lookup[("AAP", 2025)] / totals_lookup[("BEJ", 2025)], 2)
    check(scale_2025 == 2.56 and r_bej25["Util_t_m2"] == 2.78 and r_aap25["Util_t_m2"] == 3.67,
          "T5 Benchmark 2025 Scale Ratio & Utilization", f"Scale={scale_2025}x, BEJ={r_bej25['Util_t_m2']}, AAP={r_aap25['Util_t_m2']}")

    # Edge Case: 2023 YoY must be None (no divide-by-zero)
    check(pd.isna(get_row("BEJ", 2023)["YoY_Pct"]) and pd.isna(get_row("AAP", 2023)["YoY_Pct"]),
          "Edge Case: 2023 YoY safely BLANK (no #DIV/0)")

    # Edge Case: Single-direction filter IN only -> Inbound Share = 100%, Outbound = 0
    g_in = fact[(fact["Airport_Code"] == "BEJ") & (fact["Year"] == 2025) & (fact["Direction_Code"] == "IN")]
    check(round(g_in["Cargo_Ton"].sum(), 1) == 1366.1 and len(g_in) == 12,
          "Edge Case: Direction filter IN only clean (12 months, 1,366.1 t)")

    # Reconciliation table check
    check(len(recon) == 10 and set(recon["Airport_Code"]) == {"BEJ", "AAP"},
          "Reconciliation_Annual complete", f"{len(recon)} rows covering BEJ & AAP")


def suite_3_pbir_ux_and_mobile() -> None:
    print("\n=== SUITE 3: PBIR 3-Page UX, Overlap & Mobile HP Contract ===")
    sm_tables = SM_DIR / "tables"
    valid_cols, valid_meas = set(), set()
    for tf in sm_tables.glob("*.tmdl"):
        txt = tf.read_text(encoding="utf-8")
        for c in re.findall(r"^\tcolumn\s+'?([^'=\r\n]+)'?", txt, re.M):
            valid_cols.add((tf.stem, c.strip()))
        for m in re.findall(r"^\tmeasure\s+'?([^'=\r\n]+)'?\s*=", txt, re.M):
            valid_meas.add((tf.stem, m.strip()))

    # Custom theme registered
    rdata = json.loads((REPORT_DIR / "definition" / "report.json").read_text(encoding="utf-8"))
    theme_name = rdata.get("themeCollection", {}).get("customTheme", {}).get("name")
    theme_ok = bool(theme_name) and (REPORT_DIR / "StaticResources" / "RegisteredResources" / theme_name).exists()
    check(theme_ok, "Custom theme registered in report.json", str(theme_name))

    def collect_refs(obj, missing):
        if isinstance(obj, dict):
            if "Column" in obj and isinstance(obj["Column"], dict):
                sr = obj["Column"].get("Expression", {}).get("SourceRef", {})
                if "Entity" in sr and (sr["Entity"], obj["Column"]["Property"]) not in valid_cols:
                    missing.append(("Column", sr["Entity"], obj["Column"]["Property"]))
            if "Measure" in obj and isinstance(obj["Measure"], dict):
                sr = obj["Measure"].get("Expression", {}).get("SourceRef", {})
                if "Entity" in sr and (sr["Entity"], obj["Measure"]["Property"]) not in valid_meas:
                    missing.append(("Measure", sr["Entity"], obj["Measure"]["Property"]))
            for v in obj.values():
                collect_refs(v, missing)
        elif isinstance(obj, list):
            for v in obj:
                collect_refs(v, missing)

    page_specs = [
        ("9a4c55c4aaa633bab4d9", "1. Executive Overview", 1920, 1080, "FitToPage", 14),
        ("4964596123074be6c1ea", "2. Benchmark BEJ vs AAP", 1920, 1080, "FitToPage", 9),
        ("6fbe5ee45852f0aa3052", "3. Tampilan HP (Mobile)", 420, 1580, "FitToWidth", 12),
    ]

    for pid, name, w, h, disp, exp_cnt in page_specs:
        pdir = REPORT_DIR / "definition" / "pages" / pid
        pdata = json.loads((pdir / "page.json").read_text(encoding="utf-8"))
        check(
            pdata["displayName"] == name and pdata["width"] == w and pdata["height"] == h and pdata["displayOption"] == disp,
            f"Page config: {name}",
            f"{w}x{h} ({disp})",
        )
        boxes, vnames, missing = [], set(), []
        for vf in sorted((pdir / "visuals").glob("*/visual.json")):
            vd = json.loads(vf.read_text(encoding="utf-8"))
            vn = vd["name"]
            vnames.add(vn)
            collect_refs(vd, missing)
            p = vd["position"]
            boxes.append((vn, p["x"], p["y"], p["x"] + p["width"], p["y"] + p["height"]))

        overlaps = []
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                n1, x1, y1, r1, b1 = boxes[i]
                n2, x2, y2, r2, b2 = boxes[j]
                if x1 < r2 and x2 < r1 and y1 < b2 and y2 < b1:
                    overlaps.append((n1, n2))

        in_bounds = all(0 <= x and r <= w and 0 <= y and b <= h for _, x, y, r, b in boxes)
        bad_vi = [
            vi for vi in pdata.get("visualInteractions", [])
            if vi["source"] not in vnames or vi["target"] not in vnames
        ]
        check(
            len(boxes) == exp_cnt and not overlaps and in_bounds and not missing and not bad_vi,
            f"Visuals & Layout QA: {name}",
            f"{len(boxes)} visuals, overlaps={len(overlaps)}, missing_refs={len(missing)}, bad_interactions={len(bad_vi)}",
        )

    # Specific UX contract checks
    p1_v = REPORT_DIR / "definition" / "pages" / "9a4c55c4aaa633bab4d9" / "visuals"
    check(not (p1_v / "vis_kpi_bep_gap").exists() and not (p1_v / "vis_kpi_sub_status").exists(),
          "Page 1 UX: BEP KPI cards fully removed")
    combo_txt = (p1_v / "vis_chart_monthly_trend" / "visual.json").read_text(encoding="utf-8")
    check("y1AxisReferenceLine" not in combo_txt and '"showSeries"' in combo_txt,
          "Page 1 UX: BEP line removed & 3M Moving Avg line labels hidden (no bar-label collision)")
    s_yr = json.loads((p1_v / "vis_slicer_year" / "visual.json").read_text(encoding="utf-8"))
    check(s_yr["visual"]["objects"]["selection"][0]["properties"]["singleSelect"]["expr"]["Literal"]["Value"] == "true",
          "Page 1 UX: Year slicer uses Single Select (1-click year switch)")

    p3_v = REPORT_DIR / "definition" / "pages" / "6fbe5ee45852f0aa3052" / "visuals"
    mob_s1 = json.loads((p3_v / "vis_mob_slicer_airport" / "visual.json").read_text(encoding="utf-8"))
    mob_s2 = json.loads((p3_v / "vis_mob_slicer_year" / "visual.json").read_text(encoding="utf-8"))
    check(mob_s1["position"]["height"] >= 70 and mob_s2["position"]["height"] >= 70,
          "Mobile HP UX: Thumb-friendly slicer height >= 70px")


def suite_4_tmdl_cloud_readiness() -> None:
    print("\n=== SUITE 4: TMDL Semantic Model & Cloud-Refresh Readiness ===")
    tables_dir = SM_DIR / "tables"
    data_tables = ["Dim_Airport", "Dim_Date", "Dim_Events", "Dim_Source", "Fact_Cargo_Monthly", "Metadata_Refresh", "Reconciliation_Annual"]
    hardcoded = []
    for t in data_tables:
        txt = (tables_dir / f"{t}.tmdl").read_text(encoding="utf-8")
        if "File.Contents(" in txt or "stg_Workbook" not in txt:
            hardcoded.append(t)
    check(not hardcoded, "100% of data tables read via centralized stg_Workbook (1-line GitHub switch ready)",
          f"tables_checked={len(data_tables)}, hardcoded={hardcoded}")

    dim_date = (tables_dir / "Dim_Date.tmdl").read_text(encoding="utf-8")
    check(
        "dataCategory: Time" in dim_date
        and "sortByColumn: Month_Number" in dim_date
        and "sortByColumn: Year_Month_Sort" in dim_date,
        "Dim_Date marked as Time table with Month & Year_Month_Label SortByColumn",
    )

    recon_tmdl = (tables_dir / "Reconciliation_Annual.tmdl").read_text(encoding="utf-8")
    check("column Year\n\t\tdataType: int64\n\t\tformatString: 0\n\t\tlineageTag: 1aa5ada5-7d76-438c-b76b-4a390615d9d2\n\t\tsummarizeBy: none" in recon_tmdl.replace("\r\n", "\n"),
          "Reconciliation_Annual[Year] set to summarizeBy: none (no summed years)")

    model_txt = (SM_DIR / "model.tmdl").read_text(encoding="utf-8")
    rel_txt = (SM_DIR / "relationships.tmdl").read_text(encoding="utf-8")
    check("ref table _Measures" in model_txt and "Fact_Cargo_Monthly.Date" in rel_txt and "Fact_Cargo_Monthly.Airport_Code" in rel_txt,
          "Star Schema relationships & _Measures registered in model.tmdl")


def suite_5_github_and_security() -> None:
    print("\n=== SUITE 5: GitHub Actions & Client Privacy (.gitignore) Audit ===")
    wf = ROOT / ".github" / "workflows" / "monthly_refresh.yml"
    wf_txt = wf.read_text(encoding="utf-8")
    check("cron: '0 1 15 * *'" in wf_txt and "workflow_dispatch:" in wf_txt and "contents: write" in wf_txt and "refresh_all.py" in wf_txt,
          "GitHub Actions monthly_refresh.yml valid (1x/bulan tgl 15 pukul 08:00 WIB + manual trigger)")

    req_txt = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    check(all(pkg in req_txt for pkg in ["requests", "beautifulsoup4", "pandas", "openpyxl"]),
          "requirements.txt contains all ETL dependencies")

    gi_txt = (ROOT / ".gitignore").read_text(encoding="utf-8")
    required_ignores = [
        "Tren kargo Berau kelayakan usaha.md",
        "*.docx",
        "docs/01_kebutuhan_bisnis_dan_audit_source_of_truth.md",
        "*.pbix",
        "powerbi/archive_old/",
        "desktop.ini",
        "**/.pbi/cache.abf",
    ]
    missing_gi = [item for item in required_ignores if item not in gi_txt]
    check(not missing_gi, "Client confidentiality & repo cleanliness enforced in .gitignore",
          f"missing={missing_gi}")


def main() -> int:
    suite_1_data_integrity()
    suite_2_dax_math_parity()
    suite_3_pbir_ux_and_mobile()
    suite_4_tmdl_cloud_readiness()
    suite_5_github_and_security()

    print("\n" + "=" * 70)
    print(f"FULL UAT SUMMARY: {PASS_COUNT} PASSED, {FAIL_COUNT} FAILED")
    print("=" * 70)
    return 0 if FAIL_COUNT == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
