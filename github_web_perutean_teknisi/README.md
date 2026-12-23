# Web Pembagian Tugas & Perutean Teknisi Lapangan

Aplikasi web berbasis **Python (FastAPI)** dan **HTML/CSS/Vanilla JavaScript** untuk mengelola antrean titik lokasi workorder pelanggan, membagi beban tugas secara seimbang ke beberapa teknisi aktif, mengoptimalkan urutan rute kunjungan dari titik berangkat Kantor STO, serta mengekspor jadwal penugasan dalam format teks WhatsApp, CSV, dan JSON.

---

## Arsitektur Teknis & Alur Pembuatan Sistem

Aplikasi dibangun dengan memisahkan lapisan **mesin perhitungan rute** (`routing_engine.py`), **layanan REST API** (`main.py`), dan **antarmuka peta/tabel interaktif** (`static/`). Berikut rincian teknis setiap tahapan proses di dalam sistem:

### 1. Ingesti, Parsing, & Normalisasi Data (`routing_engine.py`)
Agar sistem fleksibel menerima data dari input manual maupun file kerja harian, pipeline pemasukan data dibuat melalui tiga jalur ke satu skema tabel standar (`KOLOM_TIKET`):
- **Input Satuan (`tambah_tiket`):** Memvalidasi koordinat (`-90 <= latitude <= 90` dan `-180 <= longitude <= 180`), mengisi nilai default `WO-XXXX` bila `id_tiket` kosong, lalu menggabungkan baris baru ke `DataFrame` aktif.
- **Input Massal (`parse_input_massal`):** Mendukung teks salin-tempel multi-baris dengan deteksi pemisah otomatis (`\t`, `;`, atau `,`) serta empat pola kolom fleksibel (`lat, lon`, `id, lat, lon`, `id, odp, lat, lon`, atau `id, odp, alamat, lat, lon`).
- **Impor File (`baca_file_tiket`):** Membaca berkas `.csv` atau `.xlsx`/`.xls` dari memori (`io.BytesIO`) dan memetakan variasi nama kolom (`latitude`/`lat_clean`/`lat`, `longitude`/`lon_clean`/`lon`/`lng`, `id_tiket`/`wo`, `titik_distribusi`/`odp`, `alamat`/`address`).
- **Normalisasi (`rapikan_tabel`):** Membuang baris yang gagal dikonversi ke angka numerik, menyusun ulang nomor urut (`no_tiket`), dan menghitung jarak awal tiap titik terhadap koordinat STO (`jarak_depot_km`).

### 2. Perhitungan Matriks Jarak Geografis (`hitung_jarak_km`, `buat_matriks_jarak`)
Karena koordinat GPS berbentuk derajat lintang dan bujur di permukaan lengkung bumi, jarak antar titik tidak dihitung memakai jarak Euclidean datar, melainkan formula **Haversine** dengan `RADIUS_BUMI_KM = 6371.0`:
- Fungsi `buat_matriks_jarak` menyusun matriks jarak simetris berukuran `(N + 1) x (N + 1)`.
- Indeks `0` selalu merepresentasikan **titik berangkat Kantor STO** (`KOORDINAT_STO_DEFAULT = [-6.9140, 107.6550]` atau koordinat custom dari antarmuka), sedangkan indeks `1..N` adalah titik lokasi pelanggan.
- Matriks dihitung satu kali di awal eksekusi `buat_rute_teknisi` agar evaluasi rute berikutnya berjalan cepat melalui lookup indeks `matriks[i, j]`.

### 3. Pembagian Kuota Beban Kerja Seimbang (`bagi_dan_optimasi_rute` — Tahap Klastering)
Agar tidak terjadi penumpukan tugas pada satu teknisi saja:
1. Batas kapasitas dihitung dari jumlah tiket `N` dan jumlah teknisi aktif `k` (`min_tiket = N // k` dan `max_tiket = ceil(N / k)`).
2. Titik koordinat pelanggan dikelompokkan memakai `KMeansConstrained(n_clusters=k, size_min=min_tiket, size_max=max_tiket)` sehingga pengelompokan tetap mengikuti kedekatan wilayah geografis sekaligus membatasi selisih jumlah tiket antar teknisi maksimal hanya `1` order.

