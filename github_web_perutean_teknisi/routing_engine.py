import io
import math
import time
import numpy as np
import pandas as pd
from k_means_constrained import KMeansConstrained

RADIUS_BUMI_KM = 6371.0
KOORDINAT_STO_DEFAULT = [-6.9140, 107.6550]
KOLOM_TIKET = ["no_tiket", "id_tiket", "titik_distribusi", "alamat", "latitude", "longitude", "jarak_depot_km"]


def hitung_jarak_km(lat1, lon1, lat2, lon2):
    # rumus haversine untuk jarak dua titik koordinat
    p1, l1, p2, l2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dphi = p2 - p1
    dl = l2 - l1
    a = math.sin(dphi / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2.0) ** 2
    return 2.0 * RADIUS_BUMI_KM * math.asin(math.sqrt(min(1.0, max(0.0, a))))


def buat_matriks_jarak(daftar_titik):
    n = len(daftar_titik)
    matriks = np.zeros((n, n), dtype=float)
    for i in range(n):
        for j in range(i + 1, n):
            d = hitung_jarak_km(daftar_titik[i][0], daftar_titik[i][1], daftar_titik[j][0], daftar_titik[j][1])
            matriks[i, j] = d
            matriks[j, i] = d
    return matriks


def tabel_kosong():
    return pd.DataFrame(columns=KOLOM_TIKET)


def rapikan_tabel(df, depot=None):
    sto = depot or list(KOORDINAT_STO_DEFAULT)
    df = df.copy()
    if len(df) == 0:
        return tabel_kosong()

    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    df = df.dropna(subset=["latitude", "longitude"]).reset_index(drop=True)

    df["no_tiket"] = [str(i + 1) for i in range(len(df))]
    df["id_tiket"] = df["id_tiket"].fillna("").astype(str).replace({"": "-"})
    df["titik_distribusi"] = df["titik_distribusi"].fillna("-").astype(str).replace({"": "-"})
    df["alamat"] = df["alamat"].fillna("-").astype(str).replace({"": "-"})
    df["jarak_depot_km"] = [
        round(hitung_jarak_km(sto[0], sto[1], float(row.latitude), float(row.longitude)), 3)
        for row in df.itertuples()
    ]
    return df[KOLOM_TIKET]


def baca_file_tiket(raw_bytes=None, filename="", csv_path=""):
    if raw_bytes is not None:
        nama = filename.lower()
        if nama.endswith(".xlsx") or nama.endswith(".xls"):
            df = pd.read_excel(io.BytesIO(raw_bytes))
        else:
            df = pd.read_csv(io.BytesIO(raw_bytes))
    else:
        df = pd.read_csv(csv_path)

    lat_col = next((c for c in ["latitude", "lat_clean", "lat", "Latitude"] if c in df.columns), None)
    lon_col = next((c for c in ["longitude", "lon_clean", "lon", "lng", "Longitude"] if c in df.columns), None)
    if not lat_col or not lon_col:
        raise ValueError("File harus punya kolom latitude/lat dan longitude/lon.")

    df = df.copy()
    df["latitude"] = pd.to_numeric(df[lat_col], errors="coerce")
    df["longitude"] = pd.to_numeric(df[lon_col], errors="coerce")
    df = df.dropna(subset=["latitude", "longitude"]).reset_index(drop=True)
    if len(df) == 0:
        raise ValueError("Tidak ada baris koordinat yang valid di file.")

    id_col = next((c for c in ["id_tiket", "wo", "ticket_id", "id", "ID_Tiket"] if c in df.columns), None)
    odp_col = next((c for c in ["titik_distribusi", "odp", "dp", "ODP"] if c in df.columns), None)
    addr_col = next((c for c in ["alamat", "address", "lokasi", "Alamat"] if c in df.columns), None)

    hasil = pd.DataFrame()
    hasil["no_tiket"] = [str(i + 1) for i in range(len(df))]
    hasil["id_tiket"] = df[id_col].fillna("").astype(str) if id_col else [f"WO-{i + 1:04d}" for i in range(len(df))]
    hasil["titik_distribusi"] = df[odp_col].fillna("-").astype(str) if odp_col else "-"
    hasil["alamat"] = df[addr_col].fillna("-").astype(str) if addr_col else "-"
    hasil["latitude"] = df["latitude"]
    hasil["longitude"] = df["longitude"]
    hasil["jarak_depot_km"] = 0.0
    return rapikan_tabel(hasil)


