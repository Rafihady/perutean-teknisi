# Optimasi Perutean Teknisi Lapangan (Balanced K-Means + Simulated Annealing)

Repositori kode pengujian, instans sintetis OSRM, dan ringkasan hasil eksperimen untuk penelitian perutean teknisi lapangan berkuota seimbang (100 tiket, 5 teknisi, kuota 20 tiket per teknisi) berbasis jarak jalan raya asimetris OSRM di wilayah perkotaan Bandung.

## Struktur Folder

- `data/`
  - `kalibrasi_sintetis_10inst/`: 10 instans sintetis perkotaan terklaster (`seed 7001-7010`) khusus untuk kalibrasi parameter Simulated Annealing.
  - `uji_sintetis_10inst/`: 10 instans uji sintetis baru (`seed 8001-8010`) khusus untuk validasi generalisasi lintas instans.
- `src/`
  - `optimizer_osrm.py`: implementasi Nearest Neighbor, 2-Opt asimetris, Sweep + 2-Opt, Balanced K-Means Tahap 1, Google OR-Tools (*warm start* BKM), Simulated Annealing Tahap 2, dan fungsi evaluasi metrik.
  - `fetch_osrm_matrix.py`: skrip penarikan matriks jarak dan durasi OSRM dari koordinat anonim empat desimal.
  - `run_calibration_10inst.py`: kalibrasi dua tahap parameter Simulated Annealing pada 10 instans kalibrasi sintetis.
  - `run_real_100_evaluation.py`: skrip pengujian utama pada 100 tiket nyata (Sweep + 2-Opt, BKM Tahap 1, OR-Tools 10 run, BKM-SA seed 42 dan 30 run acak, serta ablasi 30 seed).
  - `run_test_10inst.py`: evaluasi lintas 10 instans uji sintetis baru beserta uji Wilcoxon dan Mann-Whitney U.
  - `render_gambar5.py`: skrip pembuatan peta komparasi rute jalan raya (Gambar 5).
- `results/`
  - Ringkasan keluaran CSV dan JSON seluruh pengujian (kalibrasi, 30 run, OR-Tools 10 run, ablasi 30 seed, validasi 10 instans uji, serta urutan indeks rute).

## Cara Menjalankan

Pengujian dijalankan pada Python 3.12.5. Instal dependensi terlebih dahulu:

```bash
pip install -r requirements.txt
```

Pengujian yang dapat langsung dijalankan menggunakan data sintetis pada repositori ini:

```bash
python src/run_calibration_10inst.py
python src/run_test_10inst.py
```

Untuk menjalankan skrip evaluasi kasus nyata (`src/run_real_100_evaluation.py` dan `src/render_gambar5.py`), letakkan berkas `dataset_anonim_100.csv`, `matriks_jarak_osrm_101x101.csv`, dan `matriks_durasi_osrm_101x101.csv` ke dalam folder `data/`.

## Ketersediaan Data dan Atribusi Peta

Dataset anonim 100 tiket nyata beserta matriks jarak dan durasi OSRM statis tidak dipublikasikan secara terbuka pada repositori ini demi kepatuhan privasi dan kerahasiaan data operasional, serta tersedia dari penulis berdasarkan permintaan yang wajar untuk keperluan verifikasi akademik.

Matriks jarak dan durasi pada instans sintetis diturunkan dari peta OpenStreetMap melalui Open Source Routing Machine (OSRM), data peta oleh © OpenStreetMap contributors (ODbL).
