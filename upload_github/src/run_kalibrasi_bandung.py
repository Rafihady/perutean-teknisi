"""
Kalibrasi dua tahap parameter Simulated Annealing khusus pada 100 menara kalibrasi
(bandung_kalibrasi_100.csv, Peringkat 101-200 Kota Bandung non-jalan tol).
Sepenuhnya terpisah dari 100 menara data uji utama (0% kebocoran data uji).

Setiap kandidat konfigurasi diuji pada 10 seed acak (seed 1..10) agar
perkiraan kinerja kalibrasi stabil terhadap sifat stokastik SA.
"""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from optimizer_osrm import evaluate, run_bkm_stage1, run_simulated_annealing

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RES_DIR = ROOT / "results"
RES_DIR.mkdir(parents=True, exist_ok=True)

K = 5
CAL_SEEDS = list(range(1, 11))  # 10 seed independen per konfigurasi


def _eval_worker(args):
    nn_k, t0_fac, t_end_fac, iters, cfile, mfile, f_bkm = args
    coords = pd.read_csv(cfile)[["lat", "lon"]].values.astype(float)
    dist = pd.read_csv(mfile, index_col=0).values.astype(float)
    f_list, t_list = [], []
    hit_limit = 0
    for s in CAL_SEEDS:
        res, _, dur = run_simulated_annealing(
            coords, dist, K, init="bkm", lam=1.0,
            iters=iters, t0_factor=t0_fac, t_end_factor=t_end_fac,
            nn_k=nn_k, seed=s, time_limit=3.0,
        )
        m = evaluate(res)
        assert m["balanced"] and m["unique_100"]
        f_list.append(m["objective"])
        t_list.append(dur)
        if dur >= 2.95:
            hit_limit += 1
    f_mean = float(np.mean(f_list))
    f_sd = float(np.std(f_list, ddof=1))
    return {
        "nn_k": nn_k,
        "t0_factor": t0_fac,
        "t_end_factor": t_end_fac,
        "iters": iters,
        "n_runs": len(f_list),
        "f_mean": f_mean,
        "f_sd": f_sd,
        "improv_pct": float((f_bkm - f_mean) / f_bkm * 100.0),
        "time_mean": float(np.mean(t_list)),
        "time_max": float(np.max(t_list)),
        "hit_limit": hit_limit,
    }


def main():
    cfile = str(DATA_DIR / "bandung_kalibrasi_100.csv")
    mfile = str(DATA_DIR / "bandung_kalibrasi_100_dist_osrm.csv")
    coords = pd.read_csv(cfile)[["lat", "lon"]].values.astype(float)
    dist = pd.read_csv(mfile, index_col=0).values.astype(float)

    res_bkm, _, _ = run_bkm_stage1(coords, dist, K)
    m_bkm = evaluate(res_bkm)
    f_bkm = m_bkm["objective"]
    print(
        f"Baseline BKM Tahap 1 (Batch Kalibrasi Kota Bandung): "
        f"Dtot={m_bkm['total_km']:.2f}, Dmax={m_bkm['max_km']:.2f}, F={f_bkm:.2f} km, Jain={m_bkm['jain_km']:.4f}",
        flush=True,
    )

    # Tahap 1: k_NN x T0/F0 (15 kandidat x 10 seed = 150 run)
    print("\n=== TAHAP 1 KALIBRASI (BATCH 2 KOTA BANDUNG, 10 SEED/KANDIDAT): k_NN x T0/F0 ===", flush=True)
    tasks1 = [
        (nn_k, t0_fac, 0.001, 80000, cfile, mfile, f_bkm)
        for nn_k in [6, 10, 15, 20, 30]
        for t0_fac in [0.002, 0.005, 0.01]
    ]
    with ProcessPoolExecutor(max_workers=4) as ex:
        s1_rows = list(ex.map(_eval_worker, tasks1))

    for r in s1_rows:
        print(
            f"  kNN={r['nn_k']:2d}, T0/F0={r['t0_factor']:.3f} -> F={r['f_mean']:.2f}+/-{r['f_sd']:.2f} km "
            f"(turun {r['improv_pct']:.2f}%), t={r['time_mean']:.2f}s (hit3s={r['hit_limit']})",
            flush=True,
        )

    best_s1 = min(s1_rows, key=lambda r: (r["f_mean"], r["f_sd"]))
    print(
        f"\n>> TERBAIK TAHAP 1: kNN={best_s1['nn_k']}, T0/F0={best_s1['t0_factor']} "
        f"(F={best_s1['f_mean']:.2f} km, turun {best_s1['improv_pct']:.2f}%)",
        flush=True,
    )

    # Tahap 2: iters x Tend/T0 (9 kandidat x 10 seed = 90 run)
    print("\n=== TAHAP 2 KALIBRASI (BATCH 2 KOTA BANDUNG, 10 SEED/KANDIDAT): iters x Tend/T0 ===", flush=True)
    tasks2 = [
        (best_s1["nn_k"], best_s1["t0_factor"], t_end_fac, iters, cfile, mfile, f_bkm)
        for iters in [40000, 80000, 120000]
        for t_end_fac in [0.0005, 0.001, 0.005]
    ]
    with ProcessPoolExecutor(max_workers=4) as ex:
        s2_rows = list(ex.map(_eval_worker, tasks2))

    for r in s2_rows:
        print(
            f"  iters={r['iters']:6d}, Tend/T0={r['t_end_factor']:.4f} -> F={r['f_mean']:.2f}+/-{r['f_sd']:.2f} km "
            f"(turun {r['improv_pct']:.2f}%), t={r['time_mean']:.2f}s (max={r['time_max']:.2f}s, hit3s={r['hit_limit']})",
            flush=True,
        )

    best_s2 = min(s2_rows, key=lambda r: (r["f_mean"], r["f_sd"]))
    print(
        f"\n>> KONFIGURASI FINAL TERKALIBRASI (BATCH 2 KOTA BANDUNG): "
        f"kNN={best_s2['nn_k']}, T0/F0={best_s2['t0_factor']}, Tend/T0={best_s2['t_end_factor']}, "
        f"iters={best_s2['iters']} -> F={best_s2['f_mean']:.2f} km (turun {best_s2['improv_pct']:.2f}%, t={best_s2['time_mean']:.2f}s)",
        flush=True,
    )

    out_json = RES_DIR / "kalibrasi_bandung_b2.json"
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(
            {
                "dataset": "bandung_kalibrasi_100.csv",
                "seeds": CAL_SEEDS,
                "bkm_baseline": m_bkm,
                "stage1": s1_rows,
                "best_stage1": best_s1,
                "stage2": s2_rows,
                "best_stage2": best_s2,
            },
            f,
            indent=2,
        )
    pd.DataFrame(s1_rows).to_csv(RES_DIR / "kalibrasi_bandung_tahap1.csv", index=False)
    pd.DataFrame(s2_rows).to_csv(RES_DIR / "kalibrasi_bandung_tahap2.csv", index=False)
    print(f"Tersimpan: {out_json}", flush=True)


if __name__ == "__main__":
    main()
