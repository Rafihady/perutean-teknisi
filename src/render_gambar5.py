import json
import time
import urllib.request
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd

from optimizer_osrm import evaluate, route_length

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RES_DIR = ROOT / "results"
DEPOT = (-6.9140, 107.6550)
OSRM_ROUTE_BASE = "https://router.project-osrm.org/route/v1/driving"


def fetch_route_geometry(seq_coords):
    coord_str = ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in seq_coords)
    url = f"{OSRM_ROUTE_BASE}/{coord_str}?overview=full&geometries=geojson"
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "VRP-Research/1.0"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if data.get("code") == "Ok" and data.get("routes"):
                return data["routes"][0]["geometry"]["coordinates"]
        except Exception:
            if attempt == 2:
                raise
            time.sleep(1.0)
    raise RuntimeError("Gagal mengambil geometri rute OSRM.")


def fmt_id(val, decimals=2):
    return f"{val:.{decimals}f}".replace(".", ",")


def metrics_from_route_dict(rdict, dist):
    res = {}
    for t_str, nodes in rdict.items():
        res[int(t_str)] = {"route_indices": nodes, "distance_km": route_length(nodes, dist), "ticket_count": len(nodes)}
    return evaluate(res)


def main():
    df = pd.read_csv(DATA_DIR / "dataset_anonim_100.csv")
    coords = df[["lat", "lon"]].values.astype(float)
    dist = pd.read_csv(DATA_DIR / "matriks_jarak_osrm_101x101.csv", index_col=0).values.astype(float)

    with open(RES_DIR / "osrm_final_10inst_routes.json", "r", encoding="utf-8") as f:
        routes_final = json.load(f)

    # Gunakan cache geometri jalan OSRM jika sudah ada
    geom_file = RES_DIR / "osrm_final_10inst_geometries.json"
    if geom_file.exists():
        with open(geom_file, "r", encoding="utf-8") as f:
            geoms = json.load(f)
    else:
        geoms = {}
        for mk in ("sweep", "bkm_stage1", "ortools_ref", "bkm_sa_seed42"):
            geoms[mk] = {}
            for t_str, nodes in routes_final[mk].items():
                seq = [DEPOT] + [(float(coords[n - 1, 0]), float(coords[n - 1, 1])) for n in nodes] + [DEPOT]
                geoms[mk][t_str] = fetch_route_geometry(seq)
                time.sleep(0.25)
        with open(geom_file, "w", encoding="utf-8") as f:
            json.dump(geoms, f)

    tech_colors = ["#E69F00", "#56B4E9", "#009E73", "#0072B2", "#CC79A7"]
    moved_set = set(routes_final["moved_nodes_seed42"])
    panels = [
        ("sweep", "(a) Sweep + 2-Opt", metrics_from_route_dict(routes_final["sweep"], dist), False),
        ("bkm_stage1", "(b) Balanced K-Means Tahap 1", metrics_from_route_dict(routes_final["bkm_stage1"], dist), False),
        ("ortools_ref", "(c) Google OR-Tools", metrics_from_route_dict(routes_final["ortools_ref"], dist), False),
        ("bkm_sa_seed42", "(d) Usulan: BKM-SA (Tahap 2)", metrics_from_route_dict(routes_final["bkm_sa_seed42"], dist), True),
    ]

    plt.rcParams["font.family"] = "DejaVu Sans"
    fig, axes = plt.subplots(2, 2, figsize=(10.5, 9.8), dpi=300)
    all_lons = [DEPOT[1]] + coords[:, 1].tolist()
    all_lats = [DEPOT[0]] + coords[:, 0].tolist()
    for mk in geoms:
        for t in geoms[mk]:
            arr = np.array(geoms[mk][t])
            all_lons.extend(arr[:, 0].tolist())
            all_lats.extend(arr[:, 1].tolist())
    lon_min, lon_max = min(all_lons) - 0.010, max(all_lons) + 0.010
    lat_min, lat_max = min(all_lats) - 0.010, max(all_lats) + 0.010

    for ax, (mk, title_top, met, show_moved) in zip(axes.flatten(), panels):
        ax.set_facecolor("#FAFAFA")
        ax.grid(True, linestyle=":", linewidth=0.55, color="#CCCCCC", zorder=0)
        for t_idx in range(5):
            t_str = str(t_idx)
            poly = np.array(geoms[mk][t_str])
            ax.plot(poly[:, 0], poly[:, 1], color=tech_colors[t_idx], linewidth=1.55, alpha=0.88, zorder=2 + t_idx * 0.1)
            pts = np.array([[coords[n - 1, 1], coords[n - 1, 0]] for n in routes_final[mk][t_str]])
            ax.scatter(pts[:, 0], pts[:, 1], s=22, color=tech_colors[t_idx], edgecolors="#222222", linewidths=0.45, zorder=5)
        if show_moved and moved_set:
            mpts = np.array([[coords[n - 1, 1], coords[n - 1, 0]] for n in sorted(moved_set)])
            ax.scatter(mpts[:, 0], mpts[:, 1], s=52, facecolors="none", edgecolors="#111111", linewidths=1.05, zorder=6)
        ax.scatter([DEPOT[1]], [DEPOT[0]], marker="^", s=110, color="#D62728", edgecolors="#111111", linewidths=0.8, zorder=8)
        sub_metrics = (
            rf"$D_{{\mathrm{{total}}}}$ = {fmt_id(met['total_km'])} km | "
            rf"$D_{{\mathrm{{maks}}}}$ = {fmt_id(met['max_km'])} km | "
            f"Jain = {fmt_id(met['jain_km'], 4)}"
        )
        ax.set_title(f"{title_top}\n{sub_metrics}", fontsize=9.2, fontweight="bold", pad=6)
        ax.set_xlim(lon_min, lon_max)
        ax.set_ylim(lat_min, lat_max)
        ax.set_aspect("equal", adjustable="box")
        ax.xaxis.set_major_locator(mticker.MultipleLocator(0.10))
        ax.yaxis.set_major_locator(mticker.MultipleLocator(0.08))
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:.2f}°E".replace(".", ",")))
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda y, _: f"{abs(y):.2f}°S".replace(".", ",")))
        ax.tick_params(labelsize=7.5)
        ax.set_xlabel("Bujur Timur", fontsize=8)
        ax.set_ylabel("Lintang Selatan", fontsize=8)

    handles = [plt.Line2D([0], [0], marker="^", color="w", markerfacecolor="#D62728", markeredgecolor="#111111", markersize=8.5, label="Depot Operasional")]
    for i in range(5):
        handles.append(plt.Line2D([0], [0], color=tech_colors[i], linewidth=2.0, label=f"Rute Teknisi {i+1}"))
    handles.append(plt.Line2D([0], [0], marker="o", color="w", markerfacecolor="none", markeredgecolor="#111111", markeredgewidth=1.1, markersize=7, label=f"Tiket Berpindah Penugasan ({len(moved_set)})"))
    fig.legend(handles=handles, loc="lower center", ncol=4, fontsize=8.2, frameon=True, facecolor="white", edgecolor="#CCCCCC", bbox_to_anchor=(0.5, 0.01))
    plt.tight_layout(rect=[0.0, 0.065, 1.0, 1.0], h_pad=1.6, w_pad=1.2)
    out_png = RES_DIR / "gambar5_rute_osrm.png"
    fig.savefig(out_png, dpi=300)
    plt.close(fig)
    print("Disimpan:", out_png)


if __name__ == "__main__":
    main()
