import math
import time
import numpy as np
from k_means_constrained import KMeansConstrained


def route_length(route, dist, depot=0):
    if not route:
        return 0.0
    d = dist[depot, route[0]] + dist[route[-1], depot]
    for a, b in zip(route[:-1], route[1:]):
        d += dist[a, b]
    return float(d)


def nearest_neighbor(points, dist, depot=0):
    unvisited = set(points)
    cur, tour = depot, []
    while unvisited:
        nxt = min(unvisited, key=lambda x: dist[cur, x])
        tour.append(nxt)
        unvisited.remove(nxt)
        cur = nxt
    return tour


# 2-Opt asimetris memakai prefix sum agar arah jalan satu arah tetap akurat
def two_opt_asymmetric(route, dist, depot=0, max_passes=200):
    if len(route) < 3:
        return list(route)
    p = [depot] + list(route) + [depot]
    m = len(p)
    for _ in range(max_passes):
        improved = False
        fwd = [0.0] * m
        bwd = [0.0] * m
        for t in range(m - 1):
            fwd[t + 1] = fwd[t] + dist[p[t], p[t + 1]]
            bwd[t + 1] = bwd[t] + dist[p[t + 1], p[t]]
        for i in range(1, m - 2):
            for j in range(i + 1, m - 1):
                old_seg = dist[p[i - 1], p[i]] + (fwd[j] - fwd[i]) + dist[p[j], p[j + 1]]
                new_seg = dist[p[i - 1], p[j]] + (bwd[j] - bwd[i]) + dist[p[i], p[j + 1]]
                if new_seg - old_seg < -1e-9:
                    p[i:j + 1] = p[i:j + 1][::-1]
                    improved = True
                    break
            if improved:
                break
        if not improved:
            break
    return p[1:-1]


def solve_tsp_2opt(points_idx, dist_matrix, depot_idx=0):
    if len(points_idx) <= 1:
        return list(points_idx)
    return two_opt_asymmetric(nearest_neighbor(points_idx, dist_matrix, depot_idx), dist_matrix, depot_idx)


def balanced_sizes(n, k):
    base, extra = divmod(n, k)
    return [base + 1] * extra + [base] * (k - extra)


def _build_results(groups, dist, polish=True, ordered=False):
    results, total = {}, 0.0
    for tech_id, g in enumerate(groups):
        if not polish:
            route = list(g)
        elif ordered:
            route = two_opt_asymmetric(list(g), dist)
        else:
            route = solve_tsp_2opt(list(g), dist)
        d = route_length(route, dist)
        total += d
        results[tech_id] = {"route_indices": route, "distance_km": d, "ticket_count": len(route)}
    return results, total


def _objective(lens, lam):
    return float(sum(lens) + lam * max(lens))


def _insertion_cost(route, p, dist):
    if not route:
        return dist[0, p] + dist[p, 0], 0
    best_c = dist[0, p] + dist[p, route[0]] - dist[0, route[0]]
    best_pos = 0
    for i in range(len(route) - 1):
        c = dist[route[i], p] + dist[p, route[i + 1]] - dist[route[i], route[i + 1]]
        if c < best_c:
            best_c, best_pos = c, i + 1
    c = dist[route[-1], p] + dist[p, 0] - dist[route[-1], 0]
    if c < best_c:
        best_c, best_pos = c, len(route)
    return best_c, best_pos


def _removal_gain(route, pos, dist):
    p = route[pos]
    prev = route[pos - 1] if pos > 0 else 0
    nxt = route[pos + 1] if pos < len(route) - 1 else 0
    return dist[prev, p] + dist[p, nxt] - dist[prev, nxt]


def _neighbors(dist, n, nn_k):
    sym = 0.5 * (dist[1:, 1:] + dist[1:, 1:].T)
    return {
        p: [int(q) + 1 for q in np.argsort(sym[p - 1])[:nn_k + 1] if int(q) + 1 != p][:nn_k]
        for p in range(1, n + 1)
    }


def _state(routes, dist):
    rs = [list(r) for r in routes]
    ls = [route_length(r, dist) for r in rs]
    wh = {p: ri for ri, r in enumerate(rs) for p in r}
    return rs, ls, wh


def _init_bkm(coords, dist, k, floor, ceil_):
    labels = KMeansConstrained(n_clusters=k, size_min=floor, size_max=ceil_, random_state=42).fit_predict(coords)
    return [solve_tsp_2opt([i + 1 for i, l in enumerate(labels) if l == t], dist) for t in range(k)]


