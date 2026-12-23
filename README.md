# Aplikasi Web Pembagian Tugas & Perutean Teknisi Lapangan

**Disusun oleh:** Rafi Hady Alghazy (NIM `2307151` — Program Studi Sistem Telekomunikasi, UPI Kampus Purwakarta)  
**Kegiatan:** Program Penguatan Profesional Keahlian (P3Kh) — PT Telkom Akses Bandung (STO Cicadas)

> **Catatan Dataset Publik:**  
> Sebagai bagian dari serah terima prototipe aplikasi web operasional koorlap, dataset bawaan pada repositori ini menggunakan **data simulasi (`sample_tickets_dummy.csv`, 15 titik Kota Bandung)** guna menjaga kerahasiaan data pelanggan lapangan PT Telkom Akses. Koordinator lapangan tetap dapat mengunggah berkas `.csv` atau `.xlsx` operasional harian langsung melalui antarmuka web.

---

## Fitur Utama Aplikasi Web

1. **Input Koordinat Fleksibel:** Input satuan (ID Tiket, ODP, Alamat, Latitude, Longitude), pengambilan titik langsung lewat **klik peta**, tempel banyak baris sekaligus (*batch paste* dari Excel/Insera/WhatsApp), maupun unggah file `.csv` / `.xlsx`.
2. **Pembagian Kuota & Rute Teknisi Otomatis:** Menentukan jumlah teknisi aktif (`1–10` orang), mengisi nama teknisi secara opsional, serta mengatur posisi Kantor STO. Sistem membagi beban order secara seimbang dan menyusun urutan kunjungan terpendek.
3. **Peta Interaktif Multi-Warna (`Leaflet`):** Menampilkan jalur rute masing-masing teknisi, titik berangkat STO, serta popup detail berisi tautan langsung ke **Google Maps**.
4. **Grafik Beban Kerja, Pesan WhatsApp & Ekspor (`Chart.js`):** Menampilkan perbandingan jarak dan jumlah tugas tiap teknisi, kotak pesan WhatsApp siap salin, serta unduhan jadwal ke format **CSV** dan **JSON**.

---

## Arsitektur Sistem

```text
[ Browser (HTML + CSS + JS + Leaflet + Chart.js) ]
                        |
          HTTP Request (JSON / Upload CSV/XLSX)
                        v
[ Server Backend Python FastAPI (main.py) ]
  - GET  /                   -> Halaman utama web (static/index.html)
  - GET  /api/tickets        -> Ringkasan & daftar antrean tiket
  - POST /api/tickets/add    -> Tambah 1 tiket manual
  - POST /api/tickets/bulk   -> Tambah banyak baris koordinat sekaligus
  - POST /api/tickets/upload -> Unggah daftar tiket .csv / .xlsx
  - POST /api/route          -> Jalankan pembagian & pengurutan rute teknisi
  - GET  /api/export/csv|json-> Unduh jadwal kunjungan teknisi
                        |
                        v
[ Mesin Perutean (routing_engine.py) ]
  1. Rapikan data & validasi koordinat (rapikan_tabel)
  2. Hitung matriks jarak geografis Haversine (buat_matriks_jarak)
  3. Bagi area sesuai kuota merata per teknisi (KMeansConstrained)
  4. Urutkan kunjungan (Nearest Neighbor + 2-Opt) & seimbangkan jarak rute
  5. Susun tautan Google Maps & format pesan penugasan WhatsApp
```

---

## Struktur Berkas

```text
.
├── main.py                    # Server FastAPI (endpoint API + melayani tampilan web)
├── routing_engine.py          # Mesin perhitungan jarak dan optimasi rute teknisi
├── sample_tickets_dummy.csv   # 15 titik simulasi Bandung (pengganti data produksi)
├── static/
│   ├── index.html             # Struktur halaman utama web 4 tab
│   ├── styles.css             # Tata letak dan gaya tampilan antarmuka
│   └── app.js                 # Logika interaktif peta, form input, grafik, dan ekspor
├── tests/
│   └── test_api.py            # Pengujian otomatis endpoint web & API
├── requirements.txt           # Dependensi Python
└── render.yaml                # Konfigurasi deploy langsung di Render.com
```

---

## Cara Menjalankan Secara Lokal

```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```
Buka browser lalu akses: **`http://127.0.0.1:8000`**

### Menjalankan Pengujian
```bash
python -B -m unittest discover -s tests -v
```

---

## Cara Deploy Online Gratis ke Render (Agar Punya Link `https://...`)
1. Pastikan seluruh isi folder ini sudah diunggah ke root repository GitHub kamu.
2. Buka [render.com](https://render.com) lalu login dengan akun GitHub.
3. Klik **`New +`** -> **`Blueprint`** (atau **`Web Service`**) dan pilih repository GitHub kamu (`render.yaml` sudah disiapkan otomatis):
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn main:app --host 0.0.0.0 --port $PORT`
4. Klik **`Create Web Service`**. Setelah deploy selesai (~2 menit), Render akan memberikan link publik `https://<nama-app>.onrender.com` yang langsung menampilkan tampilan web lengkap beserta petanya saat diklik.
