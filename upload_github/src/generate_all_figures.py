"""
Menghasilkan seluruh 5 gambar publikasi (300 DPI) untuk naskah
optimasi perutean pemeliharaan menara BTS 4G LTE Kota Bandung (OpenCelliD + OSRM):
  - gambar1_sebaran_bts_bandung.png   : Sebaran spasial 100 menara BTS & depot Kota Bandung
  - gambar2_diagram_alir.png          : Diagram alir dua tahap Balanced K-Means & Simulated Annealing
  - gambar3_perbandingan_klaster.png  : K-Means standar vs Balanced K-Means pada Kota Bandung
  - gambar4_kuota_teknisi.png         : Diagram batang kuota menara per teknisi
  - gambar5_rute_osrm_bandung.png     : Peta komparasi rute jalan raya OSRM asli (4 panel)
"""

import json
import math
import time
import urllib.request
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.patches as patches
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
from k_means_constrained import KMeansConstrained
from sklearn.cluster import KMeans


ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
RES_DIR = ROOT / "results"
FIG_DIR = ROOT / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)

DEPOT = (-6.9177, 107.6134)
K = 5
TECH_COLORS = ["#E69F00", "#56B4E9", "#009E73", "#0072B2", "#CC79A7"]
OSRM_ROUTE = "https://router.project-osrm.org/route/v1/driving"


def fmt_id(val: float, dec: int = 2) -> str:
    return f"{val:.{dec}f}".replace(".", ",")


def fetch_route_geometry(seq_latlon):
    """Ambil koordinat polyline jalan raya nyata dari OSRM /route/v1/driving (GeoJSON)."""
    c_str = ";".join(f"{lo:.6f},{la:.6f}" for la, lo in seq_latlon)
    url = f"{OSRM_ROUTE}/{c_str}?overview=full&geometries=geojson"
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Academic-VRP-Research/1.0"})
            with urllib.request.urlopen(req, timeout=35) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            if data.get("code") == "Ok":
                return data["routes"][0]["geometry"]["coordinates"]  # [[lon, lat], ...]
            raise RuntimeError(f"OSRM route error: {data}")
        except Exception:
            if attempt == 3:
                raise
            time.sleep(1.5 * (attempt + 1))


