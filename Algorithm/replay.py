"""Independent replay of saved regional layouts: direct distances between a vehicle and every satellite, additions and existing objects (SGP4), at random start times inside promised windows.
No interval code decides anything here; it only suggests which site to fly from. Usage: replay.py SEED CASE [CASE ...]   e.g. replay.py 1 D10_r365_C7_w30"""
import json, sys
import numpy as np
from sgp4.api import SatrecArray
from patterns import R, RISE, SID
from data import DATA, FR, JD, SITES, site_array, tracks
from access import Case, spoiled, H
argv, sys.argv = sys.argv, sys.argv[:1]                                        # test_engine reads its own arguments
from test_engine import all_marks
sys.argv = argv
import families as F

rng = np.random.default_rng(int(sys.argv[1])); G, m, off, first = F.grid("regional"); keep_, _ = tracks(); all_ = [s for _, s in keep_]; sats = SatrecArray(all_); STEP = 20.0


def flight(site, dr, d, a):
    h = 155 + RISE * a if dr else 2005 - RISE * a; L = site[1] + site[2] + 2 * np.pi * (d + a) / SID; return (R + h)[:, None] * np.stack([np.cos(site[0]) * np.cos(L), np.cos(site[0]) * np.sin(L), np.full_like(a, np.sin(site[0]))], 1)


def pass_by(x0, x1):
    """Closest approach while the relative position moves from x0 to x1 (one second, so nearly straight)."""
    u = x1 - x0; k = np.clip(-(x0 * u).sum(-1) / (u * u).sum(-1), 0, 1); return np.sqrt(((x0 + k[..., None] * u)**2).sum(-1).min())


def closest(site, dr, d, pats, keep):
    """Smallest center distance on one flight: (existing objects, additions)."""
    lo = [np.inf, np.inf]; A = np.arange(0, 1850 / RISE + 1, STEP); V = flight(site, dr, d, A); P = lambda s, a: s.sgp4(np.full(len(a), JD), FR + (d + a) / 86400)
    for k in range(0, len(A), 20):
        e, x, _ = P(sats, A[k:k + 20]); y = x - V[None, k:k + 20]; q = np.where(e == 0, (y * y).sum(2), np.inf)
        for i, j in zip(*np.nonzero(q < (STEP / 2 * 16 + 30)**2)): a = np.clip(A[k + j] + np.arange(-STEP / 2, STEP / 2 + 1), 0, 1850 / RISE); a = np.unique(a); _, x1, _ = all_[i].sgp4_array(np.full(len(a), JD), FR + (d + a) / 86400); z = x1 - flight(site, dr, d, a); lo[0] = min(lo[0], pass_by(z[:-1], z[1:]))
    for g in pats:
        a0 = (m[g, 0] - 155) / RISE if dr else (2005 - m[g, 0]) / RISE; a = np.clip(a0 + np.arange(-26, 27.0), 0, 1850 / RISE); a = np.unique(a); V = flight(site, dr, d, a); k = keep[g]; old = None
        for v, t in zip(V, a):
            x = all_marks(m[g], d + t)[k] - v
            if old is not None: i = np.flatnonzero((x * x).sum(1) < 40000); lo[1] = min(lo[1], pass_by(old[i], x[i]) if len(i) else np.inf)
            old = x
    return lo


for name in sys.argv[2:]:
    r = json.loads((DATA / "regional" / f"{name}.json").read_text()); D, days, rule, w = (int(x.strip("DrCw")) for x in name.split("_")); c = Case(D, days, [g for g in r["layout"] if g >= 0]); lay = np.array(r["layout"]); gone = np.array(r["removed"], int)
    ok = np.asarray(first) > 262900; ok[gone] = False; pats = lay[lay >= 0]; keep = {g: ok[off[g]:off[g + 1]] for g in pats}; n = sum(int(k.sum()) for k in keep.values()); assert n == r["capacity"], (name, n)
    b = spoiled(c, c.pick(lay, gone), float(w)); site = site_array()[c.sites]; low = [np.inf, np.inf]; used = set(); inside = lambda u, t: len(u) and ((u[:, 0] <= t) & (u[:, 1] >= t)).any()
    for t in rng.uniform(0, H - w, 2):
        free = [[s for s in range(c.ns) if not inside(b[s][d], t)] for d in (0, 1)]
        if rule == 7: free = [[s for s in free[0] if s in free[1]]] * 2
        assert free[0] and free[1], (name, "request without a site", t)
        for dr in (0, 1):
            used.add(SITES[c.sites[free[dr][0]]][0])
            for d in (t + w * rng.random(),): low = np.minimum(low, closest(site[free[dr][0]], dr, d, pats, keep))
    lim = D / 2 + np.array([.01, 5.01]); assert (low > lim).all(), (name, low, lim)
    h = c.pick(lay, gone); h = h[h["hi"] - h["lo"] > .2]; x = h[rng.integers(len(h))]; bad = closest(site[x["site"]], int(x["dir"]), (max(x["lo"], 0) + min(x["hi"], H)) / 2, pats, keep)[1]; assert bad < lim[1] + .02, (name, "control flight should meet an addition", bad)
    print(f"ok {name} seed {sys.argv[1]}: {n} additions; closest existing object {low[0]:.2f} km (limit {lim[0]}), closest addition {f"{low[1]:.2f} km" if low[1] < 1e9 else "more than 200 km"} (limit {lim[1]}), sites used {sorted(used)}; blocked control flight {bad:.2f} km", flush=True)