### 4. Penyusunan Urutan Kunjungan & Penyeimbangan Rute (`urutkan_terdekat`, `rapikan_2opt`, `bagi_dan_optimasi_rute`)
Setelah tiap teknisi mendapatkan kelompok titiknya, sistem menyusun urutan kunjungan pulang-pergi dari STO (`0 -> ... -> 0`):
1. **Rute Awal (`urutkan_terdekat`):** Menyusun rute awal dari titik STO dengan memilih lokasi terdekat berikutnya secara bertahap (*Nearest Neighbor*).
2. **Penghilangan Jalur Bersilangan (`rapikan_2opt`):** Menjalankan iterasi *2-Opt* (`maksimal 150 pass`) untuk membalik segmen rute apabila pertukaran sisi mengurangi total jarak tempuh.
3. **Penyeimbangan Lintas Teknisi:** Pada `N > k`, backend mencari `6` tetangga terdekat tiap titik lalu melakukan pencarian perbaikan berulang dengan dua langkah gerak:
   - `pindah` (*relocate*): memindahkan satu titik ke rute teknisi tetangga sepanjang tetap memenuhi rentang `[min_tiket, max_tiket]`.
   - `tukar` (*swap*): menukar dua titik antara dua teknisi untuk mengurangi lintasan yang tumpang tindih.
4. **Fungsi Objektif (`nilai_objektif`):** Evaluasi tidak hanya melihat `sum(panjang_tiap_rute)`, tetapi `sum(panjang_tiap_rute) + max(panjang_tiap_rute)` sehingga jarak rute terjauh ikut ditekan agar beban perjalanan antar teknisi berimbang. Batas waktu pencarian dijaga maksimal `6` detik per permintaan.

### 5. Layanan REST API & Manajemen State (`main.py`)
Backend dijalankan di atas **FastAPI** dengan model validasi **Pydantic** (`FormTiketManual`, `FormInputMassal`, `FormBuatRute`):
- State antrean tiket, koordinat depot STO, dan hasil perhitungan rute terakhir disimpan di dictionary `data_aktif` selama sesi server berjalan, sehingga aksi tambah/hapus/kosongkan tiket atau ganti titik STO langsung memperbarui ringkasan tanpa memuat ulang halaman.
- Endpoint perutean (`POST /api/route`) menghasilkan payload JSON lengkap berisi `config`, `summary` (`total_km`, `max_km`, `min_km`, `avg_km`, `runtime_s`), serta array `routes` dengan tautan Google Maps (`https://www.google.com/maps?q=lat,lon`) dan teks pesan penugasan WhatsApp (`buat_teks_whatsapp`).
- Data bawaan di repositori menggunakan `sample_tickets_dummy.csv` (`15` titik simulasi Kota Bandung) agar pengujian berjalan tanpa menyertakan data pelanggan produksi.

### 6. Alur Interaktif Frontend (`static/index.html`, `static/app.js`, `static/styles.css`)
Frontend dibuat menggunakan HTML/CSS/Vanilla JavaScript tanpa bundler eksternal agar ringan dijalankan di komputer operasional:
- **Peta Interaktif (`siapkanPeta`, `gambarPetaRute`):** Menggunakan **Leaflet** dengan dua pilihan basemap (*OpenStreetMap* dan *Esri World Imagery*). Status `modeKlik` (`"none"`, `"ticket"`, `"depot"`) mengontrol apakah klik pada peta hanya membuka popup info, mengisi form koordinat tiket baru, atau memindahkan koordinat Kantor STO.
- **Filter Teknisi & Visualisasi (`buatTombolFilterTeknisi`, `gambarGrafik`):** Chip nama teknisi di atas peta dapat di-toggle untuk menampilkan/menyembunyikan jalur `L.polyline` tertentu, sementara **Chart.js** pada tab Jadwal merender dua grafik batang perbandingan jarak (`km`) dan jumlah tiket per teknisi.
- **Sinkronisasi Tab & Ekspor (`isiTabelAntrean`, `isiTabelJadwal`, `updatePratinjauWA`):** Seluruh tabel antrean, jadwal kunjungan, pratinjau pesan WhatsApp, dan tombol unduh `/api/export/csv` maupun `/api/export/json` membaca langsung dari state `dataTiket` dan `hasilRute` di browser serta mendukung filter per teknisi.

