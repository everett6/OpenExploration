"""Eleven geometric comparisons (page 12). No traffic, no access. Lattices at 700 km come from references.cpp (Data/references.txt)."""
import numpy as np
from collections import defaultdict
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import coo_array
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree
from data import DATA
from patterns import R, MU

LIMIT = {"46.2": 2600, "98.186": 2400}                                            # planes searched, as in the README; 360 for the others
ILL = {"mean": (44., 170, 10, 159), "repeated": (98.186, 418, 3, 160)}


def groups(item):
    """[height, tilt, p, q, f, node offset deg, phase offset deg]"""
    i, p, q, f = ILL[item]; return [[650. + l, i, p, q, f, 13751 * l % 36000 / 100, 14909 * l % 36000 / 100] for l in range(1350)]


def place(g, t):
    h, i, p, q, f, O, U = g; r = R + h; k, j = np.divmod(np.arange(p * q), q); Om = np.radians(O) + 2 * np.pi * k / p; u = np.radians(U) + 2 * np.pi * (j / q - f * k / (p * q)) + np.sqrt(MU / r**3) * t; i = np.radians(i)
    return r * np.stack([np.cos(Om)*np.cos(u)-np.sin(Om)*np.sin(u)*np.cos(i), np.sin(Om)*np.cos(u)+np.cos(Om)*np.sin(u)*np.cos(i), np.sin(u)*np.sin(i)], 1)


def largest_free(n, pairs):
    """Largest subset with no conflicting pair, exact per connected component."""
    _, lab = connected_components(coo_array((np.ones(len(pairs)), pairs.T), shape=(n, n)), directed=False); keep = np.ones(n, bool); E = defaultdict(list)
    for a, b in pairs: E[lab[a]].append((a, b))
    big = 0; gap = 0
    for e in E.values():
        v = sorted({x for p in e for x in p}); at = {x: i for i, x in enumerate(v)}; big = max(big, len(v)); m = len(e)
        if len(v) == 2: keep[v[1]] = False; continue
        A = coo_array((np.ones(2 * m), (np.repeat(np.arange(m), 2), [at[x] for p in e for x in p])), shape=(m, len(v))).tocsr()
        s = milp(-np.ones(len(v)), constraints=LinearConstraint(A, -np.inf, 1), integrality=np.ones(len(v)), bounds=Bounds(0, 1), options=dict(time_limit=120)); keep[v] = s.x > .5; gap += int(np.floor(-s.mip_dual_bound + 1e-6)) - int(round(-s.fun))
    assert not (keep[pairs[:, 0]] & keep[pairs[:, 1]]).any(); return keep, big, gap


def run(item):
    if item in ILL:
        g = groups(item); n = sum(x[2] * x[3] for x in g); out = dict(state="illustrative", grid="custom", groups=g, capacity=n, support=0)
        if item == "mean":
            P = [cKDTree(np.concatenate([place(x, t) for x in g])).query_pairs(20., output_type="ndarray") for t in (0., 1.)]; a = np.sort(np.concatenate(P), 1); pairs = np.unique(a, axis=0)
            keep, big, gap = largest_free(n, pairs); out |= dict(pairs_at_0=len(P[0]), pairs_at_1=len(P[1]), pairs_either=len(pairs), conflict_free=int(keep.sum()), conflict_free_upper=int(keep.sum()) + gap, largest_component=big)
        return out
    eq = item == "90eq"; inc = "90" if eq else item
    for ln in open(DATA / "references.txt"):
        a, b = ln.split(":") if ":" in ln else ("", "")
        if a.split()[:1] == [inc] and (">=1" in a) == eq:
            n, _, p, _, q, f = b.split(); f = int(f[2:]); return dict(state="feasible", reason=f"Largest one-family pattern with at least 1° spacing among those with up to {LIMIT.get(item, 360):,} planes and 360 positions per plane. A wider search may find a larger one.", grid="custom", groups=[[700., float(inc), int(p), int(q), f, 0., 0.]], capacity=int(n), support=0)
    raise FileNotFoundError(2, "lattice search still running", "references.txt entry " + item)
