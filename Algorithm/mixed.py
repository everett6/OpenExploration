"""Mixed layouts (page 13): at each short-grid height 7b low (0-30 deg), 2b high (75-105, not 90) and b polar marks, more than 20 km apart
for a full revolution. The original candidate pool is not available: this pool is the wide menu's five largest low and high patterns per
height plus the equatorial ring, filled greedily. Results are valid layouts for this pool, not optima."""
import numpy as np
import families as F, serve as V
from patterns import R
from data import DATA


def quat(i, p, q, f, kind=np.float32):
    k, j = np.divmod(np.arange(p * q), q); O, u, i = np.pi * k / p, np.pi * (j / q - f * k / (p * q)), np.radians(i) / 2
    return np.stack([np.cos(i) * np.cos(O + u), np.sin(i) * np.cos(O - u), np.sin(i) * np.sin(O - u), np.cos(i) * np.sin(O + u)], 1).astype(kind)


def close(A, B, r, lim=10.02):
    """Full-cycle chord 2r|z part of A^-1 B| <= 20 km (the search uses 20.04, the final check 20.001 in double precision)."""
    return np.abs(A @ (B @ np.array([[0, 0, 0, -1], [0, 0, 1, 0], [0, -1, 0, 0], [1, 0, 0, 0]], A.dtype)).T) <= lim / r


def arcs(i, u, r):
    """Is some satellite at 25 degrees elevation or more over each pole at every moment of a revolution?"""
    z = np.linspace(R / r, 1, 200001); z0 = z[np.argmax(z - R / r >= np.tan(np.radians(25)) * np.sqrt(1 - z * z))]
    for pole in (np.pi / 2, -np.pi / 2):
        s = np.sin(np.radians(i)); ok = s > z0; h = np.arccos(z0 / s[ok]); c = (pole - u[ok]) % (2 * np.pi); a = np.r_[c - h, c - h + 2 * np.pi, c - h - 2 * np.pi]; b = np.r_[c + h, c + h + 2 * np.pi, c + h - 2 * np.pi]; m = V.union(a, b)
        if not ((m[:, 0] <= 0) & (m[:, 1] >= 2 * np.pi)).any(): return False
    return True