---

## Daftar Endpoint API

| Method | Endpoint | Fungsi |
| :--- | :--- | :--- |
| `GET` | `/` | Menyajikan halaman antarmuka web (`static/index.html`) |
| `GET` | `/health` | Cek status server dan jumlah tiket yang sedang dimuat |
| `GET` | `/api/tickets` | Mengambil ringkasan dan daftar seluruh tiket aktif |
| `POST` | `/api/tickets/add` | Menambahkan 1 tiket dari form input manual |
| `POST` | `/api/tickets/bulk` | Mem-parsing dan menambahkan banyak baris koordinat sekaligus |
| `DELETE` | `/api/tickets/{index_1based}` | Menghapus tiket tertentu berdasarkan indeks baris |
| `POST` | `/api/tickets/clear` | Mengosongkan daftar tiket aktif |
| `POST` | `/api/tickets/upload` | Mengunggah berkas antrean `.csv` / `.xlsx` |
| `POST` | `/api/tickets/load-sample` | Memuat ulang 15 titik simulasi dari `sample_tickets_dummy.csv` |
| `POST` | `/api/route` | Menjalankan pembagian dan optimasi rute untuk `k` teknisi |
| `GET` | `/api/export/csv` | Mengunduh jadwal rute dalam format CSV (opsional `?tech_id=`) |
| `GET` | `/api/export/json` | Mengunduh jadwal rute dalam format JSON (opsional `?tech_id=`) |

---

## Struktur Berkas

```text
.
├── index.html                 # Halaman utama web (di root untuk GitHub Pages & FastAPI)
├── main.py                    # Server FastAPI, validasi Pydantic, & endpoint REST API
├── routing_engine.py          # Perhitungan Haversine, klaster seimbang, 2-Opt, & formatter WA
├── sample_tickets_dummy.csv   # 15 titik koordinat simulasi area Kota Bandung
├── static/
│   ├── styles.css             # Styling komponen UI, tabel, kartu KPI, & responsif
│   ├── browser_engine.js      # Mesin perutean JS untuk mode GitHub Pages tanpa server Python
│   └── app.js                 # Pengendali peta Leaflet, grafik Chart.js, & deteksi mode API/browser
├── tests/
│   └── test_api.py            # Pengujian otomatis endpoint halaman, input, perutean, & ekspor
├── RUN_WEB.bat                # Peluncur 1-klik Windows (menyalakan server & membuka browser)
├── requirements.txt           # Dependensi runtime Python
└── render.yaml                # Konfigurasi deployment Python/Uvicorn
```

---

## Ringkasan Penggunaan di Sisi Koorlap (Non-Teknis)

1. **Membuka Web (Windows):** Klik ganda berkas `RUN_WEB.bat` lalu tunggu browser terbuka otomatis di `http://127.0.0.1:8000` (biarkan jendela terminal tetap terbuka selama pemakaian).
2. **Memasukkan Lokasi Order:** Pilih salah satu cara di Panel Kiri atau Tab 2: isi manual, klik **`Ambil Koordinat via Klik Peta`** lalu klik titik lokasi di peta, tempel baris koordinat di kotak *Input Massal*, atau unggah file `.csv`/`.xlsx`.
3. **Membagi Rute Teknisi:** Atur jumlah teknisi aktif (`1–10` orang), isi nama teknisi bila perlu, lalu klik **`Proses Pembagian & Rute Teknisi`**.
4. **Mengirim ke WhatsApp & Excel:** Buka Tab **`Jadwal, WhatsApp & Ekspor`**, pilih nama teknisi, klik **`Salin Teks WhatsApp`** untuk langsung ditempel ke grup/chat teknisi beserta link Google Maps, atau klik **`Ekspor CSV`** untuk mengunduh tabel jadwal ke Excel.

---

## Menjalankan & Pengujian Lokal

```bash
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000
```
- Aplikasi web: `http://127.0.0.1:8000`
- Dokumentasi interaktif OpenAPI: `http://127.0.0.1:8000/docs`
- Unit test seluruh endpoint & validasi kuota rute:
  ```bash
  python -B -m unittest discover -s tests -v
  ```