def draw_gambar1(coords):
    plt.rcParams["font.family"] = "DejaVu Sans"
    fig, ax = plt.subplots(figsize=(6.4, 4.6), dpi=300)
    ax.set_facecolor("white")
    ax.grid(True, linestyle=":", linewidth=0.55, color="#D5D8DC", zorder=0)

    cos_lat = math.cos(math.radians(DEPOT[0]))
    theta = np.linspace(0, 2 * np.pi, 360)
    label_angles = {4: 48, 8: 22, 12: 14}
    for r_km in [4, 8, 12]:
        dlat = (r_km / 111.132) * np.sin(theta)
        dlon = (r_km / (111.320 * cos_lat)) * np.cos(theta)
        ax.plot(DEPOT[1] + dlon, DEPOT[0] + dlat, linestyle="--", linewidth=0.95, color="#85929E", zorder=1)
        ang = math.radians(label_angles[r_km])
        lx = DEPOT[1] + (r_km / (111.320 * cos_lat)) * math.cos(ang)
        ly = DEPOT[0] + (r_km / 111.132) * math.sin(ang)
        ax.text(
            lx, ly, f"{r_km} km", fontsize=8.0, color="#4A5568", ha="center", va="center",
            bbox=dict(boxstyle="round,pad=0.18", facecolor="white", edgecolor="#CBD5E0", linewidth=0.6),
            zorder=4,
        )

    ax.scatter(
        coords[:, 1], coords[:, 0], s=42, color="#2563EB", edgecolors="#1E293B",
        linewidths=0.65, label="Menara BTS 4G LTE (n = 100)", zorder=5,
    )
    ax.scatter(
        [DEPOT[1]], [DEPOT[0]], marker="^", s=165, color="#DC2626", edgecolors="#111111",
        linewidths=0.9, label="Depot Operasional", zorder=7,
    )

    pad_lon, pad_lat = 0.015, 0.014
    ax.set_xlim(min(coords[:, 1].min(), DEPOT[1]) - pad_lon, max(coords[:, 1].max(), DEPOT[1]) + pad_lon)
    ax.set_ylim(min(coords[:, 0].min(), DEPOT[0]) - pad_lat, max(coords[:, 0].max(), DEPOT[0]) + pad_lat)
    ax.set_aspect("equal", adjustable="box")
    ax.xaxis.set_major_locator(mticker.MultipleLocator(0.05))
    ax.yaxis.set_major_locator(mticker.MultipleLocator(0.04))
    ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:.2f}°E".replace(".", ",")))
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda y, _: f"{abs(y):.2f}°S".replace(".", ",")))
    ax.tick_params(labelsize=8.5)
    ax.set_xlabel("Bujur Timur", fontsize=9.8, fontweight="medium")
    ax.set_ylabel("Lintang Selatan", fontsize=9.8, fontweight="medium")
    ax.legend(loc="upper right", fontsize=8.3, frameon=True, facecolor="white", edgecolor="#CBD5E0")
    plt.tight_layout()
    out = FIG_DIR / "gambar1_sebaran_bts_bandung.png"
    fig.savefig(out, dpi=300, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    print("OK:", out)


def draw_gambar2_flowchart():
    plt.rcParams["font.family"] = "DejaVu Sans"
    fig, ax = plt.subplots(figsize=(5.4, 9.8), dpi=300)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 21.5)
    ax.axis("off")

    edge_c = "#1F2937"
    fill_term = "#EEF2F7"
    fill_box = "#FFFFFF"
    lw = 1.4

    def arrow(x1, y1, x2, y2):
        ax.annotate(
            "", xy=(x2, y2), xytext=(x1, y1),
            arrowprops=dict(arrowstyle="-|>,head_width=0.22,head_length=0.32", color=edge_c, lw=1.4),
            zorder=3,
        )

    def terminator(y, text):
        box = patches.FancyBboxPatch(
            (3.4, y - 0.42), 3.2, 0.84, boxstyle="round,pad=0.05,rounding_size=0.35",
            facecolor=fill_term, edgecolor=edge_c, linewidth=lw, zorder=4,
        )
        ax.add_patch(box)
        ax.text(5.0, y, text, ha="center", va="center", fontsize=9.5, fontweight="bold", color=edge_c, zorder=5)

    def parallelogram(y, text, w=6.8, h=1.08, skew=0.45):
        cx = 5.0
        pts = [
            (cx - w / 2 + skew, y + h / 2),
            (cx + w / 2 + skew, y + h / 2),
            (cx + w / 2 - skew, y - h / 2),
            (cx - w / 2 - skew, y - h / 2),
        ]
        poly = patches.Polygon(pts, closed=True, facecolor=fill_box, edgecolor=edge_c, linewidth=lw, zorder=4)
        ax.add_patch(poly)
        ax.text(cx, y, text, ha="center", va="center", fontsize=8.6, color=edge_c, zorder=5)

    def process(y, text, w=6.8, h=1.02):
        rect = patches.Rectangle(
            (5.0 - w / 2, y - h / 2), w, h, facecolor=fill_box, edgecolor=edge_c, linewidth=lw, zorder=4
        )
        ax.add_patch(rect)
        ax.text(5.0, y, text, ha="center", va="center", fontsize=8.6, color=edge_c, zorder=5)

    def diamond(y, text, w=3.6, h=1.42):
        cx = 5.0
        pts = [(cx, y + h / 2), (cx + w / 2, y), (cx, y - h / 2), (cx - w / 2, y)]
        poly = patches.Polygon(pts, closed=True, facecolor=fill_box, edgecolor=edge_c, linewidth=lw, zorder=4)
        ax.add_patch(poly)
        ax.text(cx, y, text, ha="center", va="center", fontsize=8.6, fontweight="bold", color=edge_c, zorder=5)

    ys = {
        "start": 20.6,
        "input": 18.85,
        "bkm": 17.0,
        "tsp": 15.2,
        "sa_init": 13.4,
        "swap": 11.6,
        "accept": 9.45,
        "update": 7.45,
        "cool": 5.85,
        "done_iter": 3.85,
        "polish": 2.15,
        "output": 0.95,
    }
    # Slightly rescale vertical spacing so Output + Selesai fit spaciously
    ax.set_ylim(-1.1, 21.4)
    ys = {
        "start": 20.6,
        "input": 18.85,
        "bkm": 17.05,
        "tsp": 15.30,
        "sa_init": 13.55,
        "swap": 11.80,
        "accept": 9.75,
        "update": 7.80,
        "cool": 6.25,
        "done_iter": 4.35,
        "polish": 2.45,
        "output": 0.90,
        "end": -0.50,
    }

    terminator(ys["start"], "Mulai")
    parallelogram(ys["input"], "Input Data:\nLokasi Menara BTS, Matriks OSRM, Depot, & Teknisi (k)")
    process(ys["bkm"], "Klasterisasi Menara Seimbang\n(Balanced K-Means)")
    process(ys["tsp"], "Pembentukan Rute Awal Tiap Klaster\n(Nearest Neighbor & 2-Opt Asimetris)")
    process(ys["sa_init"], "Inisialisasi Parameter\nSimulated Annealing Terkalibrasi")
    process(ys["swap"], "Pertukaran Menara Antar-Rute\n(Swap Neighborhood Terbatas $k_{\\mathrm{NN}}$)")
    diamond(ys["accept"], "Solusi Baru\nDiterima?")
    process(ys["update"], "Perbarui Solusi Rute", w=6.2, h=0.82)
    process(ys["cool"], "Penurunan Suhu (Cooling)", w=4.8, h=0.82)
    diamond(ys["done_iter"], "Iterasi\nSelesai?")
    process(ys["polish"], "Perapian Rute Akhir (2-Opt Asimetris)", w=6.8, h=0.84)
    parallelogram(ys["output"], "Output Hasil Optimasi:\nRute Jalan OSRM & Penugasan Tiap Teknisi", h=0.95)
    terminator(ys["end"], "Selesai")

    # Main vertical arrows
    arrow(5.0, ys["start"] - 0.42, 5.0, ys["input"] + 0.54)
    arrow(5.0, ys["input"] - 0.54, 5.0, ys["bkm"] + 0.51)
    arrow(5.0, ys["bkm"] - 0.51, 5.0, ys["tsp"] + 0.51)
    arrow(5.0, ys["tsp"] - 0.51, 5.0, ys["sa_init"] + 0.51)
    arrow(5.0, ys["sa_init"] - 0.51, 5.0, ys["swap"] + 0.51)
    arrow(5.0, ys["swap"] - 0.51, 5.0, ys["accept"] + 0.71)
    arrow(5.0, ys["accept"] - 0.71, 5.0, ys["update"] + 0.41)
    ax.text(5.22, (ys["accept"] - 0.71 + ys["update"] + 0.41) / 2, "Ya", fontsize=8.3, fontweight="bold", color=edge_c, va="center")
    arrow(5.0, ys["update"] - 0.41, 5.0, ys["cool"] + 0.41)
    arrow(5.0, ys["cool"] - 0.41, 5.0, ys["done_iter"] + 0.71)
    arrow(5.0, ys["done_iter"] - 0.71, 5.0, ys["polish"] + 0.42)
    ax.text(5.22, (ys["done_iter"] - 0.71 + ys["polish"] + 0.42) / 2, "Ya", fontsize=8.3, fontweight="bold", color=edge_c, va="center")
    arrow(5.0, ys["polish"] - 0.42, 5.0, ys["output"] + 0.48)
    arrow(5.0, ys["output"] - 0.48, 5.0, ys["end"] + 0.42)

    # Branch: Solusi Baru Diterima? -> Tidak -> Cooling
    ax.plot([6.8, 8.75, 8.75], [ys["accept"], ys["accept"], ys["cool"]], color=edge_c, lw=1.4, zorder=3)
    arrow(8.75, ys["cool"], 7.4, ys["cool"])
    ax.text(7.75, ys["accept"] + 0.24, "Tidak", fontsize=8.3, fontweight="bold", color=edge_c, ha="center")

    # Loop: Iterasi Selesai? -> Tidak -> Swap Neighborhood
    ax.plot([3.2, 1.05, 1.05], [ys["done_iter"], ys["done_iter"], ys["swap"]], color=edge_c, lw=1.4, zorder=3)
    arrow(1.05, ys["swap"], 1.6, ys["swap"])
    ax.text(2.15, ys["done_iter"] + 0.24, "Tidak", fontsize=8.3, fontweight="bold", color=edge_c, ha="center")

    plt.tight_layout(pad=0.2)
    out = FIG_DIR / "gambar2_diagram_alir.png"
    fig.savefig(out, dpi=300)
    plt.close(fig)
    print("OK:", out)


