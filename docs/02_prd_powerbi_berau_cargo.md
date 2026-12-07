# Product Requirements Document (PRD): Live Dataset & Executive Dashboard Power BI Kargo Udara Berau (BEJ) & Samarinda (AAP)

**Versi:** 1.1 (Approved Scope — Opsi A Staging ETL + Auto-Schedule Bulanan, BEJ + AAP Benchmark, 2 Halaman Aktif MVP, Clean Executive UI)  
**Target Platform:** Microsoft Power BI Desktop & Power BI Service  
**Lokasi Dataset Utama:** [berau_cargo_powerbi_dataset.xlsx](file:///G:/My%20Drive/Aviation/Docs/berau_statistics/data/curated/berau_cargo_powerbi_dataset.xlsx) & folder `data/curated/*.csv`  
**File Tema Visual:** [berau_cargo_theme.json](file:///G:/My%20Drive/Aviation/Docs/berau_statistics/powerbi/berau_cargo_theme.json)

---

## 1. Visi Produk & Lingkup

### 1.1 Tujuan Produk
Menyediakan **live dataset terkurasi** dan **dashboard interaktif Power BI berstandar eksekutif** agar klien/investor dapat:
1. Memfilter data kargo udara (dalam **Ton**) **per tahun** (`2023`, `2024`, `2025`, `2026`) untuk membaca tren **per bulan (Jan–Des)** secara cepat dan jernih.
2. Melihat perbandingan langsung **Kargo Masuk (Inbound)** vs **Kargo Keluar (Outbound)** serta posisinya terhadap **Titik Impas (BEP)** usaha cargo handling di Bandara Kalimarau (`BEJ`).
3. Membandingkan performa `BEJ` terhadap bandara pembanding **APT Pranoto Samarinda (`AAP`)**.
4. *(Backlog Fase 2 — Pending hingga ada permintaan)* Mensimulasikan sensitivitas kelayakan finansial (*What-If* Tarif, Bagi Hasil BLU, dan Sewa Tetap) terhadap EBITDA dan *Payback Period*.

### 1.2 Lingkup & Keputusan Desain yang Disetujui
- **Arsitektur Refresh (Opsi A — Staging ETL):** Skrip Python lokal/terjadwal ([refresh_all.py](file:///G:/My%20Drive/Aviation/Docs/berau_statistics/src/refresh_all.py)) menarik data bulanan resmi Kemenhub DJPU, menggabungkan *override* resmi UPBU (bila ada), menjalankan verifikasi otomatis, lalu memperbarui `berau_cargo_powerbi_dataset.xlsx` & `data/curated/*.csv` yang tersinkronisasi ke Google Drive / OneDrive / SharePoint agar Power BI tinggal klik **Refresh** (atau *Scheduled Refresh*).
- **Cakupan Bandara:** `BEJ` (Bandara Kalimarau, Berau — Subjek FS) dan `AAP` (Bandara APT Pranoto, Samarinda — Benchmark).
- **Tampilan Klien Bersih (*Clean Executive UI*):** Tidak menampilkan banner peringatan anomali atau *quarantine toggle* di kanvas klien. Seluruh pencatatan diagnostik teknis disimpan rapi di folder internal analis (`data/audit/data_audit_log.json` & `data/audit/dq_monthly_flags.csv`). Bulan kalender berjalan yang belum tuntas (parsial MTD) otomatis dikecualikan oleh pipeline ETL agar garis tren selalu rapi.

---

## 2. Arsitektur Pipeline & Model Data (*Star Schema*)

### 2.1 Alur Data (*End-to-End Staging Architecture*)

```mermaid
flowchart LR
    DJPU["Kemenhub DJPU\nhubud.kemenhub.go.id/lalu-lintas"] --> FETCH["src/fetch_djpu_raw.py"]
    FETCH --> RAW["data/raw/djpu_raw_monthly.csv"]
    OV["data/override/upbu_official_override.csv\n(Opsional: Data Resmi UPBU)"] --> BUILD["src/build_golden_dataset.py"]
    REF["data/reference/bps_upbu_annual_reference.csv\n(BPS STU Kaltim & Satu Data)"] --> BUILD
    RAW --> BUILD
    BUILD --> CURATED["data/curated/\nberau_cargo_powerbi_dataset.xlsx\n& Star Schema CSVs"]
    BUILD --> AUDIT["data/audit/\ndata_audit_log.json"]
    CURATED --> VERIFY["src/verify_dataset.py\n(22 Automated Checks)"]
    CURATED --> PBI["Power BI Desktop / Service\n(Scheduled Refresh)"]
```

### 2.2 Skema Relasi (*Star Schema*) di Power BI

```mermaid
erDiagram
    Dim_Date ||--o{ Fact_Cargo_Monthly : "Date (1:Many)"
    Dim_Airport ||--o{ Fact_Cargo_Monthly : "Airport_Code (1:Many)"
    Dim_Source ||--o{ Fact_Cargo_Monthly : "Source_ID (1:Many)"
    Dim_Airport ||--o{ Reconciliation_Annual : "Airport_Code (1:Many)"
    Dim_Airport ||--o{ Dim_Events : "Airport_Code (1:Many)"
    Dim_Date ||--o{ Dim_Events : "Date (1:Many)"

    Fact_Cargo_Monthly {
        string Record_Key PK
        date Date FK
        string Period
        int Year
        int Month
        string Airport_Code FK
        string Direction_Code
        string Direction_Label
        int Cargo_Kg
        float Cargo_Ton
        int Flights
        int Passengers
        int Baggage_Kg
        int Mail_Kg
        float Cargo_Per_Flight_Kg
        string Source_ID FK
    }

    Dim_Date {
        date Date PK
        int Year
        int Quarter
        string Quarter_Label
        int Month_Number
        string Month_Name_ID
        string Month_Short_ID
        string Year_Month
        int Year_Month_Sort
        string Season_Tag
    }

    Dim_Airport {
        string Airport_Code PK
        string Airport_Name
        string City_Regency
        string Role_In_Study
        int Terminal_Cargo_Sqm
        float BEP_Lean_Ton_Yr
        float BEP_Lean_Ton_Mo
        float Base_Case_Ton_Yr
        float Optimistic_Ton_Yr
    }

    Dim_Source {
        string Source_ID PK
        string Source_Name
        string Institution
        string Tier
        int Precedence_Rank
    }
```

---

## 3. Kamus Data (*Data Dictionary*)

### 3.1 `Fact_Cargo_Monthly` (Tabel Fakta Utama — Format *Long*)
Grain: **1 baris = 1 Bandara × 1 Bulan × 1 Arah (`IN`/`OUT`)**. Saat ini memuat **188 baris** (`BEJ` & `AAP`, `2023-01` s.d. `2026-11`).

| Kolom | Tipe Data | Keterangan & Aturan Bisnis |
| :--- | :--- | :--- |
| `Record_Key` | Text | Kunci unik `{Airport}_{YYYY-MM}_{IN\|OUT}` (mis. `BEJ_2025-01_IN`). |
| `Date` | Date | Tanggal 1 setiap bulan (`YYYY-MM-01`), relasi ke `Dim_Date[Date]`. |
| `Period` | Text | Format `YYYY-MM`. |
| `Year` / `Month` | Whole Number | Tahun & nomor bulan (1–12). |
| `Airport_Code` | Text | Kode IATA (`BEJ` atau `AAP`), relasi ke `Dim_Airport[Airport_Code]`. |
| `Category` | Text | Kategori penerbangan (`Domestik`). |
| `Direction_Code` | Text | `IN` (Masuk) atau `OUT` (Keluar). |
| `Direction_Label` | Text | Label tampilan Indonesia: `Masuk (Inbound)` / `Keluar (Outbound)`. |
| `Cargo_Kg` | Whole Number | Bobot kargo murni dalam kilogram (tanpa bagasi & pos). |
| `Cargo_Ton` | Decimal (3 desimal) | Bobot kargo baku dalam **Metric Ton** (`Cargo_Kg / 1000`). |
| `Flights` | Whole Number | Pergerakan pesawat untuk arah terkait. |
| `Passengers` | Whole Number | Penumpang untuk arah terkait. |
| `Baggage_Kg` | Whole Number | Bagasi tercatat (kolom terpisah, tidak dijumlahkan ke kargo). |
| `Mail_Kg` | Whole Number | Pos udara (kolom terpisah). |
| `Cargo_Per_Flight_Kg` | Decimal | Intensitas muatan kargo per pergerakan pesawat (`Cargo_Kg / Flights`). |
| `Source_ID` | Text | Sumber aktif (`DJPU_LIVE` atau `UPBU_OFFICIAL`), relasi ke `Dim_Source`. |

### 3.2 `Dim_Airport`, `Dim_Date`, `Dim_Source`, `Dim_Events`, `Reconciliation_Annual`
- **`Dim_Airport`**: Profil fisik & ambang batas FS (`Terminal_Cargo_Sqm`: BEJ `592 m²` vs AAP `1.148 m²`; `BEP_Lean_Ton_Yr`: `1.037 t`; `BEP_Lean_Ton_Mo`: `86,4 t`).
- **`Dim_Date`**: Kalender harian kontinu **1 Januari 2022 – 31 Desember 2026** (1.826 hari) agar seluruh fungsi *Time Intelligence* DAX (`SAMEPERIODLASTYEAR`, `DATESINPERIOD`, `TOTALYTD`) berjalan tanpa error.
- **`Dim_Source`**: Hierarki otoritas sumber (`Precedence_Rank` 1–4) dan tautan resmi.
- **`Dim_Events`**: Catatan kejadian operasional/regulasi penting (Super Air Jet Sep 2025, Gedung Lini 2 AAP Mei 2025, Ekspor NLE Jul 2025, Kabut Asap Sep 2026).
- **`Reconciliation_Annual`**: Tabel pembanding total tahunan lintas sumber (`DJPU` vs `BPS STU Kaltim` vs `UPBU Annual` vs `Satu Data Berau`, 2022–2026).

---

## 4. Spesifikasi Dashboard Eksekutif Power BI (2 Halaman Aktif + 1 Backlog Fase 2)

### Halaman 1: Executive Cargo Trend & Feasibility Overview *(Layar Utama Klien)*
- **Header & Filter Bar (Atas):**
  - Judul Dinamis + Metadata *Last Refresh*.
  - **Slicer Bandara (Single Select / Tile):** `BEJ - Bandara Kalimarau` *(Default)* | `AAP - Bandara APT Pranoto`.
  - **Slicer Tahun (Horizontal Tile / Dropdown):** `2023` | `2024` | `2025` | `2026`.
  - **Slicer Arah Kargo (Pill):** `Semua` | `Masuk (Inbound)` | `Keluar (Outbound)`.
- **Baris 1 — 5 Executive KPI Cards:**
  1. **Total Kargo (Ton)** + delta `% YoY`
  2. **Kargo Masuk (Ton)** + `% Share Masuk`
  3. **Kargo Keluar (Ton)** + `% Share Keluar`
  4. **Annualized Run-Rate (Ton/Thn)** *(otomatis menyetahunkan bila tahun terpilih < 12 bulan)*
  5. **Gap vs BEP Ramping (1.037 t)** *(Hijau jika surplus, Merah jika defisit; khusus BEJ)*
- **Baris 2 — Visual Utama (Kiri 65%):**
  - **Line and Stacked Column Chart:** *Tren Kargo Bulanan (Ton) — Masuk vs Keluar & Garis BEP*
  - X-Axis: `Dim_Date[Month_Short_ID]` (urut `Jan`–`Des`).
  - Column Y-Axis: `[Total Cargo (Ton)]` dengan Legend `Fact_Cargo_Monthly[Direction_Label]` (`Masuk` = `#1B4965`, `Keluar` = `#E08E45`).
  - Line Y-Axis: `[Cargo 3M Moving Avg (Ton)]` (garis putus-putus `#2A9D8F`).
  - **Analytics Constant Reference Line:** Garis horizontal tipis `#C0392B` pada **`86,4 ton/bulan`** berlabel *"BEP Ramping: 86,4 t/bln"*.
- **Baris 2 — Visual Sekunder (Kanan 35%):**
  - **Line Chart (YoY Seasonality Overlay):** Sumbu X = `Month_Short_ID` (`Jan`–`Des`), Legend = `Dim_Date[Year]`, Nilai = `[Total Cargo (Ton)]` (dengan *Edit Interactions* agar grafik ini tetap menampilkan seluruh tahun sebagai konteks perbandingan musiman walau Slicer Tahun memilih 1 tahun!).

### Halaman 2: Benchmark BEJ vs AAP & Audit Sumber Data
- **Baris 1 (Kiri 50%):** *Clustered Column Chart* — Perbandingan Total Kargo Tahunan **BEJ vs AAP (2023–2026)** dalam Ton, lengkap dengan *Data Labels* dan kartu KPI **Rasio Skala AAP / BEJ (2,56× di 2025)**.
- **Baris 1 (Kanan 50%):** *100% Stacked Bar Chart* — Struktur Arah Kargo (**% Masuk vs % Keluar**) BEJ vs AAP per tahun (memperlihatkan kesamaan pola struktural >80% inbound di Kaltim).
- **Baris 2 (Kiri 50%):** *Line and Clustered Column Chart* — Intensitas Operasional (**Kargo per Penerbangan dalam kg/flight** & **Utilisasi Terminal dalam Ton/m²/tahun** BEJ vs AAP).
- **Baris 2 (Kanan 50%):** *Table / Matrix* — **Rekonsiliasi Sumber Data Resmi** (`Reconciliation_Annual`: DJPU vs BPS STU Kaltim vs UPBU vs Satu Data Berau, menampilkan kolom Tahun, DJPU Ton, Sumber Pembanding, Pembanding Ton, dan Varians `%`).

### [PENDING / BACKLOG FASE 2] Halaman 3: Simulator Kelayakan Finansial (*Interactive FS What-If Model*)
> [!NOTE]
> **Status: PENDING (Ditunda sesuai arahan review).** Modul ini tidak masuk lingkup eksekusi Fase 1/MVP dan baru akan disusun apabila ada permintaan lanjutan dari klien/manajemen. Spesifikasi dan rumus DAX di bawah tetap disimpan sebagai referensi siap pakai agar tidak hilang bila sewaktu-waktu diaktifkan.

Menghubungkan *live volume* (`Annualized Run-Rate` BEJ pada tahun terpilih) langsung ke model keuangan FS:
- **Panel Kiri (Parameter Interaktif — 3 *Numeric Range What-If Slicers*):**
  1. **Tarif Efektif Handling & Gudang (`Rp/kg`):** Rentang `600` – `1.300`, step `50`, default **`900`**.
  2. **Bagi Hasil ke BLU UPBU (`%`):** Rentang `10%` – `20%`, step `1%`, default **`15%`**.
  3. **Sewa Tetap Ruang BMN (`Rp Juta/Thn`):** Rentang `0` – `250`, step `10`, default **`120`**.
- **Baris 1 (4 KPI Cards Finansial Dinamis):**
  1. **Proyeksi Pendapatan Kotor (Rp Juta/Thn)**
  2. **Proyeksi EBITDA Model Ramping (Rp Juta/Thn)** *(plus Margin %)*
  3. **Titik Impas Dinamis / BEP (Ton/Thn)**
  4. **Estimasi Payback Period (Tahun)** *(atau "Tidak Tercapai" bila EBITDA ≤ 0)*
- **Baris 2 (Kiri 50%):** *Clustered Bar Chart* — Perbandingan **EBITDA Model Ramping vs Model X-Ray Sendiri** pada volume tahun terpilih (membuktikan secara visual mengapa model X-ray sendiri selalu merugi/tidak layak).
- **Baris 2 (Kanan 50%):** *Matrix Sensitivitas* — Baris = **Tarif (Rp600–Rp1.200/kg)**, Kolom = **Bagi Hasil (10%–20%)**, Nilai = **BEP (Ton/Thn)** dengan *Conditional Formatting* background hijau apabila volume *Run-Rate* tahun terpilih ≥ BEP dan merah apabila < BEP.

---

## 5. Perpustakaan Rumus DAX Lengkap (Siap *Copy-Paste*)

Buat satu tabel khusus wadah rumus bernama **`_Measures`** (*Enter Data* → beri nama `_Measures` → buat semua measure di bawah ini → hapus `Column1` agar ikonnya berubah menjadi kalkulator).

### 5.1 Core Cargo & Operational Measures
```dax
Total Cargo (Ton) =
SUM ( Fact_Cargo_Monthly[Cargo_Ton] )

Cargo Inbound (Ton) =
CALCULATE (
    [Total Cargo (Ton)],
    Fact_Cargo_Monthly[Direction_Code] = "IN"
)

Cargo Outbound (Ton) =
CALCULATE (
    [Total Cargo (Ton)],
    Fact_Cargo_Monthly[Direction_Code] = "OUT"
)

Inbound Share % =
DIVIDE ( [Cargo Inbound (Ton)], [Total Cargo (Ton)], 0 )

Outbound Share % =
DIVIDE ( [Cargo Outbound (Ton)], [Total Cargo (Ton)], 0 )

Active Months Count =
DISTINCTCOUNT ( Fact_Cargo_Monthly[Period] )

Avg Monthly Cargo (Ton) =
DIVIDE ( [Total Cargo (Ton)], [Active Months Count], 0 )

Annualized Run-Rate (Ton) =
[Avg Monthly Cargo (Ton)] * 12

Total Flights =
SUM ( Fact_Cargo_Monthly[Flights] )

Total Passengers =
SUM ( Fact_Cargo_Monthly[Passengers] )

Cargo per Flight (kg) =
DIVIDE ( SUM ( Fact_Cargo_Monthly[Cargo_Kg] ), [Total Flights], 0 )

Terminal Utilization (Ton/Sqm/Yr) =
DIVIDE (
    [Annualized Run-Rate (Ton)],
    MAX ( Dim_Airport[Terminal_Cargo_Sqm] ),
    0
)
```

### 5.2 Time Intelligence Measures (YoY, MoM, Moving Average)
```dax
Cargo PY (Ton) =
CALCULATE (
    [Total Cargo (Ton)],
    SAMEPERIODLASTYEAR ( Dim_Date[Date] )
)

Cargo YoY Growth % =
VAR CurrentVal = [Total Cargo (Ton)]
VAR PriorVal = [Cargo PY (Ton)]
RETURN
    IF (
        NOT ISBLANK ( PriorVal ) && PriorVal > 0,
        DIVIDE ( CurrentVal - PriorVal, PriorVal ),
        BLANK ()
    )

Cargo 3M Moving Avg (Ton) =
VAR LastDateVisible = MAX ( Dim_Date[Date] )
RETURN
    AVERAGEX (
        DATESINPERIOD ( Dim_Date[Date], LastDateVisible, -3, MONTH ),
        CALCULATE ( [Total Cargo (Ton)] )
    )
```

> **Catatan Teknis `Cargo 3M Moving Avg (Ton)`:** Karena `Dim_Date` harian sedangkan fakta bergranulasi bulanan, gunakan versi berbasis bulan agar rata-rata selalu membagi jumlah bulan yang memiliki data:
```dax
Cargo 3M Moving Avg (Ton) =
VAR LastPeriodDate = MAX ( Fact_Cargo_Monthly[Date] )
VAR Window3M =
    DATESINPERIOD ( Dim_Date[Date], LastPeriodDate, -3, MONTH )
VAR Sum3M =
    CALCULATE ( [Total Cargo (Ton)], Window3M )
VAR Months3M =
    CALCULATE ( DISTINCTCOUNT ( Fact_Cargo_Monthly[Period] ), Window3M )
RETURN
    IF ( NOT ISBLANK ( [Total Cargo (Ton)] ), DIVIDE ( Sum3M, Months3M ) )
```

### 5.3 Benchmark & BEP Feasibility Measures
```dax
BEP Reference Annual (Ton) =
SELECTEDVALUE ( Dim_Airport[BEP_Lean_Ton_Yr], 1037 )

BEP Reference Monthly (Ton) =
SELECTEDVALUE ( Dim_Airport[BEP_Lean_Ton_Mo], 86.4 )

Gap vs BEP Annual (Ton) =
[Annualized Run-Rate (Ton)] - [BEP Reference Annual (Ton)]

Feasibility Status Label =
VAR Vol = [Annualized Run-Rate (Ton)]
VAR BEP = [BEP Reference Annual (Ton)]
RETURN
    SWITCH (
        TRUE (),
        ISBLANK ( Vol ), "Tidak Ada Data",
        Vol >= 1200, "LAYAK (Di Atas Base Case)",
        Vol >= BEP, "MARGINAL (Di Atas BEP)",
        "DI BAWAH BEP (< 1.037 t)"
    )

AAP vs BEJ Scale Ratio =
VAR VolAAP = CALCULATE ( [Total Cargo (Ton)], Dim_Airport[Airport_Code] = "AAP" )
VAR VolBEJ = CALCULATE ( [Total Cargo (Ton)], Dim_Airport[Airport_Code] = "BEJ" )
RETURN
    DIVIDE ( VolAAP, VolBEJ )
```

### 5.4 [PENDING / BACKLOG FASE 2] Financial What-If Simulator Measures (Halaman 3)
*(Disimpan sebagai referensi Fase 2 — belum perlu dibuat di Power BI sampai Halaman 3 diminta. Terhubung dengan 3 Numeric Range Parameters: `Param_Tarif`, `Param_BagiHasil`, dan `Param_SewaTetap`)*

```dax
Sim Volume BEJ (Ton/Thn) =
CALCULATE (
    [Annualized Run-Rate (Ton)],
    Dim_Airport[Airport_Code] = "BEJ"
)

Sim Tarif Efektif (Rp/kg) =
SELECTEDVALUE ( Param_Tarif[Param_Tarif], 900 )

Sim Bagi Hasil (%) =
SELECTEDVALUE ( Param_BagiHasil[Param_BagiHasil], 0.15 )

Sim Sewa Tetap (Rp Jt) =
SELECTEDVALUE ( Param_SewaTetap[Param_SewaTetap], 120 )

-- Tarif dikali 1.10 untuk mencerminkan +10% pendapatan tambahan (dokumen, penumpukan, min charge)
Sim Revenue Bruto (Rp Jt) =
[Sim Volume BEJ (Ton/Thn)] * ([Sim Tarif Efektif (Rp/kg)] * 1.10) / 1000

Sim Net Margin per Ton (Rp Jt) =
([Sim Tarif Efektif (Rp/kg)] * 1.10) * (1 - [Sim Bagi Hasil (%)]) / 1000

-- Biaya tetap non-sewa model ramping = SDM 528 + Listrik 69 + Ops Lain 126 + Pelatihan 30 = Rp 753 jt/thn
Sim Fixed Cost Ramping (Rp Jt) =
753 + [Sim Sewa Tetap (Rp Jt)]

Sim EBITDA Ramping (Rp Jt) =
([Sim Volume BEJ (Ton/Thn)] * [Sim Net Margin per Ton (Rp Jt)]) - [Sim Fixed Cost Ramping (Rp Jt)]

Sim EBITDA Margin Ramping % =
DIVIDE ( [Sim EBITDA Ramping (Rp Jt)], [Sim Revenue Bruto (Rp Jt)], 0 )

Sim BEP Dinamis Ramping (Ton/Thn) =
DIVIDE ( [Sim Fixed Cost Ramping (Rp Jt)], [Sim Net Margin per Ton (Rp Jt)], 0 )

Sim Payback Ramping (Thn) =
VAR InvAwal = 870 -- Rp 870 jt (Capex Rp650 jt + Modal Kerja Rp220 jt)
VAR Ebitda = [Sim EBITDA Ramping (Rp Jt)]
RETURN
    IF ( Ebitda > 0, DIVIDE ( InvAwal, Ebitda ), BLANK () )

Sim Payback Label =
VAR pb = [Sim Payback Ramping (Thn)]
RETURN
    IF ( ISBLANK ( pb ), "Tidak Tercapai", FORMAT ( pb, "0.0" ) & " Tahun" )

-- Pembanding: Model X-Ray Sendiri (Fixed Cost +341 jt, Screening rev 300 t * Rp700/kg * (1 - BagiHasil))
Sim EBITDA XRay (Rp Jt) =
VAR FixedXRay = [Sim Fixed Cost Ramping (Rp Jt)] + 341
VAR ScreeningNet = 300 * 0.70 * (1 - [Sim Bagi Hasil (%)])
RETURN
    ([Sim Volume BEJ (Ton/Thn)] * [Sim Net Margin per Ton (Rp Jt)]) + ScreeningNet - FixedXRay
```

---

## 6. Prosedur Pembaruan & Penjadwalan Otomatis Live Dataset (GitHub Actions + Power BI)

1. **Penjadwalan Otomatis Bulanan di Cloud (*GitHub Actions* — Tanpa Bergantung Laptop):**
   - Workflow [.github/workflows/monthly_refresh.yml](file:///G:/My%20Drive/Aviation/Docs/berau_statistics/.github/workflows/monthly_refresh.yml) berjalan otomatis di server GitHub **1× setiap bulan pada tanggal 15 pukul 01:00 UTC (`08:00 WIB` / `09:00 WITA`)** — dan juga bisa dipicu manual 1-klik lewat tombol **Run workflow** di tab *Actions*.
   - Alur otomatisnya: menjalankan [refresh_all.py](file:///G:/My%20Drive/Aviation/Docs/berau_statistics/src/refresh_all.py) (tarik data DJPU `BEJ` & `AAP` 2023–terkini, bangun ulang Excel/CSV *Golden Dataset*, jalankan 22 cek verifikasi, catat ke `data/audit/refresh_history.log`) lalu otomatis `git commit & push` jika ada pembaruan angka.
   - **Keamanan Data Klien:** File [.gitignore](file:///G:/My%20Drive/Aviation/Docs/berau_statistics/.gitignore) secara otomatis mengecualikan dokumen FS internal klien (`Tren kargo Berau kelayakan usaha.md`, `docs/01_...`, dan `*.pbix`) agar hanya data statistik publik & skrip ETL yang masuk ke GitHub.
2. **Pembaruan Jika Data Resmi UPBU Diterima:**
   - Tambahkan baris angka bulanan resmi dari UPBU ke [upbu_official_override.csv](file:///G:/My%20Drive/Aviation/Docs/berau_statistics/data/override/upbu_official_override.csv) lalu push ke GitHub dan klik **Actions → Run workflow** (atau jalankan lokal `python src/build_golden_dataset.py`).
3. **Auto-Refresh di Power BI (Tanpa Data Gateway):**
   - Hubungkan Power BI ke URL Raw GitHub: `https://raw.githubusercontent.com/<USER>/<REPO>/main/data/curated/berau_cargo_powerbi_dataset.xlsx` via **Get Data → Web** (kredensial *Anonymous*).
   - Di **Power BI Service**, aktifkan **Scheduled Refresh** (mis. pukul 09:00 WIB) agar dashboard klien selalu terupdate otomatis 100% *zero-touch*.
