# Panduan UAT (*User Acceptance Testing*) Dashboard Kargo Udara Berau (BEJ) & Samarinda (AAP)

Dokumen ini dipakai untuk menguji **akurasi data, kenyamanan interaksi, dan keterbacaan tampilan** (Desktop & HP) pada [berau_KPI.pbip](file:///G:/My%20Drive/Aviation/Docs/berau_statistics/powerbi/berau_KPI.pbip) sebelum dipublikasikan ke klien.

---

## 1. Uji Akurasi Angka (*Data Parity Test*)

Buka [berau_KPI.pbip](file:///G:/My%20Drive/Aviation/Docs/berau_statistics/powerbi/berau_KPI.pbip) di Power BI Desktop, lalu uji 6 skenario berikut dan centang jika angkanya cocok 100%:

| # | Halaman | Filter yang Dipilih | Nilai Harapan (*Exact Match*) | Status |
| :-: | :--- | :--- | :--- | :-: |
| **T1** | `1. Executive Overview` | Bandara = **`BEJ`**, Tahun = **`2025`**, Arah = *Semua* | Total **`1,643.3`** \| Masuk **`1,366.1`** (`83.1%`) \| Keluar **`277.1`** (`16.9%`) \| YoY **`+15.5%`** \| Run-Rate **`1,643.3`** (`136.9`/bln) | [ ] |
| **T2** | `1. Executive Overview` | Bandara = **`BEJ`**, Tahun = **`2024`**, Arah = *Semua* | Total **`1,422.3`** \| Masuk **`1,160.1`** (`81.6%`) \| Keluar **`262.3`** (`18.4%`) \| YoY **`+46.4%`** | [ ] |
| **T3** | `1. Executive Overview` | Bandara = **`BEJ`**, Tahun = **`2026`**, Arah = *Semua* | Total **`581.7`** (Jan–Nov, 11 bln) \| YoY **`-61.5%`** *(Jan–Nov vs Jan–Nov 2025)* \| Run-Rate **`634.5`** (`52.9`/bln) \| Masuk **`364.7`** (`62.7%`) \| Keluar **`217.0`** (`37.3%`) | [ ] |
| **T4** | `1. Executive Overview` | Bandara = **`AAP`**, Tahun = **`2025`**, Arah = *Semua* | Total **`4,209.6`** \| Masuk **`3,768.3`** (`89.5%`) \| Keluar **`441.3`** (`10.5%`) \| YoY **`+15.7%`** | [ ] |
| **T5** | `2. Benchmark BEJ vs AAP` | Tahun = **`2025`** | Rasio Skala **`2.56x`** \| Utilisasi BEJ **`2.78`** \| Utilisasi AAP **`3.67`** \| Tabel Rekonsiliasi tampil 10 baris lengkap tanpa menjumlahkan tahun | [ ] |
| **T6** | `3. Tampilan HP (Mobile)` | Bandara = **`BEJ`**, Tahun = **`2025`** | Angka KPI 2×2 identik persis dengan **T1** (`1,643.3` / `+15.5%` / `1,366.1` / `277.1`) | [ ] |

---

## 2. Uji Kenyamanan Interaksi & Visual (*UX & Readability Test*)

| # | Skenario Uji Interaksi | Hasil yang Diharapkan | Status |
| :-: | :--- | :--- | :-: |
| **U1** | **Single-Click Switch Tahun:** Klik `2023` → `2024` → `2025` → `2026` di Halaman 1 | Langsung berpindah ke 1 tahun terpilih (tidak menjumlahkan multi-tahun!), sumbu X tetap urut **`Jan`–`Des`**. | [ ] |
| **U2** | **Konteks Musiman YoY Tetap Tampil:** Saat klik tahun `2025` atau `2026` di Halaman 1 | Grafik kiri berubah sesuai tahun terpilih, sedangkan **grafik kanan (YoY Overlay)** tetap menampilkan keempat garis **`2023–2026`**. | [ ] |
| **U3** | **Bebas Overlap & Clipping:** Cek seluruh kartu KPI, label sub-kartu, dan grafik batang + kurva `3M Moving Avg` | Tidak ada teks terpotong di bawah kartu, tidak ada kartu/garis BEP di Halaman 1, dan angka batang tidak bertabrakan dengan kurva `3M Moving Avg`. | [ ] |
| **U4** | **Filter Arah Kargo:** Klik **`Masuk (Inbound)`** lalu klik ulang untuk reset | Grafik batang menyorot hanya arus Masuk; klik ulang mengembalikan tampilan dua arah. | [ ] |
| **U5** | **Cross-Check Tooltip:** Arahkan mouse ke salah satu batang bulan (mis. `Jun 2025` BEJ) | Tooltip menampilkan angka eksak Masuk, Keluar, dan `3M Moving Avg` bulan tersebut. | [ ] |

---

## 3. Uji Akses Pengguna HP (*Mobile Readiness Test*)

1. **Di Power BI Desktop (1 Klik Opsional untuk Aplikasi Power BI Mobile):**
   - Buka Halaman 1 → klik **View → Mobile layout** → klik **Auto-create** *(agar bila klien membuka lewat aplikasi resmi Power BI Mobile App di iOS/Android, Halaman 1 otomatis tampil vertikal juga)*. Ulangi untuk Halaman 2.
2. **Uji Halaman Khusus HP (`3. Tampilan HP (Mobile)`):**
   - Buka tab **`3. Tampilan HP (Mobile)`** → pastikan tampilan vertikal `420 × 1580 px` rapi, tombol `BEJ/AAP` dan `2023–2026` mudah diklik ibu jari, tanpa perlu *scroll* menyamping.
3. **Setelah Publish ke Power BI Service (Uji Langsung di HP Sungguhan):**
   - Buka tautan laporan dari **HP (Chrome/Safari & Power BI Mobile App)** — idealnya di layar 6.1"–6.7":
     - Cek waktu muat (< 5 detik).
     - Cek tap tombol `BEJ` ↔ `AAP` dan `2024` ↔ `2025` ↔ `2026` responsif.
     - Cek keterbacaan angka di layar HP tanpa perlu *pinch-zoom*.

---

## 4. Uji Siklus *Live Refresh* (Setelah Tersambung ke GitHub Actions)

1. Buka tab **Actions** di repository GitHub Anda → klik **Run workflow** pada `Monthly Live Cargo Dataset Refresh (BEJ & AAP)` → pastikan centang hijau (`22/22 CHECKS PASSED`).
2. Di Power BI Service → klik **Refresh now** pada Semantic Model → pastikan status **Completed** tanpa error kredensial (*Anonymous / Public*).
3. Cek halaman laporan setelah refresh — seluruh angka tetap konsisten dan jadwal **Scheduled Refresh (09:00 WIB)** aktif.