def _init_random(n, k, rng):
    perm = (rng.permutation(n) + 1).tolist()
    routes, pos = [], 0
    for sz in balanced_sizes(n, k):
        routes.append(perm[pos:pos + sz])
        pos += sz
    return routes


# Pembanding 1: Sweep + 2-Opt
def run_sweep(coords, dist, num_techs, depot_coord, n_rotations=8):
    t0 = time.time()
    n = len(coords)
    ang = np.arctan2(coords[:, 0] - depot_coord[0], coords[:, 1] - depot_coord[1])
    order = np.argsort(ang)
    sizes = balanced_sizes(n, num_techs)
    best = None
    shifts = sorted(set(np.linspace(0, n, n_rotations, endpoint=False).astype(int).tolist()))
    for s in shifts:
        rolled = np.roll(order, -s)
        groups, pos = [], 0
        for sz in sizes:
            groups.append([int(i) + 1 for i in rolled[pos:pos + sz]])
            pos += sz
        res, total = _build_results(groups, dist)
        if best is None or total < best[1]:
            best = (res, total)
    return best[0], best[1], time.time() - t0


# Tahap 1: Balanced K-Means (kuota tepat n/k tiket per teknisi)
def run_bkm_stage1(coords, dist, num_techs):
    t0 = time.time()
    n = len(coords)
    clf = KMeansConstrained(
        n_clusters=num_techs,
        size_min=n // num_techs,
        size_max=math.ceil(n / num_techs),
        random_state=42,
    )
    labels = clf.fit_predict(coords)
    groups = [[i + 1 for i, l in enumerate(labels) if l == t] for t in range(num_techs)]
    res, total = _build_results(groups, dist)
    return res, total, time.time() - t0


