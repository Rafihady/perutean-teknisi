"""
Preprocessing 100% khusus wilayah administratif resmi Kota Bandung
(BPS Kota Bandung: 6°50'38"-6°58'50" LS, 107°33'09"-107°43'50" BT ->
lat [-6.9806, -6.8439], lon [107.5525, 107.7306]) dari berkas resmi
OpenCelliD Indonesia (510.csv, lisensi CC BY-SA 4.0).

Menghasilkan 2 himpunan 100 menara BTS 4G LTE fisik unik (eNodeB) non-jalan tol
yang sepenuhnya saling lepas (0 tumpang tindih):
  - Rank   1-100: bandung_utama_100.csv     -> Data uji utama (samples 7-50)
  - Rank 101-200: bandung_kalibrasi_100.csv -> Data kalibrasi parameter SA (0% data leakage)

Sekaligus menarik dan membekukan matriks jarak (km) & durasi (menit) jalan raya OSRM 101x101
untuk kedua himpunan terhadap depot pusat Kota Bandung (Jl. Sumatra / Jl. Lembong, -6.9177, 107.6134).
"""

import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
# Unduh berkas resmi OpenCelliD Indonesia (510.csv) dari https://opencellid.org/downloads.php
# lalu simpan pada folder data/510.csv jika ingin mengulang preprocessing dari awal.
RAW_CSV = ROOT / "data" / "510.csv"
DATA_DIR = ROOT / "data"

RAW_COLS = [
    "radio", "mcc", "net", "area", "cell", "unit",
    "lon", "lat", "range", "samples", "changeable",
    "created", "updated", "averageSignal",
]

# Batas geografis resmi Kota Bandung (BPS Kota Bandung)
LAT_MIN, LAT_MAX = -6.9806, -6.8439
LON_MIN, LON_MAX = 107.5525, 107.7306
DEPOT = (-6.9177, 107.6134)  # Pusat Kota Bandung (Jl. Sumatra / Jl. Lembong, snap 4,1 m)
MAX_RANGE_M = 1500
MAX_DEPOT_ASYM_KM = 8.0
FORBIDDEN_ROAD_KEYWORDS = ("tol", "simpang susun", "jalan layang", "flyover")
OSRM_TABLE = "https://router.project-osrm.org/table/v1/driving"


def is_restricted_road(name: str) -> bool:
    low = str(name or "").lower()
    return any(kw in low for kw in FORBIDDEN_ROAD_KEYWORDS)


def osrm_get(url: str, retries: int = 4):
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Academic-VRP-Research/1.0"})
            with urllib.request.urlopen(req, timeout=40) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if data.get("code") == "Ok":
                return data
            raise RuntimeError(f"OSRM code != Ok: {data}")
        except Exception:
            if attempt == retries - 1:
                raise
            time.sleep(1.5 * (attempt + 1))


def haversine_matrix(coords):
    c = np.radians(np.asarray(coords, dtype=float))
    lat = c[:, 0][:, None]
    lon = c[:, 1][:, None]
    a = (
        np.sin((lat - lat.T) / 2) ** 2
        + np.cos(lat) * np.cos(lat.T) * np.sin((lon - lon.T) / 2) ** 2
    )
    return 2 * 6371.0 * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def filter_nontoll_all(df_hq: pd.DataFrame):
    valid_mask, road_names, snap_ms = [], [], []
    for start in range(0, len(df_hq), 50):
        b = df_hq.iloc[start : start + 50]
        coords = [DEPOT] + list(zip(b["lat"].astype(float), b["lon"].astype(float)))
        c_str = ";".join(f"{lo:.6f},{la:.6f}" for la, lo in coords)
        idx_str = ";".join(str(i) for i in range(1, len(coords)))
        d_out = osrm_get(f"{OSRM_TABLE}/{c_str}?sources=0&destinations={idx_str}&annotations=distance")
        d_in = osrm_get(f"{OSRM_TABLE}/{c_str}?sources={idx_str}&destinations=0&annotations=distance")
        for k, wp in enumerate(d_in["sources"]):
            rn = wp.get("name", "") or ""
            do_val = d_out["distances"][0][k]
            di_val = d_in["distances"][k][0]
            if do_val is None or di_val is None:
                valid_mask.append(False)
            else:
                do_km = do_val / 1000.0
                di_km = di_val / 1000.0
                bad = is_restricted_road(rn) or abs(do_km - di_km) > MAX_DEPOT_ASYM_KM
                valid_mask.append(not bad)
            road_names.append(rn)
            snap_ms.append(round(float(wp.get("distance", np.nan)), 2))
        time.sleep(0.35)
    out = df_hq.copy()
    out["osrm_road"] = road_names
    out["osrm_snap_m"] = snap_ms
    out["valid_nontoll"] = valid_mask
    return out