def draw_gambar3_and_4(coords):
    km_std = KMeans(n_clusters=K, random_state=42, n_init=10).fit(coords)
    std_labels = km_std.labels_
    # Urutkan label K-Means standar dari kuota terbanyak ke tersedikit (biar rapi di legenda & diagram batang)
    std_order = sorted(range(K), key=lambda c: -int((std_labels == c).sum()))
    std_remap = {old: new for new, old in enumerate(std_order)}
    std_labels_ord = np.array([std_remap[c] for c in std_labels])
    std_counts = [int((std_labels_ord == i).sum()) for i in range(K)]

    bkm = KMeansConstrained(n_clusters=K, size_min=20, size_max=20, random_state=42)
    bkm_labels = bkm.fit_predict(coords)
    bkm_counts = [int((bkm_labels == i).sum()) for i in range(K)]

    # Gambar 3: Side-by-side spatial clustering
    plt.rcParams["font.family"] = "DejaVu Sans"
    fig, axes = plt.subplots(1, 2, figsize=(9.6, 3.85), dpi=300, sharey=True)
    pad_lon, pad_lat = 0.012, 0.010
    xlim = (coords[:, 1].min() - pad_lon, coords[:, 1].max() + pad_lon)
    ylim = (coords[:, 0].min() - pad_lat, coords[:, 0].max() + pad_lat)

    for ax, labels, counts, title in [
        (axes[0], std_labels_ord, std_counts, "(a) K-Means Standar"),
        (axes[1], bkm_labels, bkm_counts, "(b) Balanced K-Means"),
    ]:
        ax.set_facecolor("white")
        ax.grid(True, linestyle=":", linewidth=0.55, color="#D5D8DC", zorder=0)
        for t in range(K):
            mask = labels == t
            ax.scatter(
                coords[mask, 1], coords[mask, 0], s=36, color=TECH_COLORS[t],
                edgecolors="#222222", linewidths=0.55, label=f"Teknisi {t+1} ({counts[t]} situs)", zorder=4,
            )
        ax.scatter(
            [DEPOT[1]], [DEPOT[0]], marker="^", s=135, color="#DC2626", edgecolors="#111111",
            linewidths=0.85, label="Depot", zorder=7,
        )
        ax.set_title(title, fontsize=10.5, fontweight="bold", pad=36)
        ax.legend(
            loc="lower center", bbox_to_anchor=(0.5, 1.01), ncol=3, fontsize=7.4,
            frameon=True, facecolor="white", edgecolor="#CBD5E0", columnspacing=0.8, handletextpad=0.3,
        )
        ax.set_xlim(xlim)
        ax.set_ylim(ylim)
        ax.set_aspect("equal", adjustable="box")
        ax.xaxis.set_major_locator(mticker.MultipleLocator(0.05))
        ax.yaxis.set_major_locator(mticker.MultipleLocator(0.04))
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:.2f}°E".replace(".", ",")))
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda y, _: f"{abs(y):.2f}°S".replace(".", ",")))
        ax.tick_params(labelsize=8.0)
        ax.set_xlabel("Bujur Timur", fontsize=9.0)
    axes[0].set_ylabel("Lintang Selatan", fontsize=9.0)
    plt.tight_layout()
    out3 = FIG_DIR / "gambar3_perbandingan_klaster.png"
    fig.savefig(out3, dpi=300, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    print("OK:", out3)

    # Gambar 4: Bar chart kuota menara per teknisi
    fig, ax = plt.subplots(figsize=(6.4, 4.3), dpi=300)
    x = np.arange(K)
    w = 0.36
    b1 = ax.bar(x - w / 2, std_counts, width=w, color="#F06565", edgecolor="#991B1B", linewidth=0.9, label="K-Means Standar", zorder=3)
    b2 = ax.bar(x + w / 2, bkm_counts, width=w, color="#34D399", edgecolor="#065F46", linewidth=0.9, label="Balanced K-Means", zorder=3)
    ax.axhline(20, linestyle="--", color="#1D4ED8", linewidth=1.35, label="Target Kuota Ideal (q = 20)", zorder=4)

    for bars in (b1, b2):
        for bar in bars:
            h = int(bar.get_height())
            ax.text(bar.get_x() + bar.get_width() / 2, h + 0.65, str(h), ha="center", va="bottom", fontsize=9.0, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels([f"Teknisi {i+1}" for i in range(K)], fontsize=9.2)
    ax.set_ylabel("Jumlah Menara BTS Ditugaskan", fontsize=9.6)
    ax.set_ylim(0, max(std_counts) + 7)
    ax.grid(axis="y", linestyle=":", linewidth=0.6, color="#CBD5E0", zorder=0)
    ax.legend(loc="upper right", fontsize=8.5, frameon=True, facecolor="white", edgecolor="#CBD5E0")
    plt.tight_layout()
    out4 = FIG_DIR / "gambar4_kuota_teknisi.png"
    fig.savefig(out4, dpi=300)
    plt.close(fig)
    print("OK:", out4)


def draw_gambar5_osrm_map(coords):
    with open(RES_DIR / "utama_routes.json", "r", encoding="utf-8") as f:
        routes = json.load(f)
    with open(RES_DIR / "master_kota_bandung.json", "r", encoding="utf-8") as f:
        master = json.load(f)

    utama = master["utama_b1"]
    med_seed = routes["median_seed"]
    moved_set = set(routes["moved_nodes"])

    geom_cache = RES_DIR / "utama_osrm_geometries.json"
    if geom_cache.exists():
        with open(geom_cache, "r", encoding="utf-8") as f:
            geoms = json.load(f)
    else:
        geoms = {}
        method_keys = ["sweep", "bkm_stage1", "ortools_ref", "bkm_sa_median"]
        total_req = len(method_keys) * K
        done = 0
        for mk in method_keys:
            geoms[mk] = {}
            for t_idx in range(K):
                done += 1
                t_str = str(t_idx)
                nodes = routes[mk][t_str]
                seq = [DEPOT] + [(float(coords[n - 1, 0]), float(coords[n - 1, 1])) for n in nodes] + [DEPOT]
                print(f"[{done}/{total_req}] Fetching OSRM road polyline {mk} T{t_idx+1}...", flush=True)
                geoms[mk][t_str] = fetch_route_geometry(seq)
                time.sleep(0.25)
        with open(geom_cache, "w", encoding="utf-8") as f:
            json.dump(geoms, f)

    panels = [
        ("sweep", "(a) Sweep + 2-Opt", utama["sweep"], False),
        ("bkm_stage1", "(b) Balanced K-Means Tahap 1", utama["bkm_stage1"], False),
        ("ortools_ref", "(c) Google OR-Tools", utama["ortools_3s_ref"], False),
        ("bkm_sa_median", f"(d) Usulan: BKM-SA (Seed {med_seed})", utama["bkmsa_median"], True),
    ]

    all_lons = [DEPOT[1]] + coords[:, 1].tolist()
    all_lats = [DEPOT[0]] + coords[:, 0].tolist()
    for mk in geoms:
        for t in geoms[mk]:
            arr = np.array(geoms[mk][t])
            all_lons.extend(arr[:, 0].tolist())
            all_lats.extend(arr[:, 1].tolist())
    lon_min, lon_max = min(all_lons) - 0.008, max(all_lons) + 0.008
    lat_min, lat_max = min(all_lats) - 0.008, max(all_lats) + 0.008

    plt.rcParams["font.family"] = "DejaVu Sans"
    fig, axes = plt.subplots(2, 2, figsize=(10.5, 7.3), dpi=300)

    for ax, (mk, title_top, met, show_moved) in zip(axes.flatten(), panels):
        ax.set_facecolor("#FAFAFA")
        ax.grid(True, linestyle=":", linewidth=0.55, color="#CCCCCC", zorder=0)
        for t_idx in range(K):
            t_str = str(t_idx)
            poly = np.array(geoms[mk][t_str])
            ax.plot(poly[:, 0], poly[:, 1], color=TECH_COLORS[t_idx], linewidth=1.6, alpha=0.88, zorder=2 + t_idx * 0.1)
            node_ids = routes[mk][t_str]
            pts = np.array([[coords[n - 1, 1], coords[n - 1, 0]] for n in node_ids])
            ax.scatter(pts[:, 0], pts[:, 1], s=23, color=TECH_COLORS[t_idx], edgecolors="#222222", linewidths=0.45, zorder=5)
        if show_moved and moved_set:
            mpts = np.array([[coords[n - 1, 1], coords[n - 1, 0]] for n in sorted(moved_set)])
            ax.scatter(mpts[:, 0], mpts[:, 1], s=55, facecolors="none", edgecolors="#111111", linewidths=1.05, zorder=6)
        ax.scatter([DEPOT[1]], [DEPOT[0]], marker="^", s=115, color="#DC2626", edgecolors="#111111", linewidths=0.8, zorder=8)

        sub_metrics = (
            rf"$D_{{\mathrm{{total}}}}$ = {fmt_id(met['total_km'])} km | "
            rf"$D_{{\mathrm{{maks}}}}$ = {fmt_id(met['max_km'])} km | "
            f"Jain = {fmt_id(met['jain_km'], 4)}"
        )
        ax.set_title(f"{title_top}\n{sub_metrics}", fontsize=9.2, fontweight="bold", pad=6)
        ax.set_xlim(lon_min, lon_max)
        ax.set_ylim(lat_min, lat_max)
        ax.set_aspect("equal", adjustable="box")
        ax.xaxis.set_major_locator(mticker.MultipleLocator(0.05))
        ax.yaxis.set_major_locator(mticker.MultipleLocator(0.04))
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:.2f}°E".replace(".", ",")))
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda y, _: f"{abs(y):.2f}°S".replace(".", ",")))
        ax.tick_params(labelsize=7.5)
        ax.set_xlabel("Bujur Timur", fontsize=8.0)
        ax.set_ylabel("Lintang Selatan", fontsize=8.0)

    handles = [
        plt.Line2D([0], [0], marker="^", color="w", markerfacecolor="#DC2626", markeredgecolor="#111111", markersize=8.5, label="Depot Operasional")
    ]
    for i in range(K):
        handles.append(plt.Line2D([0], [0], color=TECH_COLORS[i], linewidth=2.0, label=f"Rute Teknisi {i+1}"))
    handles.append(
        plt.Line2D([0], [0], marker="o", color="w", markerfacecolor="none", markeredgecolor="#111111", markeredgewidth=1.1, markersize=7, label=f"Menara Berpindah ({len(moved_set)})")
    )
    fig.legend(
        handles=handles, loc="lower center", ncol=4, fontsize=8.2,
        frameon=True, facecolor="white", edgecolor="#CCCCCC", bbox_to_anchor=(0.5, 0.01),
    )
    plt.tight_layout(rect=[0.0, 0.075, 1.0, 1.0], h_pad=1.4, w_pad=1.0)
    out5 = FIG_DIR / "gambar5_rute_osrm_bandung.png"
    fig.savefig(out5, dpi=300, bbox_inches="tight", pad_inches=0.08)
    plt.close(fig)
    print("OK:", out5)


def main():
    df = pd.read_csv(DATA_DIR / "bandung_utama_100.csv")
    coords = df[["lat", "lon"]].values.astype(float)
    draw_gambar1(coords)
    draw_gambar2_flowchart()
    draw_gambar3_and_4(coords)
    draw_gambar5_osrm_map(coords)
    print("\nSEMUA 5 GAMBAR PUBLIKASI BERHASIL DIRENDER!")


if __name__ == "__main__":
    main()
