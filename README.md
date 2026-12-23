# Sistem Pembagian Tugas & Perutean Teknisi Lapangan (Web Koorlap)

Repositori ini merupakan dokumentasi sekaligus *source code* prototipe aplikasi web yang saya rancang dan bangun selama menjalani **Program Penguatan Profesional Keahlian (P3Kh)** Semester Ganjil TA 2026/2027 di **PT Telkom Akses Bandung — Unit STO Cicadas** (`24 Agustus – 14 Desember 2026`).

- **Pengembang:** Rafi Hady Alghazy (`NIM 2307151`)
- **Program Studi:** Sistem Telekomunikasi — Universitas Pendidikan Indonesia (Kampus Purwakarta)
- **Mitra Industri:** PT Telkom Akses Bandung (STO Cicadas)
- **Pembimbing Lapangan (Mitra):** Aly Sidiq
- **Dosen Pembimbing P3Kh:** Hafiyyan Putra Pratama, S.ST., M.T.

---

## Latar Belakang Pembuatan

Dalam rutinitas operasional harian di STO Telkom Akses Cicadas, data order pasang baru dari laman Insera direkap ke berkas Excel workorder sebelum dibagi oleh Koordinator Lapangan (Koorlap) kepada para teknisi. Ketika jumlah order bertambah dan lokasinya tersebar di berbagai kecamatan Kota Bandung, pembagian tugas secara manual dari tabel Excel memakan waktu serta berisiko membuat jarak tempuh antarteknisi tidak seimbang.

Untuk membantu alur kerja tersebut, pada bulan September 2026 saya mengembangkan aplikasi web bantu perutean teknisi ini dengan antarmuka sederhana berbasis peta interaktif agar Koorlap dapat langsung memetakan titik koordinat pelanggan dan membagikan jadwal kunjungan ke teknisi secara cepat.

> **Catatan Privasi Data:**  
> Pada repositori publik ini, dataset bawaan menggunakan data simulasi (`sample_tickets_dummy.csv`, 15 titik simulasi Kota Bandung) guna menjaga kerahasiaan data alamat pelanggan dan ID workorder asli PT Telkom Akses. Untuk kebutuhan operasional harian di kantor STO, berkas `.csv` atau `.xlsx` asli tetap dapat diunggah langsung lewat fitur impor di antarmuka web.

---

## Komponen & Fitur yang Dikembangkan

1. **Modul Input Data Koordinat (`HTML / JavaScript` + `FastAPI`)**
   - Input manual satuan (`ID Tiket / WO`, `ODP`, `Alamat`, `Latitude`, `Longitude`).
   - Pengambilan koordinat langsung dengan klik titik lokasi pada peta (*map picker*), termasuk pengaturan koordinat berangkat Kantor STO.
   - Input massal (*batch paste*) untuk menempel banyak baris koordinat sekaligus dari WhatsApp atau rekap Excel.
   - Unggah berkas antrean tiket berformat `.csv` maupun `.xlsx`.

2. **Mesin Pembagian Tugas & Optimasi Rute (`routing_engine.py`)**
   - Normalisasi kolom spreadsheet dan perhitungan matriks jarak geografis menggunakan rumus **Haversine**.
   - Pembagian beban kerja merata ke `1–10` teknisi aktif menggunakan `KMeansConstrained` sehingga selisih jumlah tugas antarteknisi tetap seimbang.
   - Penyusunan urutan kunjungan terpendek dari titik Kantor STO menggunakan *Nearest Neighbor* yang disempurnakan dengan *2-Opt* dan penyeimbangan jarak antarrute.

3. **Visualisasi Peta, Grafik, & Format WhatsApp (`Leaflet` + `Chart.js`)**
   - Peta jalur rute berbeda warna per teknisi lengkap dengan *popup* detail alamat, urutan kunjungan, serta tautan langsung menuju **Google Maps**.
   - Grafik perbandingan jarak tempuh (`km`) dan jumlah tiket tiap teknisi.
   - Generator pesan penugasan WhatsApp otomatis siap salin serta ekspor jadwal ke format `.csv` dan `.json`.

---

## Arsitektur Sistem

```text
[ Browser: HTML + CSS + Vanilla JavaScript + Leaflet + Chart.js ]
                               |
                 REST API (JSON / Upload CSV/XLSX)
                               v
[ Backend Server: Python FastAPI (main.py) ]
  - GET  /                    -> Antarmuka web utama (static/index.html)
  - GET  /health              -> Pemeriksaan status server
  - GET  /api/tickets         -> Daftar & ringkasan tiket aktif
  - POST /api/tickets/add     -> Tambah satu tiket manual
  - POST /api/tickets/bulk    -> Tambah banyak baris koordinat sekaligus
  - POST /api/tickets/upload  -> Impor berkas .csv / .xlsx
  - POST /api/route           -> Proses pembagian & optimasi rute teknisi
  - GET  /api/export/csv|json -> Unduh jadwal kunjungan teknisi
                               |
                               v
[ Mesin Perutean: routing_engine.py ]
  1. Validasi koordinat & normalisasi tabel (rapikan_tabel)
  2. Matriks jarak geografis Haversine (buat_matriks_jarak)
  3. Pengelompokan seimbang per teknisi (KMeansConstrained)
  4. Urutan kunjungan & penyeimbangan jarak rute
  5. Penyusunan link Google Maps & format pesan WhatsApp
```

---

## Struktur Berkas

```text
.
├── main.py                    # Server FastAPI dan endpoint REST API
├── routing_engine.py          # Mesin perhitungan jarak dan optimasi rute teknisi
├── sample_tickets_dummy.csv   # 15 titik simulasi Bandung (data contoh publik)
├── static/
│   ├── index.html             # Halaman utama aplikasi web (4 tab)
│   ├── styles.css             # Pengaturan tata letak dan tampilan UI
│   └── app.js                 # Logika interaktif peta, form input, grafik, & ekspor
├── tests/
│   └── test_api.py            # Pengujian otomatis endpoint web dan API
├── requirements.txt           # Daftar dependensi Python
└── render.yaml                # Konfigurasi runtime deploy Python/Uvicorn
```

---

## Spesifikasi Teknis & Pengujian Lokal

- **Bahasa & Framework:** Python `3.12`, FastAPI, Uvicorn, Pandas, NumPy, `k-means-constrained`, HTML5, CSS3, JavaScript, Leaflet, Chart.js.
- **Menjalankan server lokal:**
  ```bash
  pip install -r requirements.txt
  uvicorn main:app --host 127.0.0.1 --port 8000
  ```
  Setelah server aktif, aplikasi dapat diakses pada `http://127.0.0.1:8000`.
- **Menjalankan unit test:**
  ```bash
  python -B -m unittest discover -s tests -v
  ```