def level(job):
    l, polar_view, start = job; lv, m, off, _ = F.grid("wide"); clear = np.unpackbits(np.load(F.S / "wide_clear.npy"), count=off[-1]).astype(bool); n = F.counts("wide", F.TS)[0]
    ic = np.load(F.S / "wide_mk.npy", mmap_mode="r"); g0, g1 = np.searchsorted(lv, [l, l + 1]); a, b = np.searchsorted(ic["id"], [off[g0], off[g1]]); h = ic[a:b]; h = h[(h["ic"] == 0) & (h["dir"] == 0) & (h["lo"] <= start + .01) & (h["hi"] >= start - .01)]; clear[h["id"]] = False
    r = R + m[g0, 0]; gs = np.arange(g0, g1); t = m[gs, 1]; pick = lambda k: gs[k][np.argsort(-n[gs[k]], kind="stable")[:5]]; pol = gs[t == 90][0]; best = None
    mk = lambda g: np.flatnonzero(clear[off[g]:off[g + 1]]); Q = lambda g: quat(*m[g, 1:].astype(float)[[0]], *map(int, m[g, 2:]))[mk(g)]
    ph = lambda g, x: 2 * np.pi * ((x % int(m[g, 3])) / m[g, 3] - m[g, 4] * (x // int(m[g, 3])) / (m[g, 2] * m[g, 3]))
    P = Q(pol)
    for lo in np.r_[pick((t > 0) & (t <= 30)), gs[t == 0]]:
        L = Q(lo); LP = close(L, P, r)
        for hi in pick((t >= 75) & (t <= 105) & (t != 90)):
            Hh = Q(hi); LH = close(L, Hh, r); HP = close(Hh, P, r); A = [LP, LH]; cnt = [x.sum(0).astype(np.int64) for x in A]; free = [np.ones(P.shape[0], bool), np.ones(Hh.shape[0], bool)]; low = np.ones(len(L), bool); got = [[], []]; mark = None
            seeds = [np.flatnonzero((ph(pol, mk(pol)) % (2 * np.pi) // (np.pi / 20)).astype(int) == s) for s in range(40)] if polar_view else []
            while True:
                b = min(len(got[0]), len(got[1]) // 2)
                if b and 7 * b <= low.sum() and len(got[0]) == b and len(got[1]) == 2 * b: mark = (b, [list(x) for x in got], low.copy())
                k = 0 if len(got[1]) >= 2 * len(got[0]) else 1; c = np.where(free[k], cnt[k], 10**9)
                if k == 0 and len(got[0]) < len(seeds) and len(seeds[len(got[0])]): s = seeds[len(got[0])]; x = s[np.argmin(c[s])]
                else: x = int(np.argmin(c))
                if c[x] >= 10**9: break
                got[k].append(int(x)); free[k][x] = False; dead = np.flatnonzero(low & A[k][:, x]); low[dead] = False; free[1 - k] &= ~(HP[:, x] if k == 0 else HP[x])
                for w in (0, 1): cnt[w] -= A[w][dead].sum(0)
                if 7 * len(got[0]) > low.sum() + 7: break
            if mark and (best is None or mark[0] > best[0]):
                b, g, w = mark; sel = [(lo, mk(lo)[np.flatnonzero(w)[:7 * b]], "low"), (hi, mk(hi)[sorted(g[1])], "high"), (pol, mk(pol)[sorted(g[0])], "polar")]
                qs = [quat(m[y, 1], *map(int, m[y, 2:]), np.float64)[x] for y, x, _ in sel]; assert not any(close(qs[i], qs[j], r, 10.0005).any() for i in range(3) for j in range(i))
                see = arcs(np.concatenate([np.full(len(x), m[y, 1]) for y, x, _ in sel]), np.concatenate([ph(y, x) for y, x, _ in sel]), r)
                if see or not polar_view: best = (b, sel, see)
    return l, best


def run(polar_view, limit):
    import json; start = json.loads((F.OUT / "incl_2.json").read_text())["start"]; m = F.grid("wide")[1]; groups, masks, fail, see = [], [], [], 0
    for l, best in map(level, [(l, polar_view, start) for l in range(75)]):
        if best is None: fail.append(l); continue
        see += best[2]
        for g, x, name in best[1]: groups.append([*m[g].tolist(), 0., 0., name]); k = np.zeros(int(m[g, 2] * m[g, 3]), np.uint8); k[x] = 1; masks.append(np.packbits(k, bitorder="little"))
    f = F.OUT / f"incl_{7 if polar_view else 6}.npz"; np.savez_compressed(f, *masks); n = sum(int(np.unpackbits(x).sum()) for x in masks)
    return dict(state="feasible", grid="custom", support=F.TS, groups=groups, masks=f.name, capacity=n, start=start, empty_heights=fail, heights_seen_at_both_poles=see, note="Candidate pool reconstructed; valid layout, optimality not claimed.")


if __name__ == "__main__":                                                     # distance formula against simulated motion
    rng = np.random.default_rng(1); r = 7000.; t = np.linspace(0, 2 * np.pi, 20001)
    def xyz(i, O, u): i = np.radians(i); return np.stack([np.cos(O)*np.cos(u)-np.sin(O)*np.sin(u)*np.cos(i), np.sin(O)*np.cos(u)+np.cos(O)*np.sin(u)*np.cos(i), np.sin(u)*np.sin(i)], -1)
    T = np.array([[0, 0, 0, -1], [0, 0, 1, 0], [0, -1, 0, 0], [1, 0, 0, 0]])
    for _ in range(300):
        a, b = (23., 40, 9, 11), (float(rng.choice([77, 90, 101])), 30, 12, 7); x, y = rng.integers(360, size=2); el = lambda g, x: (g[0], 2*np.pi*(x//g[2])/g[1], 2*np.pi*(x % g[2]/g[2]-g[3]*(x//g[2])/(g[1]*g[2])))
        A, B = el(a, x), el(b, y); d = np.sqrt(((xyz(A[0], A[1], A[2]+t)-xyz(B[0], B[1], B[2]+t))**2).sum(1)).min() * r; q = 2 * r * abs(quat(*a)[x] @ T.T @ quat(*b)[y]); assert abs(d - q) < 3, (d, q)
    print("full-cycle distance formula ok")