def fetch_matrix_101(df_100: pd.DataFrame, tag: str):
    coords = [DEPOT] + list(zip(df_100["lat"].astype(float), df_100["lon"].astype(float)))
    labels = ["DEPOT"] + df_100["site_id"].tolist()
    n_all = len(coords)
    dist_m = np.full((n_all, n_all), np.nan, dtype=float)
    dur_s = np.full((n_all, n_all), np.nan, dtype=float)
    snap_info = {}
    blocks = [list(range(0, 34)), list(range(34, 68)), list(range(68, n_all))]

    req_no = 0
    for s_idx in blocks:
        for d_idx in blocks:
            req_no += 1
            uniq = sorted(set(s_idx) | set(d_idx))
            pos = {g: i for i, g in enumerate(uniq)}
            coord_str = ";".join(f"{coords[g][1]:.6f},{coords[g][0]:.6f}" for g in uniq)
            s_str = ";".join(str(pos[g]) for g in s_idx)
            d_str = ";".join(str(pos[g]) for g in d_idx)
            url = f"{OSRM_TABLE}/{coord_str}?sources={s_str}&destinations={d_str}&annotations=distance,duration"
            data = osrm_get(url)
            sub_d = np.array(data["distances"], dtype=float)
            sub_t = np.array(data["durations"], dtype=float)
            for i_loc, i_glob in enumerate(s_idx):
                for j_loc, j_glob in enumerate(d_idx):
                    dist_m[i_glob, j_glob] = sub_d[i_loc, j_loc]
                    dur_s[i_glob, j_glob] = sub_t[i_loc, j_loc]
            for i_loc, i_glob in enumerate(s_idx):
                if i_glob not in snap_info:
                    wp = data["sources"][i_loc]
                    snap_info[i_glob] = {
                        "site_id": labels[i_glob],
                        "orig_lat": coords[i_glob][0],
                        "orig_lon": coords[i_glob][1],
                        "snap_lat": wp["location"][1],
                        "snap_lon": wp["location"][0],
                        "snap_distance_m": round(float(wp.get("distance", np.nan)), 2),
                        "road_name": wp.get("name", "") or "",
                    }
            time.sleep(0.35)

    assert not np.isnan(dist_m).any() and not np.isnan(dur_s).any(), f"NaN pada OSRM {tag}"
    dist_km = dist_m / 1000.0
    dur_min = dur_s / 60.0
    np.fill_diagonal(dist_km, 0.0)
    np.fill_diagonal(dur_min, 0.0)

    hav_km = haversine_matrix(coords)
    mask = hav_km > 0.1
    ratios = dist_km[mask] / hav_km[mask]
    asym = np.abs(dist_km - dist_km.T)
    snap_df = pd.DataFrame([snap_info[i] for i in range(n_all)])

    stats = {
        "tag": tag,
        "depot_snap_m": float(snap_df.iloc[0]["snap_distance_m"]),
        "depot_road": str(snap_df.iloc[0]["road_name"]),
        "snap_med_m": round(float(snap_df["snap_distance_m"].median()), 2),
        "snap_max_m": round(float(snap_df["snap_distance_m"].max()), 2),
        "osrm_hav_mean": round(float(ratios.mean()), 3),
        "osrm_hav_med": round(float(np.median(ratios)), 3),
        "asym_mean_km": round(float(asym.mean()), 3),
        "asym_med_km": round(float(np.median(asym)), 3),
        "asym_max_km": round(float(asym.max()), 3),
        "depot_out_min_km": round(float(dist_km[0, 1:].min()), 2),
        "depot_out_med_km": round(float(np.median(dist_km[0, 1:])), 2),
        "depot_out_mean_km": round(float(dist_km[0, 1:].mean()), 2),
        "depot_out_sd_km": round(float(dist_km[0, 1:].std(ddof=1)), 2),
        "depot_out_max_km": round(float(dist_km[0, 1:].max()), 2),
        "depot_out_max_id": labels[1 + int(np.argmax(dist_km[0, 1:]))],
        "depot_in_max_km": round(float(dist_km[1:, 0].max()), 2),
        "depot_in_max_id": labels[1 + int(np.argmax(dist_km[1:, 0]))],
    }
    return labels, dist_km, dur_min, snap_df, stats


