import json
import time
import urllib.request
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from optimizer_osrm import evaluate, run_bkm_stage1, run_simulated_annealing

ROOT = Path(__file__).resolve().parents[1]
CAL_DIR = ROOT / "data" / "kalibrasi_sintetis_10inst"
RES_DIR = ROOT / "results"
CAL_DIR.mkdir(parents=True, exist_ok=True)
RES_DIR.mkdir(parents=True, exist_ok=True)

DEPOT = (-6.9140, 107.6550)
OSRM_BASE = "https://router.project-osrm.org/table/v1/driving"
K = 5
N_INST = 10
N_POINTS = 100
CAL_SEEDS = [1, 2, 3]


def fetch_block(all_coords, src_idx, dst_idx):
    uniq = sorted(set(src_idx) | set(dst_idx))
    pos = {g: i for i, g in enumerate(uniq)}
    coord_str = ";".join(f"{all_coords[g][1]:.6f},{all_coords[g][0]:.6f}" for g in uniq)
    s_str = ";".join(str(pos[g]) for g in src_idx)
    d_str = ";".join(str(pos[g]) for g in dst_idx)
    url = f"{OSRM_BASE}/{coord_str}?sources={s_str}&destinations={d_str}&annotations=distance"
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "VRP-Research/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if data.get("code") == "Ok":
                return data
        except Exception:
            if attempt == 3:
                raise
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError("Gagal mengambil matriks OSRM.")


# Pembangkit titik perkotaan terklaster (80 inti kota, 14 transisi, 6 pinggiran)
def generate_clustered_urban_bandung(seed):
    rng = np.random.default_rng(seed)
    cos_lat = np.cos(np.radians(DEPOT[0]))
    pts = []

    def km_to_latlon(dx_km, dy_km):
        lat = DEPOT[0] + dy_km / 111.0
        lon = DEPOT[1] + dx_km / (111.0 * cos_lat)
        return round(float(lat), 4), round(float(lon), 4)

    n_sub = 7
    centers = []
    for _ in range(n_sub):
        r = rng.uniform(0.8, 4.8)
        ang = rng.uniform(0, 2 * np.pi)
        centers.append((r * np.cos(ang), r * np.sin(ang)))
    counts = np.random.default_rng(seed + 100).multinomial(80, [1.0 / n_sub] * n_sub)
    for (cx, cy), cnt in zip(centers, counts):
        for _ in range(int(cnt)):
            pts.append(km_to_latlon(cx + rng.normal(0.0, 0.55), cy + rng.normal(0.0, 0.55)))

    for _ in range(14):
        r = rng.uniform(4.8, 8.5)
        ang = rng.uniform(0, 2 * np.pi)
        pts.append(km_to_latlon(r * np.cos(ang), r * np.sin(ang)))

    pockets = [
        (rng.uniform(13.0, 16.2), rng.uniform(np.radians(175), np.radians(215))),
        (rng.uniform(12.5, 16.2), rng.uniform(np.radians(235), np.radians(275))),
    ]
    for (pr, pang), psz in zip(pockets, [4, 2]):
        pcx, pcy = pr * np.cos(pang), pr * np.sin(pang)
        for _ in range(psz):
            pts.append(km_to_latlon(pcx + rng.normal(0.0, 0.35), pcy + rng.normal(0.0, 0.35)))

    assert len(pts) == N_POINTS
    return np.array(pts, dtype=float)


# Instans kalibrasi memakai seed 7001-7010 (terpisah dari data nyata & instans uji)
def get_or_fetch_instance(inst_id):
    coord_file = CAL_DIR / f"cal10_inst_{inst_id:02d}_coords.csv"
    mat_file = CAL_DIR / f"cal10_inst_{inst_id:02d}_osrm_km.csv"
    if coord_file.exists() and mat_file.exists():
        coords = pd.read_csv(coord_file)[["lat", "lon"]].values.astype(float)
        dist = pd.read_csv(mat_file, index_col=0).values.astype(float)
        return coords, dist

    coords = generate_clustered_urban_bandung(seed=7000 + inst_id)
    all_coords = [DEPOT] + [(float(r[0]), float(r[1])) for r in coords]
    n_all = len(all_coords)
    dist_m = np.full((n_all, n_all), np.nan, dtype=float)
    blocks = [list(range(0, 34)), list(range(34, 68)), list(range(68, n_all))]

    for s_idx in blocks:
        for d_idx in blocks:
            data = fetch_block(all_coords, s_idx, d_idx)
            sub_d = np.array(data["distances"], dtype=float)
            for i_loc, i_glob in enumerate(s_idx):
                for j_loc, j_glob in enumerate(d_idx):
                    dist_m[i_glob, j_glob] = sub_d[i_loc, j_loc]
            time.sleep(0.22)

    assert int(np.isnan(dist_m).sum()) == 0
    dist_km = dist_m / 1000.0
    np.fill_diagonal(dist_km, 0.0)
    labels = ["DEPOT"] + [f"C{i:03d}" for i in range(1, N_POINTS + 1)]
    pd.DataFrame({"id": labels[1:], "lat": coords[:, 0], "lon": coords[:, 1]}).to_csv(coord_file, index=False)
    pd.DataFrame(dist_km, index=labels, columns=labels).to_csv(mat_file)
    return coords, dist_km