def tambah_tiket(df, latitude, longitude, id_tiket="", titik_distribusi="-", alamat="-", depot=None):
    if not (-90.0 <= latitude <= 90.0 and -180.0 <= longitude <= 180.0):
        raise ValueError("Koordinat latitude/longitude tidak valid.")
    urutan = len(df) + 1
    kode = id_tiket.strip() or f"WO-{urutan:04d}"
    odp = titik_distribusi.strip() or "-"
    ket = alamat.strip() or f"Koordinat {latitude:.5f}, {longitude:.5f}"

    baris_baru = pd.DataFrame([{
        "no_tiket": str(urutan),
        "id_tiket": kode,
        "titik_distribusi": odp,
        "alamat": ket,
        "latitude": float(latitude),
        "longitude": float(longitude),
        "jarak_depot_km": 0.0,
    }])
    gabung = pd.concat([df, baris_baru], ignore_index=True) if len(df) else baris_baru
    return rapikan_tabel(gabung, depot=depot)


def parse_input_massal(df, raw_text, depot=None):
    jumlah_tambah = 0
    df_sekarang = df.copy()

    for baris in raw_text.splitlines():
        teks = baris.strip()
        if not teks:
            continue
        pemisah = "\t" if "\t" in teks else (";" if ";" in teks else ",")
        bagian = [b.strip() for b in teks.split(pemisah)]

        if len(bagian) == 2:
            lat_s, lon_s = bagian[0], bagian[1]
            id_t, odp, addr = "", "-", "-"
        elif len(bagian) == 3:
            id_t, lat_s, lon_s = bagian[0], bagian[1], bagian[2]
            odp, addr = "-", "-"
        elif len(bagian) == 4:
            id_t, odp, lat_s, lon_s = bagian[0], bagian[1], bagian[2], bagian[3]
            addr = "-"
        elif len(bagian) >= 5:
            id_t, odp = bagian[0], bagian[1]
            lat_s, lon_s = bagian[-2], bagian[-1]
            addr = ", ".join(bagian[2:-2]).strip() or "-"
        else:
            raise ValueError(f"Format baris salah: '{teks}'")

        try:
            lat_v = float(lat_s.replace(",", "."))
            lon_v = float(lon_s.replace(",", "."))
        except ValueError as err:
            raise ValueError(f"Angka koordinat salah pada baris: '{teks}'") from err

        df_sekarang = tambah_tiket(df_sekarang, lat_v, lon_v, id_t, odp, addr, depot=depot)
        jumlah_tambah += 1

    if jumlah_tambah == 0:
        raise ValueError("Belum ada koordinat yang dimasukkan.")
    return df_sekarang, jumlah_tambah


def hapus_tiket(df, index_1based, depot=None):
    if index_1based < 1 or index_1based > len(df):
        raise IndexError("Tiket tidak ditemukan.")
    sisa = df.drop(df.index[index_1based - 1]).reset_index(drop=True)
    return rapikan_tabel(sisa, depot=depot)


def ringkasan_tiket(df, depot):
    bersih = rapikan_tabel(df, depot=depot)
    jarak = bersih["jarak_depot_km"].astype(float).tolist() if len(bersih) else []
    n = len(bersih)
    return {
        "total_tickets": n,
        "unique_coords": int(len(bersih[["latitude", "longitude"]].drop_duplicates())) if n else 0,
        "depot": depot,
        "max_dist_km": round(max(jarak), 2) if jarak else 0.0,
        "avg_dist_km": round(sum(jarak) / len(jarak), 2) if jarak else 0.0,
        "tickets": [
            {
                "index_1based": i + 1,
                "no_tiket": str(r.no_tiket),
                "id_tiket": str(r.id_tiket),
                "titik_distribusi": str(r.titik_distribusi),
                "alamat": str(r.alamat),
                "latitude": float(r.latitude),
                "longitude": float(r.longitude),
                "jarak_depot_km": float(r.jarak_depot_km),
            }
            for i, r in enumerate(bersih.itertuples())
        ],
    }


def panjang_rute(rute, matriks, depot=0):
    if not rute:
        return 0.0
    total = matriks[depot, rute[0]] + matriks[rute[-1], depot]
    for a, b in zip(rute[:-1], rute[1:]):
        total += matriks[a, b]
    return float(total)


def urutkan_terdekat(titik_idx, matriks, depot=0):
    sisa = set(titik_idx)
    posisi = depot
    urutan = []
    while sisa:
        berikut = min(sisa, key=lambda x: matriks[posisi, x])
        urutan.append(berikut)
        sisa.remove(berikut)
        posisi = berikut
    return urutan


def rapikan_2opt(rute, matriks, depot=0):
    if len(rute) < 3:
        return list(rute)
    jalur = [depot] + list(rute) + [depot]
    for _ in range(150):
        berubah = False
        for i in range(1, len(jalur) - 2):
            for j in range(i + 1, len(jalur) - 1):
                selisih = (
                    matriks[jalur[i - 1], jalur[j]]
                    + matriks[jalur[i], jalur[j + 1]]
                    - matriks[jalur[i - 1], jalur[i]]
                    - matriks[jalur[j], jalur[j + 1]]
                )
                if selisih < -1e-9:
                    jalur[i : j + 1] = jalur[i : j + 1][::-1]
                    berubah = True
        if not berubah:
            break
    return jalur[1:-1]


