# Optimasi Perutean Teknisi Lapangan Berkuota Seimbang (BKM-SA + OSRM)

Repositori ini berisi dataset terbuka, matriks jarak dan durasi jalan raya OSRM statis, kode eksperimen, hasil pengujian, serta gambar publikasi untuk penelitian perutean teknisi pemeliharaan rutin menara BTS 4G LTE berkuota seimbang di **Kota Bandung** menggunakan integrasi dua tahap **Balanced K-Means** dan **Simulated Annealing**.

## Sumber Data & Atribusi
- **Lokasi menara BTS 4G LTE Kota Bandung:** diolah dari basis data terbuka **OpenCelliD Indonesia (`510.csv`, MCC 510, MNC 10)** berlisensi [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) (Unwired Labs, https://opencellid.org).
- **Matriks jarak dan durasi jalan raya asimetris:** dihitung menggunakan **Open Source Routing Machine (OSRM)** profil `driving` berbasis peta jalan **OpenStreetMap** (`© OpenStreetMap contributors`, lisensi ODbL) dan dibekukan sebagai berkas statis (`101 x 101`) pada 21 Desember 2026 agar 100% dapat direproduksi secara luring.

## Struktur Folder
- `data/` — Dataset bersih 100 menara data uji utama (`bandung_utama_100.csv`, peringkat 1–100 `samples` tertinggi non-tol) dan 100 menara terpisah khusus kalibrasi parameter SA (`bandung_kalibrasi_100.csv`, peringkat 101–200), matriks jarak (`*_dist_osrm.csv`) dan durasi (`*_dur_osrm.csv`) OSRM `101 x 101`, audit proyeksi jalan (`*_snap_audit.csv`), `kamus_data.csv`, serta `audit_kota_bandung.json`.
- `src/` — Kode inti dan skrip eksperimen:
  - `optimizer_osrm.py`: Sweep + 2-Opt, Balanced K-Means (Tahap 1), 2-Opt asimetris, Simulated Annealing lintas-rute, Google OR-Tools (*warm start* BKM), dan perhitungan metrik (`D_total`, `D_maks`, `F`, CV populasi, Indeks Keadilan Jain).
  - `preprocess_kota_bandung.py`: Skrip penyaringan baku 6 tahap dari berkas mentah `510.csv` (batas BPS Kota Bandung, LTE, MNC 10, agregasi `eNodeB = cell // 256`, `range <= 1.500 m`, filter bebas jalan tol/layang OSRM).
  - `run_kalibrasi_bandung.py`: Uji pendahuluan kalibrasi dua tahap parameter Simulated Annealing pada 100 menara kalibrasi terpisah (`24` kombinasi × `10` seed = `240` run, 0% kebocoran data uji).
  - `run_evaluasi_bandung.py`: Evaluasi utama pada 100 menara BTS Kota Bandung (30 run acak BKM-SA, Google OR-Tools 2,2 dtk & 3,0 dtk, ablasi 30 seed, serta uji Mann-Whitney U dan Wilcoxon).
  - `generate_all_figures.py`: Pembangkit 5 gambar publikasi 300 DPI.
- `results/` — Ringkasan hasil pengujian CSV dan JSON (`master_kota_bandung.json`, detail 30 run, ablasi, OR-Tools, kalibrasi, dan rute solusi median `seed 2700`).
- `figures/` — Gambar 1 hingga Gambar 5 beresolusi 300 DPI.

## Lingkungan Pengujian & Cara Menjalankan
Seluruh eksperimen dijalankan pada **Windows 11 64-bit**, **AMD Ryzen 5 5600H (6 core, 12 thread)**, **RAM 8 GB**, dan **Python 3.12.5**.

```bash
pip install -r requirements.txt

# 1. Jalankan kalibrasi dua tahap pada 100 menara kalibrasi terpisah
python src/run_kalibrasi_bandung.py

# 2. Jalankan evaluasi utama pada 100 menara data uji Kota Bandung
python src/run_evaluasi_bandung.py

# 3. Render ulang seluruh 5 gambar publikasi
python src/generate_all_figures.py
```

## Ringkasan Hasil Utama (100 Menara BTS Non-Tol Kota Bandung, k = 5 Teknisi)
| Metode | `D_total` (km) | `D_maks` (km) | `F` (km) | Indeks Jain | Waktu (dtk) | `p_Holm` |
|---|---:|---:|---:|---:|---:|---:|
| Sweep + 2-Opt | 222,57 | 53,87 | 276,44 | 0,9797 | 0,065 | – |
| Balanced K-Means (Tahap 1) | 232,87 | 66,46 | 299,32 | 0,9420 | 0,058 | – |
| Google OR-Tools (2,2 dtk, 10 run) | 200,48 ± 0,00 | 52,59 ± 0,00 | 253,07 ± 0,00 | 0,9558 | 2,20 | `< 0,0001` |
| Google OR-Tools (3,0 dtk, 10 run) | 198,10 ± 0,00 | 52,59 ± 0,00 | 250,69 ± 0,00 | 0,9584 | 3,01 | `< 0,0001` |
| Usulan: BKM-SA (Median, Seed 2700) | 194,16 | 43,31 | 237,47 | 0,9736 | 1,93 | – |
| Usulan: BKM-SA (30 seed: 100–3000) | **191,70 ± 4,70** | **46,10 ± 2,23** | **237,79 ± 4,63** | **0,9607** | **1,99** | Acuan |

*Catatan: `p_Holm` merupakan nilai-p terkoreksi Holm-Bonferroni atas empat uji statistik pada satu instans uji ini (BKM-SA vs OR-Tools 2,2 dtk & 3,0 dtk serta ablasi inisialisasi 30 seed terpisah `42–71`: Mann-Whitney `p = 0,0215` dan Wilcoxon `p = 0,0310`, keduanya `p_Holm = 0,0430`).*
