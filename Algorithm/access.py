"""Access rules on a chosen layout (page 09). Closed blocked-start intervals; dir 0 inward, 1 outward."""
import numpy as np
from data import DATA, roster
from capacity import S, m, off, LEVEL

H, DAY = 259200.0, 86400.0
DS = [5, 10, 20, 50]


def load(name, ic, pos, use=None):
    """Records at one diameter for the listed sites (renumbered), optionally only of some patterns; read in chunks to save memory."""
    f = np.load(S / name, mmap_mode="r"); out = []
    for i in range(0, len(f), 2_000_000):
        h = f[i:i + 2_000_000]; k = (h["ic"] == ic) & (pos[h["site"]] >= 0)
        if use is not None: k &= use[np.searchsorted(off, h["id"], "right") - 1]
        h = h[k]; h["site"] = pos[h["site"]]; out.append(h)
    return np.concatenate(out)


class Case:
    """Background and mark intervals for one diameter and site list."""
    def __init__(self, D, days, extra=None):
        """extra: load only the best pattern per level plus these patterns (saves about 3 GB at 20 km); None loads all."""
        ic = DS.index(D); self.sites = np.array(roster(days)); pos = np.full(35, -1); pos[self.sites] = range(len(self.sites)); self.ns = len(self.sites)
        self.n = np.bincount(np.searchsorted(off, np.flatnonzero(np.load(S / "first_regional.npy", mmap_mode="r") > 262900), "right") - 1, minlength=len(m))
        self.top = np.zeros(75, int); np.maximum.at(self.top, LEVEL, self.n); self.c1 = int(self.top.sum())
        self.first = np.array([next((g for g in np.flatnonzero(LEVEL == l) if self.n[g] == self.top[l] > 0), -1) for l in range(75)])
        use = np.full(len(m), extra is None); use[self.first[self.first >= 0]] = True; use[list(extra or ())] = True
        self.bg, self.mk = load("background.npy", ic, pos), load("marks.npy", ic, pos, use); self.pat = np.searchsorted(off, self.mk["id"], "right") - 1

    def pick(self, layout, removed=()):
        """Hits of the marks kept by a layout (pattern index per level, -1 empty)."""
        use = np.zeros(len(m) + 1, bool); use[layout[layout >= 0]] = True
        h = self.mk[use[self.pat]]
        return h[~np.isin(h["id"], removed)] if len(removed) else h


def grow(h, w):
    """Request times spoiled by each closure, clipped to [0, H-w]."""
    lo, hi = np.maximum(h["lo"] - w, 0), np.minimum(h["hi"], H - w); return lo, hi, lo <= hi


def toucher(lo, hi, ok):
    """Function (a, b) -> rows whose closed interval meets [a, b], without scanning all rows."""
    k = np.flatnonzero(ok); k = k[np.argsort(lo[k], kind="stable")]; s = lo[k]; reach = np.maximum.accumulate(hi[k]) if len(k) else s
    def touch(a, b): x = k[np.searchsorted(reach, a, "left"):np.searchsorted(s, b, "right")]; return x[hi[x] >= a]
    return touch


def union(lo, hi):
    """Merge closed intervals, touching ones included."""
    if not len(lo): return np.empty((0, 2))
    o = np.argsort(lo); lo, hi = lo[o], np.maximum.accumulate(hi[o]); new = np.r_[True, lo[1:] > hi[:-1]]
    return np.c_[lo[new], hi[np.r_[np.flatnonzero(new)[1:] - 1, len(hi) - 1]]]


def common(sets):
    """Intersection of several unions of closed intervals."""
    k = len(sets)
    if any(len(s) == 0 for s in sets): return np.empty((0, 2))
    t = np.concatenate([s.T.ravel() for s in sets]); d = np.concatenate([np.r_[np.ones(len(s)), -np.ones(len(s))] for s in sets])
    o = np.lexsort((-d, t)); c = np.cumsum(d[o]); i = np.flatnonzero(c == k); i = i[d[o][i] > 0]; return np.c_[t[o][i], t[o][i + 1]]


def spoiled(case, hits, w):
    """[site][dir] union of spoiled request times, historical objects included."""
    a = np.concatenate([case.bg, hits]); lo, hi, ok = grow(a, w)
    return [[union(lo[k], hi[k]) for d in (0, 1) for k in [ok & (a["site"] == s) & (a["dir"] == d)]] for s in range(case.ns)]


def failures(case, hits, rule, w):
    """Failed request times of C6 or C7, and site/direction pairs breaking the daily rule C5."""
    b = spoiled(case, hits, w)
    if rule == 7: bad = common([union(*np.concatenate(x).T) for x in b])
    else: bad = np.concatenate([common([x[d] for x in b]) for d in (0, 1)])
    day = [(s, d, r) for s, x in enumerate(spoiled(case, hits, 30.0)) for d in (0, 1) for r in x[d] if r[1] - r[0] >= DAY - 30]
    return bad, day


if __name__ == "__main__":
    for D in DS:
        c = Case(D, 365); none = c.mk[:0]; full = c.pick(c.first)
        for name, h in (("history only", none), ("best C1 layout", full)):
            out = []
            for rule, w in ((6, 0.), (6, 30.), (7, 30.)):
                bad, day = failures(c, h, rule, w); out.append(f"C{rule} w={w:.0f}: {len(bad)} gaps {np.ptp(bad, 1).sum() if len(bad) else 0:.1f}s")
            print(f"D={D} {name}: C1={c.c1}", "; ".join(out), "; daily breaks:", [(int(c.sites[s]), d) for s, d, _ in day], flush=True)