def nilai_objektif(panjang_tiap_rute):
    return float(sum(panjang_tiap_rute) + max(panjang_tiap_rute))


def biaya_sisip(rute, titik, matriks):
    if not rute:
        return 2.0 * float(matriks[0, titik]), 0
    best_biaya = float(matriks[0, titik] + matriks[titik, rute[0]] - matriks[0, rute[0]])
    best_pos = 0
    for i in range(len(rute) - 1):
        b = float(matriks[rute[i], titik] + matriks[titik, rute[i + 1]] - matriks[rute[i], rute[i + 1]])
        if b < best_biaya:
            best_biaya, best_pos = b, i + 1
    b = float(matriks[rute[-1], titik] + matriks[titik, 0] - matriks[rute[-1], 0])
    if b < best_biaya:
        best_biaya, best_pos = b, len(rute)
    return best_biaya, best_pos


def selisih_hapus(rute, pos, matriks):
    titik = rute[pos]
    sebelum = rute[pos - 1] if pos > 0 else 0
    sesudah = rute[pos + 1] if pos < len(rute) - 1 else 0
    return float(matriks[sebelum, titik] + matriks[titik, sesudah] - matriks[sebelum, sesudah])


def bagi_dan_optimasi_rute(coords, matriks, k):
    n = len(coords)
    if k == 1:
        return [rapikan_2opt(urutkan_terdekat(list(range(1, n + 1)), matriks), matriks)]

    min_tiket = n // k
    max_tiket = math.ceil(n / k)

    # bagi area dulu sesuai kuota seimbang per teknisi
    label = KMeansConstrained(
        n_clusters=k,
        size_min=min_tiket,
        size_max=max_tiket,
        random_state=42,
    ).fit_predict(coords)

    rute_awal = []
    for t in range(k):
        anggota = [i + 1 for i, lbl in enumerate(label) if lbl == t]
        rute_awal.append(rapikan_2opt(urutkan_terdekat(anggota, matriks), matriks))

    if n <= k:
        return rute_awal

    # cari tetangga terdekat tiap titik untuk penyempurnaan rute
    tetangga_k = min(6, max(1, n - 1))
    tetangga = {
        p: [int(q) + 1 for q in np.argsort(matriks[p, 1:])[: tetangga_k + 1] if int(q) + 1 != p][:tetangga_k]
        for p in range(1, n + 1)
    }

    rng = np.random.default_rng(42)
    rs = [list(r) for r in rute_awal]
    ls = [panjang_rute(r, matriks) for r in rs]
    posisi_teknisi = {p: idx for idx, r in enumerate(rs) for p in r}

    skor = nilai_objektif(ls)
    best_skor = skor
    best_rs = [list(r) for r in rs]

    suhu = max(1e-6, 0.005 * skor)
    iterasi = 40000 if n >= 30 else max(2500, n * 500)
    pendingin = 0.001 ** (1.0 / max(1, iterasi))
    mulai = time.time()

    for it in range(iterasi):
        if it % 1024 == 0 and (time.time() - mulai) > 6.0:
            break
        suhu *= pendingin
        a = int(rng.integers(1, n + 1))
        ia = posisi_teknisi[a]
        nb = tetangga[a]
        if not nb:
            continue
        b = nb[int(rng.integers(len(nb)))]
        ib = posisi_teknisi[b]
        if ib == ia:
            continue

        pos_a = rs[ia].index(a)
        hemat_a = selisih_hapus(rs[ia], pos_a, matriks)
        ls_baru = list(ls)

        if rng.random() < 0.5 and len(rs[ia]) - 1 >= min_tiket and len(rs[ib]) + 1 <= max_tiket:
            mode = "pindah"
            biaya, ins = biaya_sisip(rs[ib], a, matriks)
            ls_baru[ia] = ls[ia] - hemat_a
            ls_baru[ib] = ls[ib] + biaya
        else:
            mode = "tukar"
            pos_b = rs[ib].index(b)
            hemat_b = selisih_hapus(rs[ib], pos_b, matriks)
            ra = rs[ia][:pos_a] + rs[ia][pos_a + 1 :]
            rb = rs[ib][:pos_b] + rs[ib][pos_b + 1 :]
            biaya_b, ins_b = biaya_sisip(ra, b, matriks)
            biaya_a, ins_a = biaya_sisip(rb, a, matriks)
            ls_baru[ia] = ls[ia] - hemat_a + biaya_b
            ls_baru[ib] = ls[ib] - hemat_b + biaya_a

        skor_baru = nilai_objektif(ls_baru)
        delta = skor_baru - skor
        if delta < 0 or rng.random() < math.exp(-delta / max(suhu, 1e-12)):
            if mode == "pindah":
                rs[ia].pop(pos_a)
                rs[ib].insert(ins, a)
                posisi_teknisi[a] = ib
            else:
                ra.insert(ins_b, b)
                rb.insert(ins_a, a)
                rs[ia], rs[ib] = ra, rb
                posisi_teknisi[a], posisi_teknisi[b] = ib, ia
            ls, skor = ls_baru, skor_baru
            if skor < best_skor - 1e-9:
                best_skor = skor
                best_rs = [list(r) for r in rs]

    return [rapikan_2opt(r, matriks) for r in best_rs]


