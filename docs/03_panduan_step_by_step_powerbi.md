# Panduan *Step-by-Step* Menyusun Dashboard Power BI Eksekutif: Kelayakan Kargo Bandara Berau (BEJ) & Samarinda (AAP)

Panduan ini mengajarkan langkah demi langkah — mulai dari membuka **Power BI Desktop** kosong sampai menghasilkan dashboard **2 halaman aktif** (*Executive Overview* & *Benchmark BEJ vs AAP*) bergaya konsultan eksekutif yang bersih, interaktif, mudah difilter per tahun untuk membaca tren bulanan, dan terhubung ke **live dataset** yang ditarik otomatis tiap bulan.

---

## Persiapan Bahan (Sudah Siap di Folder Proyek Anda)

Pastikan dua file utama berikut sudah ada di komputer Anda:
1. **Dataset Siap Impor (Single Workbook):** [berau_cargo_powerbi_dataset.xlsx](file:///G:/My%20Drive/Aviation/Docs/berau_statistics/data/curated/berau_cargo_powerbi_dataset.xlsx) *(berisi 8 sheet bersih termasuk `Fact_Cargo_Monthly`, `Dim_Airport`, `Dim_Date`, `Dim_Source`, `Dim_Events`, `Reconciliation_Annual`)*
2. **Tema Visual Kustom Eksekutif:** [berau_cargo_theme.json](file:///G:/My%20Drive/Aviation/Docs/berau_statistics/powerbi/berau_cargo_theme.json)

> [!TIP]
> **Kenapa disarankan impor dari `.xlsx` bukan `.csv`?** Karena file Excel menjaga tipe data angka desimal secara native, sehingga Anda terhindar dari bug klasik Windows berbahasa Indonesia (di mana tanda titik `.` pada CSV kadang terbaca sebagai pemisah ribuan alih-alih koma desimal!).

---

## Step 1: Impor Dataset & Rapikan Tipe Data di Power Query

> [!IMPORTANT]
> **Strategi Anti-Repot (Karena Anda Mulai Set Power BI Dulu Sebelum Akun GitHub Siap):**
> Anda bisa mulai merakit dashboard hari ini dari file Excel lokal, lalu nanti saat repo GitHub sudah jadi, cukup **ubah 1 baris sumber saja** (tanpa merusak 1 pun relasi, DAX, atau visual!). Caranya: buat 1 query perantara (`stg_Workbook`) atau ikuti langkah di bawah ini lalu gunakan panduan perpindahan sumber di **Step 7.2**.

1. Buka **Microsoft Power BI Desktop** → buat file baru (*Blank Report*).
2. Pada tab **Home**, klik **Excel workbook** → pilih file `data/curated/berau_cargo_powerbi_dataset.xlsx`.
   *(Jika repo GitHub Anda sudah siap lebih dulu, langsung gunakan **Get Data → Web** dan tempel URL Raw GitHub: `https://raw.githubusercontent.com/<USER>/<REPO>/main/data/curated/berau_cargo_powerbi_dataset.xlsx` — Power BI otomatis membaca seluruh 8 sheet Excel-nya!)*
3. Pada jendela **Navigator**, centang **6 tabel inti** berikut:
   - [x] `Fact_Cargo_Monthly`
   - [x] `Dim_Airport`
   - [x] `Dim_Date`
   - [x] `Dim_Source`
   - [x] `Dim_Events`
   - [x] `Reconciliation_Annual`
   *(Sheet `Metadata_Refresh` boleh dicentang juga jika ingin menampilkan tanggal update terakhir di sudut bawah dashboard!)*
4. Klik **Transform Data** (jangan langsung *Load*) untuk memeriksa tipe data di Power Query Editor:
   - Pada **`Fact_Cargo_Monthly`**:
     - `Date` → pastikan ikon kalender (**Date**)
     - `Year`, `Month`, `Cargo_Kg`, `Flights`, `Passengers`, `Baggage_Kg`, `Mail_Kg` → **Whole Number (`123`)**
     - `Cargo_Ton`, `Cargo_Per_Flight_Kg` → **Decimal Number (`1.2`)**
     - `Airport_Code`, `Direction_Code`, `Direction_Label`, `Source_ID` → **Text (`ABC`)**
   - Pada **`Dim_Date`**:
     - `Date` → **Date**
     - `Year`, `Quarter`, `Month_Number`, `Year_Month_Sort` → **Whole Number**
   - Pada **`Dim_Airport`**:
     - `Terminal_Cargo_Sqm`, `Design_Capacity_Ton_Yr` → **Whole Number**
     - `BEP_Lean_Ton_Yr`, `BEP_Lean_Ton_Mo`, `Base_Case_Ton_Yr`, `Optimistic_Ton_Yr` → **Decimal Number**
5. Klik **Close & Apply** di sudut kiri atas.

---

## Step 2: Pasang Tema Visual Kustom (1 Klik Langsung Terlihat Profesional!)

Sebelum meletakkan satu pun grafik, pasang tema visual agar warna, font, kartu putih, sudut membulat (`8px`), bayangan lembut, dan latar belakang abu-abu muda (`#F4F6F9`) otomatis seragam di seluruh halaman:

1. Buka tab **View** di ribbon atas.
2. Klik panah bawah pada grup **Themes** → pilih **Browse for themes**.
3. Pilih file `powerbi/berau_cargo_theme.json` → klik **Open**.
4. Akan muncul notifikasi *"Theme successfully imported"*.
   - **Makna Warna Tema (Aviation Corporate Palette):**
     - **Deep Navy (`#0F2942`):** Header, angka KPI utama, aksen korporat.
     - **Steel Blue (`#1B4965`):** **Kargo Masuk (Inbound)** — dominan & tenang.
     - **Warm Amber (`#E08E45`):** **Kargo Keluar (Outbound)** — kontras jelas & ramah buta warna.
     - **Teal (`#2A9D8F`):** Garis rata-rata bergerak (*3M Moving Average*) & pembanding `AAP`.
     - **Signal Red (`#C0392B`):** Khusus garis **BEP (`86,4 t/bln`)** atau kondisi di bawah titik impas.

---

## Step 3: Susun *Star Schema* & Pengaturan Kalender (*Wajib Agar Bulan Tidak Acak!*)

### 3.1 Cek Relasi di Model View
1. Klik ikon **Model view** (ikon diagram ketiga di panel paling kiri).
2. Pastikan relasi **One-to-Many (`1 → *`)** terbentuk rapi seperti bintang:
   - `Dim_Date[Date]` (`1`) → `Fact_Cargo_Monthly[Date]` (`*`)
   - `Dim_Airport[Airport_Code]` (`1`) → `Fact_Cargo_Monthly[Airport_Code]` (`*`)
   - `Dim_Source[Source_ID]` (`1`) → `Fact_Cargo_Monthly[Source_ID]` (`*`)
   - `Dim_Airport[Airport_Code]` (`1`) → `Reconciliation_Annual[Airport_Code]` (`*`)
   - `Dim_Airport[Airport_Code]` (`1`) → `Dim_Events[Airport_Code]` (`*`)
   - `Dim_Date[Date]` (`1`) → `Dim_Events[Date]` (`*`)
   *(Jika ada relasi otomatis yang keliru arah atau *Many-to-Many*, hapus lalu tarik ulang secara manual dari tabel `Dim_*` ke tabel `Fact_*`).*

### 3.2 Tandai `Dim_Date` sebagai *Date Table*
1. Buka **File → Options and settings → Options → Current File → Data Load** → hapus centang **Auto date/time** → OK *(membuat file lebih ringan dan bersih)*.
2. Di panel **Data** (sebelah kanan), klik kanan tabel **`Dim_Date`** → pilih **Mark as date table** → aktifkan toggle → pilih kolom **`Date`** → **Save**.

### 3.3 Urutkan Nama Bulan (`Jan` s.d. `Des`) — *Jangan Lewatkan Langkah Ini!*
Tanpa langkah ini, sumbu X akan mengurutkan bulan menurut abjad (`Ags, Apr, Des, Feb...`).
1. Masuk ke **Table view** (ikon tabel kedua di kiri) → pilih tabel **`Dim_Date`**.
2. Klik kolom **`Month_Short_ID`** → di ribbon atas tab **Column tools**, klik **Sort by column** → pilih **`Month_Number`**.
3. Ulangi hal sama untuk kolom **`Month_Name_ID`** → **Sort by column** → **`Month_Number`**.
4. Ulangi untuk **`Year_Month_Label`** → **Sort by column** → **`Year_Month_Sort`**.

---

## Step 4: Buat Wadah Rumus `_Measures` & Masukkan DAX

1. Kembali ke **Report view** → tab **Home** → klik **Enter data**.
2. Beri nama tabel: **`_Measures`** → klik **Load**.
3. Klik kanan **`_Measures`** → **New measure**, lalu salin (*copy-paste*) rumus-rumus DAX dari Bagian 5 dokumen [02_prd_powerbi_berau_cargo.md](file:///G:/My%20Drive/Aviation/Docs/berau_statistics/docs/02_prd_powerbi_berau_cargo.md):
   - **Grup Utama:** `Total Cargo (Ton)`, `Cargo Inbound (Ton)`, `Cargo Outbound (Ton)`, `Inbound Share %`, `Outbound Share %`, `Active Months Count`, `Avg Monthly Cargo (Ton)`, `Annualized Run-Rate (Ton)`, `Total Flights`, `Cargo per Flight (kg)`, `Terminal Utilization (Ton/Sqm/Yr)`.
   - **Grup Time Intelligence:** `Cargo PY (Ton)`, `Cargo YoY Growth %`, `Cargo 3M Moving Avg (Ton)` *(gunakan versi kedua berbasis `MAX(Fact_Cargo_Monthly[Date])`)*.
   - **Grup Kelayakan & Benchmark:** `BEP Reference Annual (Ton)`, `BEP Reference Monthly (Ton)`, `Gap vs BEP Annual (Ton)`, `Feasibility Status Label`, `AAP vs BEJ Scale Ratio`.
4. **Atur Format Angka** (klik tiap measure → tab **Measure tools**):
   - Semua measure `(Ton)` → Decimal, **1 angka di belakang koma** (`#,0.0`).
   - Semua measure `%` → **Percentage**, **1 angka di belakang koma** (`0.0%`).
   - `Total Flights` & `Cargo per Flight (kg)` → Whole number (`#,0`).
5. Terakhir, klik kanan `Column1` di dalam `_Measures` → **Hide in report view** (atau *Delete from model*) → ikon tabel `_Measures` otomatis berubah menjadi **ikon kalkulator** di paling atas panel Data!

---

## Step 5: Merakit Halaman 1 — *Executive Cargo Trend & Feasibility Overview*

Ubah nama halaman pertama menjadi: **`1. Executive Overview`**. Gunakan tata letak **Z-Pattern** (mata eksekutif membaca dari kiri atas → kanan atas → grafik utama kiri → konteks kanan):

```text
+---------------------------------------------------------------------------------+
|  [HEADER NAVY]  ANALISIS KELAYAKAN KARGO UDARA BERAU (BEJ)                      |
|  [Slicer: BEJ | AAP]    [Slicer Tahun: 2023 | 2024 | 2025 | 2026]  [Arah: All]  |
+---------------------------------------------------------------------------------+
| [KPI 1: Total] | [KPI 2: Masuk] | [KPI 3: Keluar] | [KPI 4: Run-Rate] | [BEP]   |
+---------------------------------------------------------------------------------+
|                                                   |                             |
|  [GRAFIK UTAMA - 63% LEBAR]                       |  [GRAFIK SEKUNDER - 37%]    |
|  Tren Kargo Bulanan (Ton): Masuk vs Keluar        |  Pola Musiman Lintas Tahun  |
|  + Garis 3M Moving Average                        |  (YoY Jan-Des: 2023-2026)   |
|  + Garis Referensi Merah BEP (86,4 t/bln)         |                             |
|                                                   |                             |
+---------------------------------------------------------------------------------+
```

### 5.1 Header Bar & Button Slicers Modern
1. **Header Bar:** Insert → **Shapes → Rectangle** memanjang di paling atas (tinggi `~62 px`), matikan Border, beri Fill warna Deep Navy `#0F2942`. Tambahkan **Text Box** di sisi kiri (font `Segoe UI Bold 16pt`, putih): *"DASHBOARD KELAYAKAN KARGO UDARA — BANDARA KALIMARAU (BEJ)"* dan subjudul abu terang `9pt`: *"Sumber: Kemenhub DJPU & Rekonsiliasi BPS/UPBU | Satuan: Metric Ton"*.
2. **Slicer Bandara (Tampilan Tombol/Tile):**
   - Tambahkan visual **Slicer** → masukkan `Dim_Airport[Airport_Code]` (atau `Dim_Airport[Airport_Name]`).
   - Buka *Format visual → Slicer settings → Style* → pilih **Tile** (horizontal).
   - Aktifkan **Single select = On** agar klien selalu melihat 1 bandara secara bersih (pilih **`BEJ`** sebagai default!).
3. **Slicer Tahun (Filter Cepat Per Tahun):**
   - Tambahkan **Slicer** → masukkan `Dim_Date[Year]`.
   - Pada panel *Filters on this visual*, filter `Year` hanya `2023, 2024, 2025, 2026` *(karena 2022 hanya ada di tabel tahunan BPS, bukan bulanan)*.
   - Ubah *Slicer settings → Style* menjadi **Tile** (horizontal) → pilih **`2025`** sebagai tampilan pembuka pertama agar klien langsung melihat tahun penuh terbaru.
4. **Slicer Arah Kargo:**
   - Tambahkan **Slicer** → masukkan `Fact_Cargo_Monthly[Direction_Label]` → Style **Tile** (`Masuk (Inbound)` | `Keluar (Outbound)`), biarkan *Single select = Off* agar bisa pilih salah satu atau keduanya.

### 5.2 Baris 5 Kartu KPI (*New Card Visual* — Sangat Menarik!)
Gunakan visual **Card (new)** (ikon petir `123` di galeri visual) dan letakkan 1 kotak memanjang dengan 5 kolom (*Layout → Arrangement: Single row, Max cards shown: 5*):
1. **Kartu 1:** `[Total Cargo (Ton)]` → tambahkan **Reference Label**: `[Cargo YoY Growth %]` berlabel `"YoY"`.
2. **Kartu 2:** `[Cargo Inbound (Ton)]` → **Reference Label**: `[Inbound Share %]` berlabel `"Porsi Masuk"`.
3. **Kartu 3:** `[Cargo Outbound (Ton)]` → **Reference Label**: `[Outbound Share %]` berlabel `"Porsi Keluar"`.
4. **Kartu 4:** `[Annualized Run-Rate (Ton)]` → **Reference Label**: `[Avg Monthly Cargo (Ton)]` berlabel `"Rata-rata/Bln"`.
5. **Kartu 5:** `[Gap vs BEP Annual (Ton)]` → **Reference Label**: `[Feasibility Status Label]` berlabel `"Status (BEP 1.037 t)"`.
   - **Trik *Conditional Formatting* Kartu 5:** Pada *Callout values → Color*, klik ikon **`fx`** → *Format style: Rules* → based on `[Gap vs BEP Annual (Ton)]`:
     - Jika `>= 0` → Hijau **`#1E8E5A`**
     - Jika `< 0` → Merah **`#C0392B`**
   - Aktifkan **Accent bar** di sebelah kiri tiap kartu (lebar `4 px`, warna `#1B4965`) — detail kecil ini langsung mengangkat kualitas estetika dashboard!

### 5.3 Grafik Utama (Kiri): Tren Kargo Bulanan Masuk vs Keluar + Garis BEP
1. Pilih visual **Line and stacked column chart**.
2. Isi bidang (*Fields*):
   - **X-axis:** `Dim_Date[Month_Short_ID]`
   - **Column y-axis:** `[Total Cargo (Ton)]`
   - **Column legend:** `Fact_Cargo_Monthly[Direction_Label]`
   - **Line y-axis:** `[Cargo 3M Moving Avg (Ton)]`
3. **Pengaturan Warna & Gaya (*Format visual*):**
   - *Columns → Colors*: `Masuk (Inbound)` = **`#1B4965`**, `Keluar (Outbound)` = **`#E08E45`**.
   - *Columns → Layout*: *Space between categories* = `25%` agar batang ramping dan elegan.
   - *Lines*: Warna `#2A9D8F`, *Line style* = **Dashed**, *Stroke width* = `2 px`, *Markers* = On (lingkaran kecil).
   - *Data labels*: Aktifkan **Total labels = On** (menampilkan total Ton di puncak setiap batang!) dan *Data labels* di dalam segmen batang (font putih `8.5pt`) agar klien langsung membaca proporsi Masuk vs Keluar tanpa menebak.
4. **Menambahkan Garis Referensi BEP Bulanan (`86,4 Ton`):**
   - Klik ikon kaca pembesar (**Add further analyses to your visual**) di panel Visualizations.
   - Buka **Y-axis constant line** → klik **+ Add line** → beri nama `"BEP Ramping (86,4 t/bln)"`.
   - **Value:** klik **`fx`** lalu pilih `[BEP Reference Monthly (Ton)]` *(atau ketik `86.4`)*.
   - Warna: **`#C0392B`**, Style: **Dashed**, Transparency: `20%`, **Data label = On** (Position: *Right*, Vertical position: *Above*, Text: *Name and value*).

### 5.4 Grafik Sekunder (Kanan): Pola Musiman Lintas Tahun (YoY Overlay)
Visual ini adalah **senjata rahasia presentasi eksekutif** — saat klien memfilter 1 tahun di Slicer Tahun, grafik kanan tetap menumpuk garis 2023, 2024, 2025, dan 2026 agar pola musiman langsung terbaca!
1. Pilih visual **Line chart**.
2. Isi bidang:
   - **X-axis:** `Dim_Date[Month_Short_ID]`
   - **Y-axis:** `[Total Cargo (Ton)]`
   - **Legend:** `Dim_Date[Year]`
3. **Trik PRO (*Edit Interactions*):**
   - Klik **Slicer Tahun** di atas.
   - Buka tab **Format** di ribbon atas → klik **Edit interactions**.
   - Lihat ikon kecil yang muncul di pojok kanan atas **Line chart YoY** → klik ikon lingkaran dicoret (**None**).
   - Matikan lagi tombol **Edit interactions**.
   - *Hasilnya:* Slicer Tahun memfilter KPI & Grafik Batang Kiri, sementara Grafik Garis YoY Kanan tetap menampilkan perbandingan 2023–2026!
4. **Sentuhan Akhir Grafik Garis:**
   - Pada *Lines → Colors*: beri warna lembut abu kebiruan untuk tahun lama (`2023`: `#CBD5E1`, `2024`: `#5FA8D3`), warna tegas Navy (`#0F2942`, tebal `3px`) untuk `2025`, dan Amber (`#E08E45`, tebal `3px`) untuk `2026`.
   - Aktifkan **Series labels = On** (di ujung kanan garis langsung muncul angka `2023`, `2024`, `2025`, `2026` — jauh lebih mudah dibaca daripada bolak-balik melihat legenda!).

### 5.5 (Bonus Pro) *Custom Tooltip Page* Saat Kursor Menyentuh Batang Bulan
1. Tambah halaman baru → beri nama `Tooltip_Bulan` → klik kanan tab halaman → **Hide page**.
2. Buka *Format page → Page information* → aktifkan **Allow use as tooltip = On**.
3. Buka *Canvas settings → Type* → pilih **Tooltip** (`320 × 240 px`).
4. Isi kanvas mungil ini dengan 4 metrik ringkas: `Dim_Date[Year_Month_Label]` (header), `[Cargo Inbound (Ton)]`, `[Cargo Outbound (Ton)]`, `[Total Flights]`, `[Cargo per Flight (kg)]`, dan `FIRSTNONBLANK(Dim_Events[Event_Title], 1)` sebagai catatan peristiwa bulan itu.
5. Kembali ke Halaman 1 → klik Grafik Batang Utama → *Format visual → General → Tooltips → Type: Report page → Page: Tooltip_Bulan*. Sekarang setiap kali klien mengarahkan mouse ke bulan mana pun, kartu intelijen operasional langsung muncul!

---

## Step 6: Merakit Halaman 2 (*Benchmark BEJ vs AAP & Rekonsiliasi Sumber*)

### 6.1 Halaman 2: `2. Benchmark BEJ vs AAP`
1. **Sync Slicer Tahun** dari Halaman 1 (tab **View → Sync slicers** → centang sinkronisasi Slicer Tahun ke Halaman 2; **jangan** sinkronkan Slicer Bandara agar kedua bandara tampil berdampingan!).
2. **Visual Kiri Atas (*Clustered Column Chart*):**
   - X-axis: `Dim_Date[Year]`, Legend: `Dim_Airport[Airport_Code]`, Y-axis: `[Total Cargo (Ton)]`.
   - Warna: `BEJ` = `#1B4965`, `AAP` = `#2A9D8F`. Aktifkan Data Labels.
   - Letakkan 1 kartu KPI kecil di sudutnya menampilkan **`[AAP vs BEJ Scale Ratio]`** (format `0.00"x"` → menampilkan **`2,56x`** di 2025).
3. **Visual Kanan Atas (*100% Stacked Bar Chart*):**
   - Y-axis: `Dim_Airport[Airport_Name]`, Legend: `Fact_Cargo_Monthly[Direction_Label]`, X-axis: `[Total Cargo (Ton)]`.
   - Menunjukkan secara gamblang bahwa BEJ (`83,1%` masuk) dan AAP (`89,5%` masuk) sama-sama pasar *inbound-driven*.
4. **Visual Kiri Bawah (*Clustered Column Chart* — Intensitas & Utilisasi):**
   - X-axis: `Dim_Date[Year]`, Legend: `Dim_Airport[Airport_Code]`, Y-axis: `[Cargo per Flight (kg)]` (atau buat 2 kartu sejajar: `[Terminal Utilization (Ton/Sqm/Yr)]` BEJ vs AAP).
5. **Visual Kanan Bawah (*Table* — Rekonsiliasi Lintas Sumber Resmi):**
   - Ambil dari tabel `Reconciliation_Annual`: `Airport_Code`, `Year`, `DJPU_Total_Ton`, `Reference_Source_Name`, `Reference_Total_Ton`, `Variance_Pct`.
   - Ini memberikan transparansi penuh kepada investor bahwa dataset telah diuji silang terhadap BPS STU Kaltim, Laporan Tahunan UPBU, dan Satu Data Berau.

### 6.2 [PENDING — FASE 2] Halaman 3: `3. Simulator Finansial FS` *(Opsional, Disusun Bila Diminta)*
> [!NOTE]
> **Status: PENDING.** Anda dapat melewati bagian 6.2 ini dan langsung lanjut ke **Step 7** untuk fokus menyelesaikan 2 halaman utama terlebih dahulu. Panduan berikut disimpan bila sewaktu-waktu klien meminta simulator *What-If* tarif & EBITDA.

Halaman ini mengubah dashboard statistik menjadi **mesin negosiasi KSO** untuk klien:
1. **Buat 3 Parameter *What-If*** (tab **Modeling → New parameter → Numeric range**):
   - Parameter 1: Name = **`Param_Tarif`**, Data type = *Whole number*, Min = `600`, Max = `1300`, Increment = `50`, Default = `900`, centang *Add slicer to this page*.
   - Parameter 2: Name = **`Param_BagiHasil`**, Data type = *Decimal number*, Min = `0.10`, Max = `0.20`, Increment = `0.01`, Default = `0.15`, centang *Add slicer*. *(Format kolomnya sebagai Percentage `0%`)*.
   - Parameter 3: Name = **`Param_SewaTetap`**, Data type = *Whole number*, Min = `0`, Max = `250`, Increment = `10`, Default = `120`, centang *Add slicer*.
2. Masukkan seluruh rumus DAX Bagian 5.4 dari [02_prd_powerbi_berau_cargo.md](file:///G:/My%20Drive/Aviation/Docs/berau_statistics/docs/02_prd_powerbi_berau_cargo.md) ke `_Measures`.
3. **Tata Letak Halaman 3:**
   - **Panel Kiri (25% lebar):** Slicer Tahun (`2023–2026`, untuk memilih volume acuan *Run-Rate* BEJ) + 3 Slider *What-If* (`Tarif`, `Bagi Hasil`, `Sewa Tetap`).
   - **Baris Atas Kanan (4 KPI Cards):** `[Sim Revenue Bruto (Rp Jt)]`, `[Sim EBITDA Ramping (Rp Jt)]`, `[Sim BEP Dinamis Ramping (Ton/Thn)]`, dan `[Sim Payback Label]`.
   - **Bawah Kiri (*Clustered Column Chart*):** Bandingkan `[Sim EBITDA Ramping (Rp Jt)]` vs `[Sim EBITDA XRay (Rp Jt)]` + garis konstan `0` — klien langsung melihat secara visual mengapa model X-ray sendiri tidak layak.
   - **Bawah Kanan (*Matrix* Sensitivitas Tarif × Bagi Hasil):**
     - Rows: `Param_Tarif[Param_Tarif]` (filter nilai kunci `600, 750, 900, 1000, 1100, 1200`)
     - Columns: `Param_BagiHasil[Param_BagiHasil]` (filter `10%, 15%, 20%`)
     - Values: `[Sim BEP Dinamis Ramping (Ton/Thn)]`
     - Tambahkan *Conditional Formatting → Background color* (berdasarkan measure `[Sim Volume BEJ (Ton/Thn)] - [Sim BEP Dinamis Ramping (Ton/Thn)]`: `>= 0` Hijau muda `#D1FAE5`, `< 0` Merah muda `#FEE2E2`).

---

## Step 7: Menghubungkan ke GitHub Actions & *Auto-Refresh* Power BI Service (100% Cloud)

Dengan memindahkan penjadwalan ke **GitHub Actions**, penarikan data berjalan otomatis di server cloud GitHub setiap bulan (walau laptop mati!), dan **Power BI Service** otomatis me-refresh dashboard tanpa Data Gateway.

### 7.1 Siapkan Repo GitHub & Aktifkan GitHub Actions (5 Menit)
1. Buat repository baru di GitHub (disarankan **Public Data-Only Repo**, misalnya `berau-cargo-live-dataset` — karena 100% data di folder `data/` adalah data publik Kemenhub DJPU & BPS, dan file [.gitignore](file:///G:/My%20Drive/Aviation/Docs/berau_statistics/.gitignore) sudah otomatis **mengecualikan** dokumen FS rahasia klien `Tren kargo Berau kelayakan usaha.md`, `docs/01_...`, dan file `.pbix`).
2. Unggah / *push* folder proyek ke GitHub (pastikan folder `.github/workflows/monthly_refresh.yml`, `src/`, `data/`, `powerbi/`, dan `requirements.txt` ikut ter-push):
   ```powershell
   cd "G:\My Drive\Aviation\Docs\berau_statistics"
   git init -b main
   git add .
   git commit -m "init: Berau & Samarinda live cargo dataset pipeline"
   git remote add origin https://github.com/<USERNAME_GITHUB>/<NAMA_REPO>.git
   git push -u origin main
   ```
3. Buka tab **Actions** di repo GitHub Anda → klik workflow **`Monthly Live Cargo Dataset Refresh (BEJ & AAP)`** → klik **Run workflow** 1 kali untuk memverifikasi jalannya pipeline di cloud (pastikan tanda centang hijau muncul!).
   - Selanjutnya workflow otomatis berjalan **1× setiap bulan pada tanggal 15 pukul 08:00 WIB (`09:00 WITA` / `01:00 UTC`)**, lalu otomatis *commit & push* file `berau_cargo_powerbi_dataset.xlsx` terbaru ke branch `main`.
4. Salin **GitHub Raw URL** dataset Anda (format baku):
   ```text
   https://raw.githubusercontent.com/<USERNAME_GITHUB>/<NAMA_REPO>/main/data/curated/berau_cargo_powerbi_dataset.xlsx
   ```

### 7.2 Pindahkan Sumber Power BI Desktop dari File Lokal ke GitHub Raw URL (2 Menit)
*(Lewati langkah ini jika di Step 1 Anda sudah langsung memakai Get Data → Web).*
1. Di Power BI Desktop, klik **Home → Transform data** (membuka Power Query Editor).
2. Untuk masing-masing dari 6 tabel (`Fact_Cargo_Monthly`, `Dim_Airport`, `Dim_Date`, `Dim_Source`, `Dim_Events`, `Reconciliation_Annual`):
   - Klik tabel → buka **Home → Advanced Editor**.
   - Cari baris pertama `Source = Excel.Workbook(File.Contents("..."), null, true),`
   - Ganti **hanya baris pertama itu** menjadi:
     ```powerquery
     Source = Excel.Workbook(Web.Contents("https://raw.githubusercontent.com/<USERNAME_GITHUB>/<NAMA_REPO>/main/data/curated/berau_cargo_powerbi_dataset.xlsx"), null, true),
     ```
   - Klik **Done**. *(Jika muncul prompt kredensial, pilih **Anonymous** → Connect).*
3. Klik **Close & Apply** → pastikan seluruh angka & grafik tetap tampil identik! Simpan file sebagai `Berau_Cargo_Feasibility_Dashboard.pbix`.

### 7.3 Publish & Aktifkan *Scheduled Refresh* di Power BI Service (3 Menit)
1. Di Power BI Desktop, klik **Home → Publish** → pilih Workspace tujuan di Power BI Service.
2. Buka [app.powerbi.com](https://app.powerbi.com) → masuk ke Workspace Anda → cari **Semantic Model** `Berau_Cargo_Feasibility_Dashboard` → klik ikon **`...` → Settings**.
3. Pada **Data source credentials** → klik **Edit credentials** → pilih **Authentication method: Anonymous**, **Privacy level: Public** → klik **Sign in**.
4. Pada **Refresh** (atau **Scheduled refresh**):
   - Aktifkan toggle **Configure a refresh schedule = On**.
   - Pilih **Refresh frequency: Weekly** (atau **Daily** di Power BI Pro) pada pukul **09:00 WIB** *(agar selalu berjalan setelah GitHub Actions pukul 08:00 WIB selesai mengunggah data terbaru)*.
   - Klik **Apply**. Selesai! Mulai bulan depan, data ditarik otomatis di GitHub dan dashboard klien terupdate otomatis di Power BI Service tanpa campur tangan manual!

### 7.4 Jika UPBU Kalimarau Mengirim Data Resmi (Override)
Cukup tambahkan baris bulanan resmi ke `data/override/upbu_official_override.csv` di repo GitHub (bisa edit langsung lewat browser GitHub!), lalu klik **Actions → Run workflow** — dataset & Power BI otomatis terupdate dengan prioritas `UPBU_OFFICIAL`!

---

## Checklist Verifikasi Mandiri (Pastikan Angka Anda Cocok 100%)

Setelah selesai merakit 2 halaman utama dashboard di Power BI Desktop, uji 4 skenario berikut untuk memastikan seluruh relasi & rumus DAX sudah akurat:

| Skenario Uji Filter | Metrik yang Dicek | Nilai Harapan (Exact Benchmark) |
| :--- | :--- | :--- |
| **Halaman 1:** Bandara = `BEJ`, Tahun = `2025` | Total Kargo / Masuk / Keluar / % Masuk | **`1.643,3 t`** / **`1.366,1 t`** / **`277,1 t`** / **`83,1%`** |
| **Halaman 1:** Bandara = `BEJ`, Tahun = `2024` | Total Kargo / Masuk / Keluar / % Masuk | **`1.422,3 t`** / **`1.160,1 t`** / **`262,3 t`** / **`81,6%`** |
| **Halaman 1:** Bandara = `AAP`, Tahun = `2025` | Total Kargo / Masuk / Keluar / % Masuk | **`4.209,6 t`** / **`3.768,3 t`** / **`441,3 t`** / **`89,5%`** |
| **Halaman 2:** Tahun = `2025` | Rasio Skala `AAP / BEJ` | **`2,56x`** (`4.209,6 t` vs `1.643,3 t`) |
