"""
Evaluasi akhir terkunci pada 100 menara data uji utama Kota Bandung (OSRM non-jalan tol):
  - Memakai parameter SA terkunci dari results/kalibrasi_bandung_b2.json.
  - K-Means standar vs Balanced K-Means (ketimpangan kuota)
  - Sweep + 2-Opt, BKM Tahap 1, Google OR-Tools (2,2 dtk & 3,0 dtk, 10 run)
  - BKM-SA 30 run acak (seed 100..3000) + run median objektif (seed 2700)
  - Ablasi inisialisasi 30 seed (seed 42..71): BKM+SA vs SA Acak
  - Uji statistik Mann-Whitney U & Wilcoxon
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu, wilcoxon
from sklearn.cluster import KMeans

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

DEPOT = (-6.9177, 107.6134)
K = 5


def eval_batch(stem: str, tag: str, locked_sa: dict, save_routes: bool = False):
    df = pd.read_csv(DATA_DIR / f"{stem}.csv")
    coords = df[["lat", "lon"]].values.astype(float)
    dist = pd.read_csv(DATA_DIR / f"{stem}_dist_osrm.csv", index_col=0).values.astype(float)
    dur = pd.read_csv(DATA_DIR / f"{stem}_dur_osrm.csv", index_col=0).values.astype(float)

    print(f"\n================ EVALUASI {tag.upper()} ({stem}) ================", flush=True)

    # K-Means standar vs BKM kuota
    km_std = KMeans(n_clusters=K, random_state=42, n_init=10).fit(coords)
    std_counts = sorted([int((km_std.labels_ == c).sum()) for c in range(K)], reverse=True)
    print(f"K-Means standar kuota: {std_counts} (min={min(std_counts)}, max={max(std_counts)}, rasio={max(std_counts)/min(std_counts):.2f}x)")

    res_sw, _, t_sw = run_sweep(coords, dist, K, DEPOT)
    m_sw = evaluate(res_sw, dur)
    res_bkm, _, t_bkm = run_bkm_stage1(coords, dist, K)
    m_bkm = evaluate(res_bkm, dur)
    print(f"Sweep + 2-Opt    : Dtot={m_sw['total_km']:.2f}, Dmax={m_sw['max_km']:.2f}, F={m_sw['objective']:.2f}, CV={m_sw['cv_km']:.4f}, Jain={m_sw['jain_km']:.4f}, t={t_sw:.3f}s")
    print(f"BKM Tahap 1      : Dtot={m_bkm['total_km']:.2f}, Dmax={m_bkm['max_km']:.2f}, F={m_bkm['objective']:.2f}, CV={m_bkm['cv_km']:.4f}, Jain={m_bkm['jain_km']:.4f}, t={t_bkm:.3f}s")

    # OR-Tools 3.0s & 1.5s (10 run)
    ort3_rows, ort15_rows = [], []
    res_ort3_ref = None
    for rid in range(1, 11):
        r3, _, t3 = run_ortools_bkm_warm(coords, dist, K, time_limit=3.0)
        m3 = evaluate(r3, dur)
        assert m3["balanced"] and m3["unique_100"]
        if rid == 1:
            res_ort3_ref = r3
        ort3_rows.append({"run": rid, **m3, "time_s": t3})

        r15, _, t15 = run_ortools_bkm_warm(coords, dist, K, time_limit=2.2)
        m15 = evaluate(r15, dur)
        assert m15["balanced"] and m15["unique_100"]
        ort15_rows.append({"run": rid, **m15, "time_s": t15})

    df_ort3 = pd.DataFrame(ort3_rows)
    df_ort15 = pd.DataFrame(ort15_rows)
    df_ort3.to_csv(RES_DIR / f"{tag}_ortools_3s_10run.csv", index=False)
    df_ort15.to_csv(RES_DIR / f"{tag}_ortools_22s_10run.csv", index=False)
    print(f"OR-Tools (2.2s)  : Dtot={df_ort15['total_km'].mean():.2f}+/-{df_ort15['total_km'].std(ddof=1):.2f}, Dmax={df_ort15['max_km'].mean():.2f}+/-{df_ort15['max_km'].std(ddof=1):.2f}, F={df_ort15['objective'].mean():.2f}+/-{df_ort15['objective'].std(ddof=1):.2f}, CV={df_ort15['cv_km'].mean():.4f}, Jain={df_ort15['jain_km'].mean():.4f}, t={df_ort15['time_s'].mean():.2f}s")
    print(f"OR-Tools (3.0s)  : Dtot={df_ort3['total_km'].mean():.2f}+/-{df_ort3['total_km'].std(ddof=1):.2f}, Dmax={df_ort3['max_km'].mean():.2f}+/-{df_ort3['max_km'].std(ddof=1):.2f}, F={df_ort3['objective'].mean():.2f}+/-{df_ort3['objective'].std(ddof=1):.2f}, CV={df_ort3['cv_km'].mean():.4f}, Jain={df_ort3['jain_km'].mean():.4f}, t={df_ort3['time_s'].mean():.2f}s")

    # BKM-SA 30 run (seed 100..3000)
    sa30_rows, sa30_sols = [], {}
    for s in range(100, 3100, 100):
        rs, _, ts = run_simulated_annealing(coords, dist, K, init="bkm", seed=s, **locked_sa)
        ms = evaluate(rs, dur)
        assert ms["balanced"] and ms["unique_100"]
        sa30_rows.append({**ms, "seed": s, "time_s": ts})
        sa30_sols[s] = rs
    df_sa30 = pd.DataFrame(sa30_rows)
    df_sa30.to_csv(RES_DIR / f"{tag}_bkmsa_30run.csv", index=False)

    # Pilih run median (paling mendekati median F dari 30 run -> objektif, bukan cherry-pick)
    med_f = float(df_sa30["objective"].median())
    med_idx = int((df_sa30["objective"] - med_f).abs().argsort().iloc[0])
    med_seed = int(df_sa30.iloc[med_idx]["seed"])
    res_sa_med = sa30_sols[med_seed]
    m_sa_med = evaluate(res_sa_med, dur)

    # Verifikasi reprodusibilitas eksak pada median seed
    res_chk, _, _ = run_simulated_annealing(coords, dist, K, init="bkm", seed=med_seed, **locked_sa)
    assert abs(m_sa_med["objective"] - evaluate(res_chk)["objective"]) < 1e-9

    bkm_map = {n: t for t, v in res_bkm.items() for n in v["route_indices"]}
    med_map = {n: t for t, v in res_sa_med.items() for n in v["route_indices"]}
    moved_nodes = sorted([n for n in bkm_map if bkm_map[n] != med_map[n]])

    u3, p3 = mannwhitneyu(df_sa30["objective"].values, df_ort3["objective"].values, alternative="two-sided")
    u15, p15 = mannwhitneyu(df_sa30["objective"].values, df_ort15["objective"].values, alternative="two-sided")
    wins_ort3 = int((df_sa30["objective"] < df_ort3["objective"].mean()).sum())
    wins_ort15 = int((df_sa30["objective"] < df_ort15["objective"].mean()).sum())

    print(f"BKM-SA (30 run)  : Dtot={df_sa30['total_km'].mean():.2f}+/-{df_sa30['total_km'].std(ddof=1):.2f}, Dmax={df_sa30['max_km'].mean():.2f}+/-{df_sa30['max_km'].std(ddof=1):.2f}, F={df_sa30['objective'].mean():.2f}+/-{df_sa30['objective'].std(ddof=1):.2f}, CV={df_sa30['cv_km'].mean():.4f}, Jain={df_sa30['jain_km'].mean():.4f}, t={df_sa30['time_s'].mean():.2f}s")
    print(f"  vs OR-Tools 3s : menang={wins_ort3}/30, MW U={u3:.2f}, p={p3:.4f}")
    print(f"  vs OR-Tools 2.2: menang={wins_ort15}/30, MW U={u15:.2f}, p={p15:.4f}")
    print(f"BKM-SA median(s={med_seed}): Dtot={m_sa_med['total_km']:.2f}, Dmax={m_sa_med['max_km']:.2f}, F={m_sa_med['objective']:.2f}, CV={m_sa_med['cv_km']:.4f}, Jain={m_sa_med['jain_km']:.4f}, pindah={len(moved_nodes)}")

    # Ablasi 30 seed (42..71)
    abl_rows = []
    for s in range(42, 72):
        for varian, mode in [("bkm_sa", "bkm"), ("sa_acak", "random")]:
            ra, _, ta = run_simulated_annealing(coords, dist, K, init=mode, seed=s, **locked_sa)
            ma = evaluate(ra, dur)
            abl_rows.append({
                "varian": varian, "seed": s,
                "total_km": ma["total_km"], "max_km": ma["max_km"],
                "objective": ma["objective"], "cv_km": ma["cv_km"],
                "jain_km": ma["jain_km"], "time_s": ta,
            })
    df_abl = pd.DataFrame(abl_rows)
    df_abl.to_csv(RES_DIR / f"{tag}_ablasi_30seed.csv", index=False)
    gb = df_abl[df_abl["varian"] == "bkm_sa"].sort_values("seed")
    gr = df_abl[df_abl["varian"] == "sa_acak"].sort_values("seed")
    u_abl, p_abl = mannwhitneyu(gb["objective"].values, gr["objective"].values, alternative="two-sided")
    w_abl, pw_abl = wilcoxon(gb["objective"].values, gr["objective"].values)
    # Koreksi multiple testing Holm-Bonferroni atas 4 uji (m = 4)
    raw_p = [float(p3), float(p15), float(p_abl), float(pw_abl)]
    order = sorted(range(len(raw_p)), key=lambda i: raw_p[i])
    holm_p = [0.0] * len(raw_p)
    prev_p = 0.0
    for rank, idx in enumerate(order):
        adj = min(1.0, max(prev_p, raw_p[idx] * (len(raw_p) - rank)))
        holm_p[idx] = adj
        prev_p = adj
    p3_holm, p15_holm, p_abl_holm, pw_abl_holm = holm_p
    print(f"Ablasi (30 seed) : BKM+SA F={gb['objective'].mean():.2f}+/-{gb['objective'].std(ddof=1):.2f} (Dtot={gb['total_km'].mean():.2f}, Dmax={gb['max_km'].mean():.2f}, Jain={gb['jain_km'].mean():.4f}, t={gb['time_s'].mean():.2f}s) vs SA Acak F={gr['objective'].mean():.2f}+/-{gr['objective'].std(ddof=1):.2f} (Dtot={gr['total_km'].mean():.2f}, Dmax={gr['max_km'].mean():.2f}, Jain={gr['jain_km'].mean():.4f}, t={gr['time_s'].mean():.2f}s) | MW U={u_abl:.2f} p={p_abl:.4f}, Wilc p={pw_abl:.4f}")
    print(f"Koreksi Holm (m=4): ORT3.0 p_Holm={p3_holm:.6g}, ORT2.2 p_Holm={p15_holm:.6g}, Ablasi MW p_Holm={p_abl_holm:.4f}, Ablasi Wilc p_Holm={pw_abl_holm:.4f}")

    # Rincian per teknisi
    m_ort3_ref = evaluate(res_ort3_ref, dur)
    print("Rincian km/teknisi:")
    print("  Sweep        :", [round(x, 2) for x in m_sw["km_per_tech"]], "| min:", [round(x, 1) for x in m_sw["min_per_tech"]])
    print("  BKM Tahap 1  :", [round(x, 2) for x in m_bkm["km_per_tech"]], "| min:", [round(x, 1) for x in m_bkm["min_per_tech"]])
    print("  OR-Tools 3s  :", [round(x, 2) for x in m_ort3_ref["km_per_tech"]], "| min:", [round(x, 1) for x in m_ort3_ref["min_per_tech"]])
    print(f"  BKM-SA s{med_seed} :", [round(x, 2) for x in m_sa_med["km_per_tech"]], "| min:", [round(x, 1) for x in m_sa_med["min_per_tech"]])

    if save_routes:
        routes = {
            "depot": list(DEPOT),
            "median_seed": med_seed,
            "moved_nodes": moved_nodes,
            "sweep": {str(t): v["route_indices"] for t, v in res_sw.items()},
            "bkm_stage1": {str(t): v["route_indices"] for t, v in res_bkm.items()},
            "ortools_ref": {str(t): v["route_indices"] for t, v in res_ort3_ref.items()},
            "bkm_sa_median": {str(t): v["route_indices"] for t, v in res_sa_med.items()},
        }
        with open(RES_DIR / f"{tag}_routes.json", "w", encoding="utf-8") as f:
            json.dump(routes, f, indent=2)

    return {
        "kmeans_std_counts": std_counts,
        "sweep": {**m_sw, "time_s": t_sw},
        "bkm_stage1": {**m_bkm, "time_s": t_bkm},
        "ortools_3s_ref": m_ort3_ref,
        "ortools_3s_10run": {
            "dtot_mean": float(df_ort3["total_km"].mean()), "dtot_sd": float(df_ort3["total_km"].std(ddof=1)),
            "dmax_mean": float(df_ort3["max_km"].mean()), "dmax_sd": float(df_ort3["max_km"].std(ddof=1)),
            "f_mean": float(df_ort3["objective"].mean()), "f_sd": float(df_ort3["objective"].std(ddof=1)),
            "cv_mean": float(df_ort3["cv_km"].mean()), "jain_mean": float(df_ort3["jain_km"].mean()),
            "time_mean": float(df_ort3["time_s"].mean()),
        },
        "ortools_15s_10run": {
            "dtot_mean": float(df_ort15["total_km"].mean()), "dtot_sd": float(df_ort15["total_km"].std(ddof=1)),
            "dmax_mean": float(df_ort15["max_km"].mean()), "dmax_sd": float(df_ort15["max_km"].std(ddof=1)),
            "f_mean": float(df_ort15["objective"].mean()), "f_sd": float(df_ort15["objective"].std(ddof=1)),
            "cv_mean": float(df_ort15["cv_km"].mean()), "jain_mean": float(df_ort15["jain_km"].mean()),
            "time_mean": float(df_ort15["time_s"].mean()),
        },
        "bkmsa_median_seed": med_seed,
        "bkmsa_median": {**m_sa_med, "moved_count": len(moved_nodes), "moved_nodes": moved_nodes},
        "bkmsa_30run": {
            "dtot_mean": float(df_sa30["total_km"].mean()), "dtot_sd": float(df_sa30["total_km"].std(ddof=1)),
            "dmax_mean": float(df_sa30["max_km"].mean()), "dmax_sd": float(df_sa30["max_km"].std(ddof=1)),
            "f_mean": float(df_sa30["objective"].mean()), "f_sd": float(df_sa30["objective"].std(ddof=1)),
            "f_min": float(df_sa30["objective"].min()), "f_max": float(df_sa30["objective"].max()),
            "cv_mean": float(df_sa30["cv_km"].mean()), "cv_sd": float(df_sa30["cv_km"].std(ddof=1)),
            "jain_mean": float(df_sa30["jain_km"].mean()), "jain_sd": float(df_sa30["jain_km"].std(ddof=1)),
            "time_mean": float(df_sa30["time_s"].mean()), "time_sd": float(df_sa30["time_s"].std(ddof=1)),
            "wins_vs_ort3": wins_ort3, "wins_vs_ort15": wins_ort15,
            "mw_vs_ort3_u": float(u3), "mw_vs_ort3_p": float(p3),
            "mw_vs_ort15_u": float(u15), "mw_vs_ort15_p": float(p15),
        },
        "ablasi_30seed": {
            "bkm_sa_dtot_mean": float(gb["total_km"].mean()), "bkm_sa_dtot_sd": float(gb["total_km"].std(ddof=1)),
            "bkm_sa_dmax_mean": float(gb["max_km"].mean()), "bkm_sa_dmax_sd": float(gb["max_km"].std(ddof=1)),
            "bkm_sa_f_mean": float(gb["objective"].mean()), "bkm_sa_f_sd": float(gb["objective"].std(ddof=1)),
            "bkm_sa_jain_mean": float(gb["jain_km"].mean()), "bkm_sa_time_mean": float(gb["time_s"].mean()),
            "sa_acak_dtot_mean": float(gr["total_km"].mean()), "sa_acak_dtot_sd": float(gr["total_km"].std(ddof=1)),
            "sa_acak_dmax_mean": float(gr["max_km"].mean()), "sa_acak_dmax_sd": float(gr["max_km"].std(ddof=1)),
            "sa_acak_f_mean": float(gr["objective"].mean()), "sa_acak_f_sd": float(gr["objective"].std(ddof=1)),
            "sa_acak_jain_mean": float(gr["jain_km"].mean()), "sa_acak_time_mean": float(gr["time_s"].mean()),
            "mw_u": float(u_abl), "mw_p": float(p_abl),
            "wilcoxon_w": float(w_abl), "wilcoxon_p": float(pw_abl),
        },
        "holm_m4": {
            "mw_vs_ort3_p_holm": float(p3_holm),
            "mw_vs_ort22_p_holm": float(p15_holm),
            "ablasi_mw_p_holm": float(p_abl_holm),
            "ablasi_wilcoxon_p_holm": float(pw_abl_holm),
        },
    }


def main():
    cal_path = RES_DIR / "kalibrasi_bandung_b2.json"
    assert cal_path.exists(), "Jalankan run_kalibrasi_bandung.py terlebih dahulu!"
    with open(cal_path, "r", encoding="utf-8") as f:
        cal = json.load(f)
    best = cal["best_stage2"]

    locked_sa = dict(
        lam=1.0,
        iters=int(best["iters"]),
        t0_factor=float(best["t0_factor"]),
        t_end_factor=float(best["t_end_factor"]),
        nn_k=int(best["nn_k"]),
        time_limit=3.0,
    )
    print("=== PARAMETER SA TERKUNCI DARI KALIBRASI BATCH 2 KOTA BANDUNG ===")
    print(locked_sa, flush=True)

    res_utama = eval_batch("bandung_utama_100", "utama", locked_sa, save_routes=True)

    master = {
        "locked_sa": locked_sa,
        "kalibrasi_b2": cal["best_stage2"],
        "kalibrasi_b2_bkm_f": cal["bkm_baseline"]["objective"],
        "utama_b1": res_utama,
    }
    with open(RES_DIR / "master_kota_bandung.json", "w", encoding="utf-8") as f:
        json.dump(master, f, indent=2)
    print("\nSAVED results/master_kota_bandung.json & results/utama_routes.json!", flush=True)


if __name__ == "__main__":
    main()
