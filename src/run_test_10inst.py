import json
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu, wilcoxon

from optimizer_osrm import (
    evaluate,
    run_bkm_stage1,
    run_ortools_bkm_warm,
    run_simulated_annealing,
    run_sweep,
)
from run_calibration_10inst import fetch_block, generate_clustered_urban_bandung

ROOT = Path(__file__).resolve().parents[1]
TEST_DIR = ROOT / "data" / "uji_sintetis_10inst"
RES_DIR = ROOT / "results"
TEST_DIR.mkdir(parents=True, exist_ok=True)
RES_DIR.mkdir(parents=True, exist_ok=True)

DEPOT = (-6.9140, 107.6550)
K = 5
N_INST = 10
N_POINTS = 100
TEST_SEEDS = [101, 102, 103, 104, 105]

LOCKED_SA = dict(
    lam=1.0,
    iters=80000,
    t0_factor=0.005,
    t_end_factor=0.0005,
    nn_k=30,
    time_limit=3.0,
)


# 10 instans uji baru memakai seed 8001-8010 (terpisah penuh dari kalibrasi 7001-7010)
def get_or_fetch_test_instance(inst_id):
    coord_file = TEST_DIR / f"test10_inst_{inst_id:02d}_coords.csv"
    mat_file = TEST_DIR / f"test10_inst_{inst_id:02d}_osrm_km.csv"
    if coord_file.exists() and mat_file.exists():
        coords = pd.read_csv(coord_file)[["lat", "lon"]].values.astype(float)
        dist = pd.read_csv(mat_file, index_col=0).values.astype(float)
        return coords, dist

    coords = generate_clustered_urban_bandung(seed=8000 + inst_id)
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
    labels = ["DEPOT"] + [f"U{i:03d}" for i in range(1, N_POINTS + 1)]
    pd.DataFrame({"id": labels[1:], "lat": coords[:, 0], "lon": coords[:, 1]}).to_csv(coord_file, index=False)
    pd.DataFrame(dist_km, index=labels, columns=labels).to_csv(mat_file)
    return coords, dist_km


def _run_one_instance(args):
    inst_id, cfile, mfile = args
    coords = pd.read_csv(cfile)[["lat", "lon"]].values.astype(float)
    dist = pd.read_csv(mfile, index_col=0).values.astype(float)

    res_sw, _, t_sw = run_sweep(coords, dist, K, DEPOT)
    m_sw = evaluate(res_sw)
    res_bkm, _, t_bkm = run_bkm_stage1(coords, dist, K)
    m_bkm = evaluate(res_bkm)
    res_ort, _, t_ort = run_ortools_bkm_warm(coords, dist, K, time_limit=3.0)
    m_ort = evaluate(res_ort)

    sa_bkm_runs, sa_rnd_runs = [], []
    for s in TEST_SEEDS:
        r1, _, t1 = run_simulated_annealing(coords, dist, K, init="bkm", seed=inst_id * 100 + s, **LOCKED_SA)
        sa_bkm_runs.append(evaluate(r1) | {"time_s": t1})
        r2, _, t2 = run_simulated_annealing(coords, dist, K, init="random", seed=inst_id * 100 + s, **LOCKED_SA)
        sa_rnd_runs.append(evaluate(r2) | {"time_s": t2})

    def avg_dict(lst):
        return {k: float(np.mean([x[k] for x in lst])) for k in ("total_km", "max_km", "objective", "jain_km", "cv_km", "range_km", "time_s")}

    m_sa = avg_dict(sa_bkm_runs)
    m_rnd = avg_dict(sa_rnd_runs)
    return {
        "inst_id": inst_id,
        "sweep_dtot": m_sw["total_km"], "sweep_dmax": m_sw["max_km"], "sweep_f": m_sw["objective"], "sweep_jain": m_sw["jain_km"], "sweep_t": t_sw,
        "bkm_dtot": m_bkm["total_km"], "bkm_dmax": m_bkm["max_km"], "bkm_f": m_bkm["objective"], "bkm_jain": m_bkm["jain_km"], "bkm_t": t_bkm,
        "ort_dtot": m_ort["total_km"], "ort_dmax": m_ort["max_km"], "ort_f": m_ort["objective"], "ort_jain": m_ort["jain_km"], "ort_t": t_ort,
        "sa_dtot": m_sa["total_km"], "sa_dmax": m_sa["max_km"], "sa_f": m_sa["objective"], "sa_jain": m_sa["jain_km"], "sa_t": m_sa["time_s"],
        "rnd_dtot": m_rnd["total_km"], "rnd_dmax": m_rnd["max_km"], "rnd_f": m_rnd["objective"], "rnd_jain": m_rnd["jain_km"], "rnd_t": m_rnd["time_s"],
    }