def _eval_config_worker(args):
    nn_k, t0_fac, t_end_fac, iters, inst_files, bkm_bases = args
    f_list, ratio_list, t_list = [], [], []
    hit_limit = 0
    for idx, (cfile, mfile) in enumerate(inst_files):
        coords = pd.read_csv(cfile)[["lat", "lon"]].values.astype(float)
        dist = pd.read_csv(mfile, index_col=0).values.astype(float)
        f_bkm = bkm_bases[idx]
        for s in CAL_SEEDS:
            res, _, dur = run_simulated_annealing(
                coords, dist, K, init="bkm", lam=1.0,
                iters=iters, t0_factor=t0_fac, t_end_factor=t_end_fac,
                nn_k=nn_k, seed=idx * 10 + s, time_limit=3.0,
            )
            m = evaluate(res)
            assert m["balanced"] and m["unique_100"]
            f_list.append(m["objective"])
            ratio_list.append(m["objective"] / f_bkm)
            t_list.append(dur)
            if dur >= 2.95:
                hit_limit += 1
    return {
        "nn_k": nn_k,
        "t0_factor": t0_fac,
        "t_end_factor": t_end_fac,
        "iters": iters,
        "n_runs": len(f_list),
        "f_mean": float(np.mean(f_list)),
        "f_sd": float(np.std(f_list, ddof=1)),
        "norm_f_mean": float(np.mean(ratio_list)),
        "norm_f_sd": float(np.std(ratio_list, ddof=1)),
        "improv_pct_mean": float((1.0 - np.mean(ratio_list)) * 100.0),
        "time_mean": float(np.mean(t_list)),
        "time_max": float(np.max(t_list)),
        "hit_limit": hit_limit,
    }


def main():
    inst_files, bkm_bases = [], []
    for inst_id in range(1, N_INST + 1):
        coords, dist = get_or_fetch_instance(inst_id)
        res_b, _, _ = run_bkm_stage1(coords, dist, K)
        bkm_bases.append(evaluate(res_b)["objective"])
        inst_files.append((
            str(CAL_DIR / f"cal10_inst_{inst_id:02d}_coords.csv"),
            str(CAL_DIR / f"cal10_inst_{inst_id:02d}_osrm_km.csv"),
        ))
    print(f"Baseline BKM (10 instans kalibrasi): F={np.mean(bkm_bases):.2f} +/- {np.std(bkm_bases, ddof=1):.2f} km")

    # Kalibrasi tahap 1: kNN dan rasio suhu awal T0/F0
    tasks1 = [
        (nn_k, t0_fac, 0.001, 80000, inst_files, bkm_bases)
        for nn_k in [6, 10, 15, 20, 30]
        for t0_fac in [0.002, 0.005, 0.01]
    ]
    with ProcessPoolExecutor(max_workers=4) as ex:
        stage1_rows = list(ex.map(_eval_config_worker, tasks1))
    best_s1 = min(stage1_rows, key=lambda r: (r["norm_f_mean"], r["norm_f_sd"]))
    print(f"Terbaik Tahap 1: kNN={best_s1['nn_k']}, T0/F0={best_s1['t0_factor']} (improv={best_s1['improv_pct_mean']:.2f}%)")

    # Kalibrasi tahap 2: jumlah iterasi dan rasio suhu akhir Tend/T0
    tasks2 = [
        (best_s1["nn_k"], best_s1["t0_factor"], t_end_fac, iters, inst_files, bkm_bases)
        for iters in [40000, 80000, 120000]
        for t_end_fac in [0.0005, 0.001, 0.005]
    ]
    with ProcessPoolExecutor(max_workers=4) as ex:
        stage2_rows = list(ex.map(_eval_config_worker, tasks2))
    best_s2 = min(stage2_rows, key=lambda r: (r["norm_f_mean"], r["norm_f_sd"]))
    print(
        f"Konfigurasi terkunci: kNN={best_s2['nn_k']}, T0/F0={best_s2['t0_factor']}, "
        f"Tend/T0={best_s2['t_end_factor']}, iters={best_s2['iters']} "
        f"(F={best_s2['f_mean']:.2f} km, improv={best_s2['improv_pct_mean']:.2f}%, t={best_s2['time_mean']:.2f}s)"
    )

    with open(RES_DIR / "osrm_kalibrasi_10inst.json", "w", encoding="utf-8") as f:
        json.dump({
            "n_instances": N_INST,
            "seeds_per_instance": CAL_SEEDS,
            "bkm_baselines": bkm_bases,
            "stage1": stage1_rows,
            "best_stage1": best_s1,
            "stage2": stage2_rows,
            "best_stage2": best_s2,
        }, f, indent=2)
    pd.DataFrame(stage1_rows).to_csv(RES_DIR / "osrm_kalibrasi_10inst_tahap1.csv", index=False)
    pd.DataFrame(stage2_rows).to_csv(RES_DIR / "osrm_kalibrasi_10inst_tahap2.csv", index=False)


if __name__ == "__main__":
    main()