def build_kamus_data(out_path: Path):
    rows = [
        ("radio", "Teks", "Teknologi jaringan (LTE/GSM/NR)", "Dipakai filter lalu dibuang", "Disaring radio == LTE lalu dibuang karena konstan di seluruh baris"),
        ("mcc", "Integer", "Kode negara (510 = Indonesia)", "Dipakai filter lalu dibuang", "Konstan bernilai 510 di seluruh baris"),
        ("net", "Integer", "Kode operator (10 = Telkomsel)", "Dipakai filter lalu dibuang", "Disaring satu operator (net == 10) lalu dibuang karena konstan"),
        ("area", "Integer", "Tracking Area Code (TAC)", "Dibuang", "Tidak digunakan dalam klasterisasi maupun optimasi rute"),
        ("cell", "Integer", "Identitas sel LTE 28-bit (ECI)", "Diturunkan lalu dibuang", "Dipakai menurunkan identitas menara fisik eNodeB = cell // 256"),
        ("unit", "Integer", "Physical Cell ID (PCI)", "Dibuang", "Mayoritas bernilai 0 dan tidak relevan untuk perutean"),
        ("lon", "Float", "Bujur estimasi menara (WGS84)", "Dipertahankan", "Koordinat input OSRM dan Balanced K-Means (lolos filter non-tol Kota Bandung)"),
        ("lat", "Float", "Lintang estimasi menara (WGS84)", "Dipertahankan", "Koordinat input OSRM dan Balanced K-Means (lolos filter non-tol Kota Bandung)"),
        ("range", "Integer", "Radius estimasi akurasi (meter)", "Dipertahankan (range_m)", "Filter akurasi <= 1.500 m dan bukti mutu spasial koordinat"),
        ("samples", "Integer", "Jumlah pengukuran sinyal", "Dipertahankan", "Kunci peringkat deterministik seleksi batch berdasarkan keandalan posisi"),
        ("changeable", "Integer", "Penanda posisi estimasi (1) / tetap (0)", "Dibuang", "Konstan bernilai 1 di seluruh wilayah Kota Bandung"),
        ("created", "Integer", "Unix timestamp pencatatan awal", "Dibuang", "Tidak dipakai dalam seleksi maupun optimasi rute"),
        ("updated", "Integer", "Unix timestamp pembaruan terakhir", "Dipakai tie-breaker lalu dibuang", "Penentu urutan jika seri dan verifikasi kemutakhiran data (2025-2026)"),
        ("averageSignal", "Integer", "Rata-rata kuat sinyal (dBm)", "Dibuang", "Mayoritas bernilai 0 dan tidak memengaruhi jarak tempuh"),
        ("site_id", "Teks", "Kode simpul eksperimen (B001-B100)", "Kolom baru", "Identitas ringkas tiap menara pada tabel dan visualisasi rute"),
        ("enodeb", "Integer", "Identitas menara fisik (cell // 256)", "Kolom turunan", "Jejak audit ke berkas OpenCelliD 510.csv agar 100% dapat diverifikasi ulang"),
    ]
    pd.DataFrame(
        rows, columns=["atribut", "tipe_data", "deskripsi", "status", "alasan"]
    ).to_csv(out_path, index=False)