# Pembanding 2: Google OR-Tools (Guided Local Search + warm start BKM)
def run_ortools_bkm_warm(coords, dist, num_techs, time_limit=3.0, span_coeff=1, metaheuristic="GUIDED_LOCAL_SEARCH"):
    from ortools.constraint_solver import pywrapcp, routing_enums_pb2

    t0 = time.time()
    n, k = len(coords), num_techs
    init_routes = _init_bkm(coords, dist, k, n // k, math.ceil(n / k))
    left = max(0.5, time_limit - (time.time() - t0))

    D = np.rint(dist * 1000).astype(np.int64)
    manager = pywrapcp.RoutingIndexManager(n + 1, k, 0)
    routing = pywrapcp.RoutingModel(manager)
    dist_cb = routing.RegisterTransitCallback(
        lambda i, j: int(D[manager.IndexToNode(i), manager.IndexToNode(j)])
    )
    routing.SetArcCostEvaluatorOfAllVehicles(dist_cb)

    count_cb = routing.RegisterUnaryTransitCallback(lambda i: 0 if manager.IndexToNode(i) == 0 else 1)
    routing.AddDimension(count_cb, 0, math.ceil(n / k), True, "count")
    count_dim = routing.GetDimensionOrDie("count")
    for v in range(k):
        routing.solver().Add(count_dim.CumulVar(routing.End(v)) >= n // k)

    if span_coeff > 0:
        routing.AddDimension(dist_cb, 0, 10**9, True, "dist")
        routing.GetDimensionOrDie("dist").SetGlobalSpanCostCoefficient(int(span_coeff))

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    params.local_search_metaheuristic = getattr(routing_enums_pb2.LocalSearchMetaheuristic, metaheuristic)
    params.time_limit.FromMilliseconds(max(100, int(left * 1000)))

    routing.CloseModelWithParameters(params)
    init = routing.ReadAssignmentFromRoutes([list(r) for r in init_routes], True)
    sol = routing.SolveFromAssignmentWithParameters(init, params) if init is not None else None
    if sol is None:
        raise RuntimeError("OR-Tools gagal menemukan solusi layak.")

    groups = []
    for v in range(k):
        idx, r = routing.Start(v), []
        while not routing.IsEnd(idx):
            node = manager.IndexToNode(idx)
            if node != 0:
                r.append(node)
            idx = sol.Value(routing.NextVar(idx))
        groups.append(r)
    res, total = _build_results(groups, dist, ordered=True)
    return res, total, time.time() - t0


# Tahap 2: Simulated Annealing antarrute dengan kuota terkunci
def run_simulated_annealing(coords, dist, num_techs, init="bkm", lam=1.0, iters=80000,
                            t0_factor=0.005, t_end_factor=0.0005, nn_k=30, seed=42, time_limit=3.0):
    t_start = time.time()
    n, k = len(coords), num_techs
    floor, ceil_ = n // k, math.ceil(n / k)
    neigh = _neighbors(dist, n, nn_k)
    rng = np.random.default_rng(seed)

    routes0 = _init_bkm(coords, dist, k, floor, ceil_) if init == "bkm" else _init_random(n, k, rng)
    rs, ls, wh = _state(routes0, dist)
    cur_f = _objective(ls, lam)
    best_f, best_rs = cur_f, [list(r) for r in rs]
    T = t0_factor * cur_f
    alpha = t_end_factor ** (1.0 / iters)
    pts = np.arange(1, n + 1)

    for it in range(iters):
        if it % 512 == 0 and time.time() - t_start > time_limit:
            break
        T *= alpha
        a = int(pts[rng.integers(n)])
        ia = wh[a]
        nb = neigh[a]
        b = nb[int(rng.integers(len(nb)))]
        ib = wh[b]
        if ib == ia:
            continue
        pos_a = rs[ia].index(a)
        gain_a = _removal_gain(rs[ia], pos_a, dist)
        new = list(ls)

        if rng.random() < 0.5 and len(rs[ia]) - 1 >= floor and len(rs[ib]) + 1 <= ceil_:
            kind = "relocate"
            cost, ins = _insertion_cost(rs[ib], a, dist)
            new[ia] = ls[ia] - gain_a
            new[ib] = ls[ib] + cost
        else:
            kind = "swap"
            pos_b = rs[ib].index(b)
            gain_b = _removal_gain(rs[ib], pos_b, dist)
            ra = rs[ia][:pos_a] + rs[ia][pos_a + 1:]
            rb = rs[ib][:pos_b] + rs[ib][pos_b + 1:]
            cost_b, ins_b = _insertion_cost(ra, b, dist)
            cost_a, ins_a = _insertion_cost(rb, a, dist)
            new[ia] = ls[ia] - gain_a + cost_b
            new[ib] = ls[ib] - gain_b + cost_a

        new_f = _objective(new, lam)
        delta = new_f - cur_f
        if delta < 0 or rng.random() < math.exp(-delta / max(T, 1e-12)):
            if kind == "relocate":
                rs[ia].pop(pos_a)
                rs[ib].insert(ins, a)
                wh[a] = ib
            else:
                ra.insert(ins_b, b)
                rb.insert(ins_a, a)
                rs[ia], rs[ib] = ra, rb
                wh[a], wh[b] = ib, ia
            ls, cur_f = new, new_f
            if cur_f < best_f - 1e-9:
                best_f, best_rs = cur_f, [list(r) for r in rs]

    # Cek ulang jarak eksak agar tidak ada selisih hitung inkremental
    for ri in range(k):
        exact_l = route_length(rs[ri], dist)
        assert abs(exact_l - ls[ri]) < 1e-6

    res, total = _build_results(best_rs, dist, ordered=True)
    return res, total, time.time() - t_start


# Hitung metrik performa (F, Dtotal, Dmaks, Rentang, CV populasi, Indeks Jain)
def evaluate(res, dur_matrix=None):
    km = np.array([v["distance_km"] for v in res.values()], dtype=float)
    cnt = np.array([v["ticket_count"] for v in res.values()], dtype=int)
    all_nodes = [p for v in res.values() for p in v["route_indices"]]
    sq = float((km ** 2).sum())
    out = {
        "total_km": float(km.sum()),
        "km_per_tech": km.tolist(),
        "tickets": cnt.tolist(),
        "max_km": float(km.max()),
        "min_km": float(km.min()),
        "range_km": float(km.max() - km.min()),
        "cv_km": float(km.std(ddof=0) / km.mean()) if km.mean() > 0 else 0.0,
        "jain_km": float(km.sum() ** 2 / (len(km) * sq)) if sq > 0 else 1.0,
        "objective": float(km.sum() + km.max()),
        "balanced": bool(cnt.max() - cnt.min() <= 1 and cnt.min() == 20 and cnt.max() == 20),
        "unique_100": bool(len(all_nodes) == 100 and len(set(all_nodes)) == 100),
    }
    if dur_matrix is not None:
        mins = [route_length(v["route_indices"], dur_matrix) for v in res.values()]
        out["total_min"] = float(sum(mins))
        out["max_min"] = float(max(mins))
        out["min_per_tech"] = mins
    return out