def buat_teks_whatsapp(nama_teknisi, jarak_km, daftar_stop):
    baris = [
        f"*PENUGASAN RUTE {nama_teknisi.upper()}*",
        f"Total Tugas: {len(daftar_stop)} tiket | Estimasi Jarak: {jarak_km:.2f} km",
        "",
    ]
    for s in daftar_stop:
        odp_info = f" ({s['titik_distribusi']})" if s["titik_distribusi"] not in ("", "-") else ""
        baris.append(
            f"{s['seq']}. *{s['id_tiket']}*{odp_info}\n"
            f"   Alamat: {s['alamat']}\n"
            f"   Maps: https://www.google.com/maps?q={s['latitude']:.6f},{s['longitude']:.6f}"
        )
    return "\n".join(baris)


def buat_rute_teknisi(df, k=5, depot=None, tech_names=None):
    mulai = time.time()
    sto = depot or list(KOORDINAT_STO_DEFAULT)
    bersih = rapikan_tabel(df, depot=sto)
    n = len(bersih)

    if n == 0:
        raise ValueError("Daftar tiket masih kosong. Tambahkan tiket terlebih dahulu.")
    if k < 1:
        raise ValueError("Jumlah teknisi minimal 1 orang.")
    if k > n:
        raise ValueError(f"Jumlah teknisi ({k}) melebihi jumlah tiket ({n}).")

    coords = bersih[["latitude", "longitude"]].values.astype(float)
    matriks = buat_matriks_jarak([sto] + coords.tolist())
    grup_rute = bagi_dan_optimasi_rute(coords, matriks, k)

    nama_list = []
    isian = [nm.strip() for nm in (tech_names or []) if nm.strip()]
    for i in range(k):
        nama_list.append(isian[i] if i < len(isian) else f"Teknisi {i + 1}")

    hasil_rute = []
    daftar_km = []

    for tid, pts in enumerate(grup_rute):
        jarak_rute = round(panjang_rute(pts, matriks), 2)
        daftar_km.append(jarak_rute)
        stops = []
        for seq, t_idx in enumerate(pts, start=1):
            row = bersih.iloc[t_idx - 1]
            lat_f = float(row["latitude"])
            lon_f = float(row["longitude"])
            stops.append({
                "seq": seq,
                "index_1based": int(t_idx),
                "id_tiket": str(row["id_tiket"]),
                "titik_distribusi": str(row["titik_distribusi"]),
                "alamat": str(row["alamat"]),
                "latitude": lat_f,
                "longitude": lon_f,
                "jarak_depot_km": float(row["jarak_depot_km"]),
                "maps_url": f"https://www.google.com/maps?q={lat_f:.6f},{lon_f:.6f}",
            })

        hasil_rute.append({
            "tech_id": tid + 1,
            "tech_name": nama_list[tid],
            "distance_km": jarak_rute,
            "ticket_count": len(stops),
            "wa_message": buat_teks_whatsapp(nama_list[tid], jarak_rute, stops),
            "stops": stops,
        })

    total_km = round(sum(daftar_km), 2)
    max_km = round(max(daftar_km), 2) if daftar_km else 0.0
    min_km = round(min(daftar_km), 2) if daftar_km else 0.0
    avg_km = round(total_km / k, 2) if k > 0 else 0.0
    bawah, sisa = divmod(n, k)

    return {
        "config": {
            "n_tickets": n,
            "k": k,
            "depot": sto,
            "quota_label": f"{bawah} tiket/teknisi" if sisa == 0 else f"{bawah}–{bawah + 1} tiket/teknisi",
        },
        "summary": {
            "total_tickets": n,
            "k": k,
            "total_km": total_km,
            "max_km": max_km,
            "min_km": min_km,
            "avg_km": avg_km,
            "runtime_s": round(time.time() - mulai, 2),
        },
        "routes": hasil_rute,
    }
