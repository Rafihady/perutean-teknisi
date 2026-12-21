import json
import time
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
DEPOT = (-6.9140, 107.6550)
OSRM_BASE = "https://router.project-osrm.org/table/v1/driving"


# Kueri per blok agar jumlah koordinat di bawah batas 100 titik server publik OSRM
def fetch_block(all_coords, src_idx, dst_idx):
    uniq = sorted(set(src_idx) | set(dst_idx))
    pos = {g: i for i, g in enumerate(uniq)}
    coord_str = ";".join(f"{all_coords[g][1]:.6f},{all_coords[g][0]:.6f}" for g in uniq)
    s_str = ";".join(str(pos[g]) for g in src_idx)
    d_str = ";".join(str(pos[g]) for g in dst_idx)
    url = f"{OSRM_BASE}/{coord_str}?sources={s_str}&destinations={d_str}&annotations=distance,duration"
    req = urllib.request.Request(url, headers={"User-Agent": "VRP-Research/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if data.get("code") != "Ok":
        raise RuntimeError(f"OSRM error: {data}")
    return data


def main():
    df = pd.read_csv(DATA_DIR / "dataset_anonim_100.csv")
    assert len(df) == 100

    coords = [DEPOT] + list(zip(df["lat"].astype(float), df["lon"].astype(float)))
    labels = ["DEPOT"] + df["id"].tolist()
    n_all = len(coords)

    dist_m = np.full((n_all, n_all), np.nan, dtype=float)
    dur_s = np.full((n_all, n_all), np.nan, dtype=float)
    snap_dist = {}

    blocks = [list(range(0, 34)), list(range(34, 68)), list(range(68, n_all))]
    req_count = 0
    for s_idx in blocks:
        for d_idx in blocks:
            req_count += 1
            print(f"[{req_count}/9] Mengambil blok ({len(s_idx)} x {len(d_idx)})...", flush=True)
            data = fetch_block(coords, s_idx, d_idx)
            sub_d = np.array(data["distances"], dtype=float)
            sub_t = np.array(data["durations"], dtype=float)
            for i_loc, i_glob in enumerate(s_idx):
                for j_loc, j_glob in enumerate(d_idx):
                    dist_m[i_glob, j_glob] = sub_d[i_loc, j_loc]
                    dur_s[i_glob, j_glob] = sub_t[i_loc, j_loc]
            for i_loc, i_glob in enumerate(s_idx):
                if i_glob not in snap_dist:
                    wp = data["sources"][i_loc]
                    snap_dist[i_glob] = {
                        "id": labels[i_glob],
                        "orig_lat": coords[i_glob][0],
                        "orig_lon": coords[i_glob][1],
                        "snap_lon": wp["location"][0],
                        "snap_lat": wp["location"][1],
                        "snap_distance_m": wp.get("distance", np.nan),
                        "road_name": wp.get("name", ""),
                    }
            time.sleep(0.5)

    assert int(np.isnan(dist_m).sum()) == 0
    assert int(np.isnan(dur_s).sum()) == 0

    dist_km = dist_m / 1000.0
    dur_min = dur_s / 60.0
    np.fill_diagonal(dist_km, 0.0)
    np.fill_diagonal(dur_min, 0.0)

    pd.DataFrame(dist_km, index=labels, columns=labels).to_csv(DATA_DIR / "matriks_jarak_osrm_101x101.csv")
    pd.DataFrame(dur_min, index=labels, columns=labels).to_csv(DATA_DIR / "matriks_durasi_osrm_101x101.csv")
    snap_df = pd.DataFrame([snap_dist[i] for i in range(n_all)])
    snap_df.to_csv(DATA_DIR / "osrm_snap_audit.csv", index=False)

    asym = np.abs(dist_km - dist_km.T)
    print(f"Snap median={snap_df['snap_distance_m'].median():.1f} m, max={snap_df['snap_distance_m'].max():.1f} m")
    print(f"Asimetri rata-rata={asym.mean():.3f} km, max={asym.max():.3f} km")


if __name__ == "__main__":
    main()
