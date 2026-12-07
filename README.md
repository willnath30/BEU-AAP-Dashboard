# Berau Air Cargo Feasibility Study — Live Dataset & Power BI Kit (BEJ & AAP)

Repositori kerja untuk membangun **Single Source of Truth** dan **Dashboard Power BI Eksekutif** studi kelayakan usaha *cargo handling* di **Bandara Kalimarau, Berau (`BEJ`)** dengan pembanding **Bandara APT Pranoto, Samarinda (`AAP`)**.

## Struktur Folder

```text
berau_statistics/
├── Tren kargo Berau kelayakan usaha.md      # Laporan FS awal dari analis pemula (baseline)
├── docs/
│   ├── 01_kebutuhan_bisnis_dan_audit_source_of_truth.md  # Kebutuhan bisnis, audit 7 sumber, draf surat PPID UPBU
│   ├── 02_prd_powerbi_berau_cargo.md                     # PRD, Star Schema, Kamus Data, Perpustakaan DAX
│   └── 03_panduan_step_by_step_powerbi.md                # Tutorial langkah-demi-langkah menyusun dashboard Power BI
├── .github/workflows/
│   └── monthly_refresh.yml                  # GitHub Actions otomatis bulanan (1x/bln tgl 15, 08:00 WIB)
├── .gitignore                               # Melindungi file FS rahasia klien agar tidak ter-push
├── requirements.txt                         # Dependensi Python untuk GitHub Actions runner
├── src/
│   ├── fetch_djpu_raw.py                    # Ekstraktor live bulanan Kemenhub DJPU (BEJ & AAP)
│   ├── build_golden_dataset.py              # Transformasi Star Schema, Precedence UPBU > DJPU, & Excel export
│   ├── verify_dataset.py                    # 22 pengujian otomatis integritas data & rekonsiliasi
│   └── refresh_all.py                       # Skrip 1-klik untuk refresh bulanan + logging histori (Opsi A)
├── data/
│   ├── raw/                                 # Data mentah langsung dari Kemenhub DJPU (CSV & JSON)
│   ├── reference/                           # Baseline tahunan resmi BPS STU Kaltim, UPBU, Satu Data Berau
│   ├── override/                            # Template override resmi BLU UPBU (upbu_official_override.csv)
│   ├── curated/                             # GOLDEN DATASET siap impor Power BI (.xlsx & Star Schema .csv)
│   └── audit/                               # Log diagnostik kualitas data internal analis
└── powerbi/
    └── berau_cargo_theme.json               # Custom Theme JSON Power BI (Aviation Corporate Palette)
```

## Cara Otomasi Bulanan (GitHub Actions → Power BI)

1. Push folder ini ke repository GitHub Anda (`.gitignore` otomatis mengecualikan dokumen FS rahasia klien).
2. Workflow `.github/workflows/monthly_refresh.yml` otomatis menarik data terbaru dari Kemenhub DJPU **1× setiap bulan pada tanggal 15 pukul 08:00 WIB (09:00 WITA)** dan memperbarui `data/curated/berau_cargo_powerbi_dataset.xlsx`.
3. Hubungkan Power BI ke Raw URL GitHub file Excel tersebut via **Get Data → Web** lalu aktifkan **Scheduled Refresh** di Power BI Service.
4. Untuk menjalankan refresh manual di lokal kapan saja:
   ```powershell
   python src/refresh_all.py
   ```