def main():
    assert RAW_CSV.exists(), f"File sumber tidak ditemukan: {RAW_CSV}"
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(RAW_CSV, names=RAW_COLS, header=None)
    n0 = len(df)
    df = df.dropna(subset=["radio", "mcc", "net", "cell", "lat", "lon", "range", "samples"])

    # Filter batas administratif resmi Kota Bandung (BPS)
    df_kota = df[
        (df["lat"].between(LAT_MIN, LAT_MAX)) & (df["lon"].between(LON_MIN, LON_MAX))
    ].copy()
    n1 = len(df_kota)

    df_lte = df_kota[
        (df_kota["radio"] == "LTE") & (df_kota["mcc"] == 510) & (df_kota["net"] == 10)
    ].copy()
    n2 = len(df_lte)

    df_lte["enodeb"] = df_lte["cell"] // 256
    df_lte = df_lte.sort_values(
        ["samples", "range", "updated", "cell"],
        ascending=[False, True, False, True],
    )
    df_enob = df_lte.drop_duplicates(subset=["enodeb"], keep="first").copy()
    n3 = len(df_enob)

    df_hq = df_enob[df_enob["range"] <= MAX_RANGE_M].copy()
    n4_range = len(df_hq)
    df_hq = df_hq.drop_duplicates(subset=["lat", "lon"], keep="first").reset_index(drop=True)
    n4_uniq = len(df_hq)

    print(f"Memeriksa akses jalan umum OSRM (non-tol/layang) untuk {n4_uniq} menara HQ Kota Bandung...", flush=True)
    df_checked = filter_nontoll_all(df_hq)
    n_removed_tol = int((~df_checked["valid_nontoll"]).sum())
    df_valid = df_checked[df_checked["valid_nontoll"]].copy().reset_index(drop=True)
    n5_valid = len(df_valid)
    assert n5_valid >= 200, f"Kandidat valid Kota Bandung hanya {n5_valid} (< 200)!"

    query_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    batches = [
        ("utama",     "bandung_utama_100",     "B",   0, 100),
        ("kalibrasi", "bandung_kalibrasi_100", "C", 100, 200),
    ]

    all_enodebs = []
    batch_meta = {}
    for role, stem, pfx, lo_i, hi_i in batches:
        blk = df_valid.iloc[lo_i:hi_i].copy().reset_index(drop=True)
        upd_min = pd.to_datetime(blk["updated"], unit="s", utc=True).min().strftime("%Y-%m-%d")
        upd_max = pd.to_datetime(blk["updated"], unit="s", utc=True).max().strftime("%Y-%m-%d")
        blk["site_id"] = [f"{pfx}{i + 1:03d}" for i in range(len(blk))]
        out_df = blk[["site_id", "enodeb", "lat", "lon", "range", "samples"]].rename(
            columns={"range": "range_m"}
        )
        all_enodebs.extend(out_df["enodeb"].tolist())
        out_df.to_csv(DATA_DIR / f"{stem}.csv", index=False)

        print(f"Menarik matriks OSRM 101x101 untuk {stem} ({role}, Rank {lo_i+1}-{hi_i})...", flush=True)
        labels, dist_km, dur_min, snap_df, stats = fetch_matrix_101(out_df, stem)
        pd.DataFrame(dist_km, index=labels, columns=labels).to_csv(DATA_DIR / f"{stem}_dist_osrm.csv")
        pd.DataFrame(dur_min, index=labels, columns=labels).to_csv(DATA_DIR / f"{stem}_dur_osrm.csv")
        snap_df.to_csv(DATA_DIR / f"{stem}_snap_audit.csv", index=False)

        stats.update({
            "role": role,
            "rank_start": lo_i + 1,
            "rank_end": hi_i,
            "samples_min": int(out_df["samples"].min()),
            "samples_max": int(out_df["samples"].max()),
            "range_min_m": int(out_df["range_m"].min()),
            "range_med_m": float(out_df["range_m"].median()),
            "range_max_m": int(out_df["range_m"].max()),
            "lat_min": round(float(out_df["lat"].min()), 4),
            "lat_max": round(float(out_df["lat"].max()), 4),
            "lon_min": round(float(out_df["lon"].min()), 4),
            "lon_max": round(float(out_df["lon"].max()), 4),
            "updated_min_utc": upd_min,
            "updated_max_utc": upd_max,
            "query_utc": query_utc,
        })
        batch_meta[role] = stats
        print(
            f"  [OK] {stem}: samples={stats['samples_min']}..{stats['samples_max']}, "
            f"depot->BTS med={stats['depot_out_med_km']} km, max={stats['depot_out_max_km']} km ({stats['depot_out_max_id']}), "
            f"OSRM/Hav={stats['osrm_hav_mean']}x, asym mean={stats['asym_mean_km']} km (max={stats['asym_max_km']} km)",
            flush=True,
        )

    assert len(all_enodebs) == 200 and len(set(all_enodebs)) == 200, "Terdeteksi overlap eNodeB!"
    build_kamus_data(DATA_DIR / "kamus_data.csv")

    funnel = {
        "bbox_kota_bandung": {"lat_min": LAT_MIN, "lat_max": LAT_MAX, "lon_min": LON_MIN, "lon_max": LON_MAX},
        "depot": {"lat": DEPOT[0], "lon": DEPOT[1], "label": "Pusat Kota Bandung (Jl. Sumatra / Jl. Lembong)"},
        "n0_indonesia": n0,
        "n1_kota_bandung": n1,
        "n2_lte_telkomsel": n2,
        "n3_enodeb_unik": n3,
        "n4_range_le_1500": n4_range,
        "n4_coord_unik": n4_uniq,
        "n_removed_tol_layang": n_removed_tol,
        "n5_valid_nontoll": n5_valid,
        "total_used_2sets": 200,
        "coverage_pct": round(200 / n5_valid * 100.0, 2),
        "batches": batch_meta,
    }
    with open(DATA_DIR / "audit_kota_bandung.json", "w", encoding="utf-8") as f:
        json.dump(funnel, f, indent=2)

    print("\n=== AUDIT FINAL 100% KOTA BANDUNG (2 HIMPUNAN SALING LEPAS, 0 OVERLAP) ===")
    print(f"Funnel: {n0:,} -> {n1:,} (Kota Bandung) -> {n2:,} (LTE Tsel) -> {n3:,} (eNodeB) -> {n4_range:,} (<=1500m) -> {n4_uniq:,} (unik) -> {n5_valid:,} (non-tol, -{n_removed_tol})")
    print(f"Total terpakai: 200 / {n5_valid} menara ({200/n5_valid*100:.1f}% populasi Kota Bandung)")


if __name__ == "__main__":
    main()
