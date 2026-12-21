import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu

from optimizer_osrm import (
    evaluate,
    run_bkm_stage1,
    run_ortools_bkm_warm,
    run_simulated_annealing,
    run_sweep,
)

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RES_DIR = ROOT / "results"
RES_DIR.mkdir(parents=True, exist_ok=True)

DEPOT = (-6.9140, 107.6550)
K = 5

# Parameter terkunci dari kalibrasi 10 instans sintetis
LOCKED_SA = dict(
    lam=1.0,
    iters=80000,
    t0_factor=0.005,
    t_end_factor=0.0005,
    nn_k=30,
    time_limit=3.0,
)


def main():
    df = pd.read_csv(DATA_DIR / "dataset_anonim_100.csv")
    coords = df[["lat", "lon"]].values.astype(float)
    dist = pd.read_csv(DATA_DIR / "matriks_jarak_osrm_101x101.csv", index_col=0).values.astype(float)
    dur = pd.read_csv(DATA_DIR / "matriks_durasi_osrm_101x101.csv", index_col=0).values.astype(float)

    # 1. Metode dasar: Sweep + 2-Opt dan Balanced K-Means Tahap 1
    res_sw, _, t_sw = run_sweep(coords, dist, K, DEPOT)
    m_sw = evaluate(res_sw, dur)
    res_bkm, _, t_bkm = run_bkm_stage1(coords, dist, K)
    m_bkm = evaluate(res_bkm, dur)
    print(f"Sweep + 2-Opt : Dtot={m_sw['total_km']:.2f}, Dmax={m_sw['max_km']:.2f}, F={m_sw['objective']:.2f}, Jain={m_sw['jain_km']:.4f}, t={t_sw:.3f}s")
    print(f"BKM Tahap 1   : Dtot={m_bkm['total_km']:.2f}, Dmax={m_bkm['max_km']:.2f}, F={m_bkm['objective']:.2f}, Jain={m_bkm['jain_km']:.4f}, t={t_bkm:.3f}s")

    # 2. Pembanding Google OR-Tools (10 pengulangan, batas waktu 3,0 detik)
    ort_rows = []
    res_ort_ref = None
    for run_id in range(1, 11):
        r_ort, _, t_ort = run_ortools_bkm_warm(coords, dist, K, time_limit=3.0)
        m_ort = evaluate(r_ort, dur)
        assert m_ort["balanced"] and m_ort["unique_100"]
        if run_id == 1:
            res_ort_ref = r_ort
        ort_rows.append({"run": run_id, **m_ort, "time_s": t_ort})
    ort_df = pd.DataFrame(ort_rows)
    ort_df.to_csv(RES_DIR / "osrm_final_ortools_10run.csv", index=False)
    print(
        f"OR-Tools (10) : Dtot={ort_df['total_km'].mean():.2f}+/-{ort_df['total_km'].std(ddof=1):.2f}, "
        f"Dmax={ort_df['max_km'].mean():.2f}+/-{ort_df['max_km'].std(ddof=1):.2f}, "
        f"F={ort_df['objective'].mean():.2f}+/-{ort_df['objective'].std(ddof=1):.2f}, "
        f"Jain={ort_df['jain_km'].mean():.4f}, t={ort_df['time_s'].mean():.2f}s"
    )

    # 3. Konfigurasi acuan BKM-SA (seed 42) + verifikasi keterulangan
    res_sa42, _, t_sa42 = run_simulated_annealing(coords, dist, K, init="bkm", seed=42, **LOCKED_SA)
    m_sa42 = evaluate(res_sa42, dur)
    res_sa42_chk, _, _ = run_simulated_annealing(coords, dist, K, init="bkm", seed=42, **LOCKED_SA)
    assert abs(m_sa42["objective"] - evaluate(res_sa42_chk)["objective"]) < 1e-9

    bkm_map = {n: t for t, v in res_bkm.items() for n in v["route_indices"]}
    sa42_map = {n: t for t, v in res_sa42.items() for n in v["route_indices"]}
    moved_nodes = sorted([n for n in bkm_map if bkm_map[n] != sa42_map[n]])
    print(f"BKM-SA (s42)  : Dtot={m_sa42['total_km']:.2f}, Dmax={m_sa42['max_km']:.2f}, F={m_sa42['objective']:.2f}, Jain={m_sa42['jain_km']:.4f}, pindah={len(moved_nodes)}, t={t_sa42:.2f}s")

    # 4. Pengujian stabilitas 30 run acak (seed 100-3000) & uji Mann-Whitney U
    sa30 = []
    for s in range(100, 3100, 100):
        rs, _, ts = run_simulated_annealing(coords, dist, K, init="bkm", seed=s, **LOCKED_SA)
        ms = evaluate(rs, dur)
        assert ms["balanced"] and ms["unique_100"]
        sa30.append({**ms, "seed": s, "time_s": ts})
    sa30_df = pd.DataFrame(sa30)
    sa30_df.to_csv(RES_DIR / "osrm_10inst_locked_30run.csv", index=False)
    u_ort, p_ort = mannwhitneyu(sa30_df["objective"].values, ort_df["objective"].values, alternative="two-sided")
    print(
        f"BKM-SA (30)   : Dtot={sa30_df['total_km'].mean():.2f}+/-{sa30_df['total_km'].std(ddof=1):.2f}, "
        f"Dmax={sa30_df['max_km'].mean():.2f}+/-{sa30_df['max_km'].std(ddof=1):.2f}, "
        f"F={sa30_df['objective'].mean():.2f}+/-{sa30_df['objective'].std(ddof=1):.2f}, "
        f"Jain={sa30_df['jain_km'].mean():.4f}, t={sa30_df['time_s'].mean():.2f}s | MW U={u_ort:.2f}, p={p_ort:.4f}"
    )

    # 5. Eksperimen ablasi inisialisasi 30 seed (seed 42-71): BKM+SA vs SA acak
    abl = []
    for s in range(42, 72):
        for varian, mode in [("bkm_sa", "bkm"), ("sa_acak", "random")]:
            ra, _, ta = run_simulated_annealing(coords, dist, K, init=mode, seed=s, **LOCKED_SA)
            ma = evaluate(ra, dur)
            abl.append({"varian": varian, "seed": s, "total_km": ma["total_km"], "max_km": ma["max_km"], "objective": ma["objective"], "jain_km": ma["jain_km"], "time_s": ta})
    abl_df = pd.DataFrame(abl)
    abl_df.to_csv(RES_DIR / "osrm_10inst_locked_ablasi.csv", index=False)
    gb = abl_df[abl_df["varian"] == "bkm_sa"].sort_values("seed")
    gr = abl_df[abl_df["varian"] == "sa_acak"].sort_values("seed")
    u_abl, p_abl = mannwhitneyu(gb["objective"].values, gr["objective"].values, alternative="two-sided")
    print(f"Ablasi (30)   : BKM+SA F={gb['objective'].mean():.2f}+/-{gb['objective'].std(ddof=1):.2f} vs SA acak F={gr['objective'].mean():.2f}+/-{gr['objective'].std(ddof=1):.2f} | MW U={u_abl:.2f}, p={p_abl:.4f}")

    # Simpan rincian urutan kunjungan tiap teknisi
    routes_out = {
        "sweep": {str(t): v["route_indices"] for t, v in res_sw.items()},
        "bkm_stage1": {str(t): v["route_indices"] for t, v in res_bkm.items()},
        "ortools_ref": {str(t): v["route_indices"] for t, v in res_ort_ref.items()},
        "bkm_sa_seed42": {str(t): v["route_indices"] for t, v in res_sa42.items()},
        "moved_nodes_seed42": moved_nodes,
    }
    with open(RES_DIR / "osrm_final_10inst_routes.json", "w", encoding="utf-8") as f:
        json.dump(routes_out, f, indent=2)


if __name__ == "__main__":
    main()