def main():
    tasks = []
    for inst_id in range(1, N_INST + 1):
        get_or_fetch_test_instance(inst_id)
        tasks.append((
            inst_id,
            str(TEST_DIR / f"test10_inst_{inst_id:02d}_coords.csv"),
            str(TEST_DIR / f"test10_inst_{inst_id:02d}_osrm_km.csv"),
        ))

    with ProcessPoolExecutor(max_workers=4) as ex:
        rows = list(ex.map(_run_one_instance, tasks))

    df = pd.DataFrame(rows).sort_values("inst_id").reset_index(drop=True)
    df.to_csv(RES_DIR / "osrm_10test_detail.csv", index=False)

    methods = [
        ("Sweep + 2-Opt", "sweep"),
        ("Balanced K-Means (Tahap 1)", "bkm"),
        ("Google OR-Tools (warm BKM)", "ort"),
        ("Usulan: BKM-SA (5 seed/inst)", "sa"),
        ("Ablasi: SA Acak (5 seed/inst)", "rnd"),
    ]
    summary_rows = []
    for label, pfx in methods:
        srow = {
            "method": label,
            "dtot_mean": float(df[f"{pfx}_dtot"].mean()), "dtot_sd": float(df[f"{pfx}_dtot"].std(ddof=1)),
            "dmax_mean": float(df[f"{pfx}_dmax"].mean()), "dmax_sd": float(df[f"{pfx}_dmax"].std(ddof=1)),
            "f_mean": float(df[f"{pfx}_f"].mean()), "f_sd": float(df[f"{pfx}_f"].std(ddof=1)),
            "jain_mean": float(df[f"{pfx}_jain"].mean()), "jain_sd": float(df[f"{pfx}_jain"].std(ddof=1)),
            "time_mean": float(df[f"{pfx}_t"].mean()), "time_sd": float(df[f"{pfx}_t"].std(ddof=1)),
        }
        summary_rows.append(srow)
        print(f"{label:30s}: F={srow['f_mean']:6.2f}+/-{srow['f_sd']:5.2f} | Jain={srow['jain_mean']:.4f} | t={srow['time_mean']:.2f}s")

    # Uji berpasangan Wilcoxon dan Mann-Whitney U lintas 10 instans uji
    w_bkm_p = float(wilcoxon(df["bkm_f"], df["sa_f"]).pvalue)
    w_ort_p = float(wilcoxon(df["ort_f"], df["sa_f"]).pvalue)
    w_rnd_p = float(wilcoxon(df["rnd_f"], df["sa_f"]).pvalue)
    mw_bkm_u, mw_bkm_p = mannwhitneyu(df["sa_f"], df["bkm_f"], alternative="two-sided")
    mw_ort_u, mw_ort_p = mannwhitneyu(df["sa_f"], df["ort_f"], alternative="two-sided")
    mw_rnd_u, mw_rnd_p = mannwhitneyu(df["sa_f"], df["rnd_f"], alternative="two-sided")

    out = {
        "locked_sa": LOCKED_SA,
        "n_test_instances": N_INST,
        "seeds_per_instance": TEST_SEEDS,
        "summary_methods": summary_rows,
        "comparisons": {
            "vs_bkm": {"wins": int((df["sa_f"] < df["bkm_f"]).sum()), "wilcoxon_p": w_bkm_p, "mw_u": float(mw_bkm_u), "mw_p": float(mw_bkm_p)},
            "vs_sweep": {"wins": int((df["sa_f"] < df["sweep_f"]).sum())},
            "vs_ortools": {"wins": int((df["sa_f"] < df["ort_f"]).sum()), "wilcoxon_p": w_ort_p, "mw_u": float(mw_ort_u), "mw_p": float(mw_ort_p)},
            "vs_sa_acak": {"wins": int((df["sa_f"] < df["rnd_f"]).sum()), "wilcoxon_p": w_rnd_p, "mw_u": float(mw_rnd_u), "mw_p": float(mw_rnd_p)},
        },
    }
    with open(RES_DIR / "osrm_10test_summary.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2)


if __name__ == "__main__":
    main()
