"""Short studies (pages 11-12): screen the wide inclination menu to 8,780 s, find traffic on the +x line and on the ring's three slanted paths.
Needs Data/wide/*.txt (wide.cpp). Writes Data/screen/: wide_menu.npy, wide_clear.npy, axis_bg.npy, axis_mk.npy, wide_mk.npy, ring.npz"""
import os, sys, time
from multiprocessing import get_context
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
from sgp4.api import SatrecArray
from data import DATA, JD, FR, tracks
from patterns import R, MU, RISE, ROWS, height
import engine as E

S = DATA / "screen"; NT = 879; T = np.arange(NT) * 10.0; X0 = np.zeros((1, 3))
CB, CM = [2.51, 5.01, 10.01, 25.01], [7.51, 10.01, 15.01, 30.01]
SHM = "/dev/shm/openexp_wide.f8"


def wide_menu():
    """Rows (h, tilt, p, q, f) and level for every tilt and height, controls 22 and 37 added, sorted by height."""
    out = set()
    for l in range(75):
        q = int(np.pi / np.arcsin(10 / (R + height("short", l)))); out |= {(l, i, 1, q, 0) for i in (0., 90., 180.)}
        out |= {(l, float(ROWS[r, 0]), *map(int, ROWS[r, 1:4])) for r in (21, 36)}
    for i in [float(x) for x in range(1, 90)] + [82.8, 82.3, 80.6]:
        for ln in open(DATA / f"wide/{i:g}.txt"):
            l, p, q, f = map(int, ln.split()[:4])
            if i == int(i): out.add((l, i, p, q, f))
            out.add((l, round(180 - i, 1), p, q, -f % p))
    out = sorted(out); return np.array([x[0] for x in out]), np.array([(height("short", x[0]), *x[1:]) for x in out], float)


# ring paths (page 11): anchor, heading (deg), transverse speed (km/s)
PATHS = [(72, 18, 7.1), (145, -55, 7.4), (253.37, 122, 6.9)]; R0 = R + 500


def path(k, a):
    al, be, v = np.radians(PATHS[k][0]), np.radians(PATHS[k][1]), PATHS[k][2]; c, s = np.cos(np.radians(53)), np.sin(np.radians(53)); rot = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    P = rot @ [np.cos(al), np.sin(al), 0]; Q = rot @ [-np.sin(al) * np.cos(be), np.cos(al) * np.cos(be), np.sin(be)]; s = np.asarray(a) - 10
    return (R0 + RISE * s)[..., None] * (np.cos(s * v / R0)[..., None] * P + np.sin(s * v / R0)[..., None] * Q)


def ring_marks():
    """Blocked departures of the 1,440 ring marks on each path: exact angle test on a 0.1 ms age grid."""
    a = np.linspace(0, 20, 200001); n = np.sqrt(MU / R0**3); out = []; c, s = np.cos(np.radians(53)), np.sin(np.radians(53))
    for k in range(3):
        V = path(k, a); x, y = V[:, 0], c * V[:, 1] + s * V[:, 2]; rho = np.hypot(x, y); K = (R0**2 + (V * V).sum(1) - 7.51**2) / (2 * R0 * rho); ok = K <= 1
        psi = np.unwrap(np.arctan2(y, x))[ok]; D = np.arccos(K[ok]); lo, hi = ((psi - D) / n - a[ok]).min(), ((psi + D) / n - a[ok]).max()
        for j in range(1440):
            for turn in range(-2, 3):
                l, h = np.array([lo, hi]) - np.radians(j / 4) / n + turn * 2 * np.pi / n
                if h >= 0 and l < 5760: out.append((j, k, 0, 0, max(l, 0), min(h, 5760)))
    return np.array(out, E.HIT)


def ring_traffic(X, ids):
    """Blocked departures from catalogued objects near each path (limit 2.51 km)."""
    out = []; a = np.linspace(0, 20, 401); mid = np.sqrt((X[..., :3]**2).sum(2))
    for k in range(3):
        V = path(k, a); c0 = V[200]; near = (np.sqrt(((X[..., :3] - c0)**2).sum(2)) < 75 + 90 + 5) & (T <= 5790)
        for o, s in zip(*np.nonzero(near[:, :-1] | near[:, 1:])):
            A, B = X[o, s], X[o, s + 1]; u = np.linspace(0, 1, 1001)[:, None]
            Y = (2*u**3-3*u*u+1)*A[:3]+(u**3-2*u*u+u)*10*A[3:]+(3*u*u-2*u**3)*B[:3]+(u**3-u*u)*10*B[3:]; t = (s + u[:, 0]) * 10
            d2 = ((Y[:, None] - V[None])**2).sum(2); i = np.clip(d2.argmin(1), 1, 399); w = (V[i + 1] - V[i - 1]) / .1; sp2 = (w * w).sum(1)
            da = np.clip(((Y - V[i]) * w).sum(1) / sp2, -a[i], 20 - a[i]); e = Y - V[i] - da[:, None] * w; q = 2.51**2 - (e * e).sum(1); ok = q >= 0
            if ok.any():
                h = np.sqrt(q[ok] / sp2[ok]); lo = (t[ok] - np.minimum(a[i[ok]] + da[ok] + h, 20)).min(); hi = (t[ok] - np.maximum(a[i[ok]] + da[ok] - h, 0)).max()
                if hi >= 0 and lo < 5760: out.append((ids[o], k, 0, 0, max(lo, 0), min(hi, 5760)))
    return np.array(out, E.HIT)


def track_work(ix):
    e, r, v = SatrecArray([TR[i][1] for i in ix]).sgp4(np.full(NT, JD), FR + T / 86400); X = np.concatenate([r, v], 2)[~e.any(1)]; ids = [TR[i][0] for i, b in zip(ix, e.any(1)) if not b]
    first = np.memmap(SHM, float, "r+"); a, b = PART; E.screen(X, 10., 15., M[a:b], OFF[a:b + 1] - OFF[a], first)
    if a: return None
    u = np.radians(np.arange(1440) / 4); n = np.sqrt(MU / R0**3); knot = np.zeros(1440, bool); c, s = np.cos(np.radians(53)), np.sin(np.radians(53))
    for i in range(579):                                                        # ring stage 2: 10 s knots only, equality accepted
        q = u + n * T[i]; P = R0 * np.stack([np.cos(q), np.sin(q) * c, np.sin(q) * s], 1); Y = X[:, i, :3]; Y = Y[abs(np.sqrt((Y * Y).sum(1)) - R0) < 15]
        if len(Y): knot |= (((P[:, None] - Y[None])**2).sum(2) < 225).any(1)
    return E.back(X, ids, 10., X0, CB), ring_traffic(X, ids), knot


def mark_work(j):
    name, g = j; m, off, clear = SETS[name]; ok = clear[off[g]:off[g + 1]]; return E.fixed(m[g], off[g], ok, X0, CM) if ok.any() else np.empty(0, E.HIT)


if __name__ == "__main__":
    t0 = time.time(); TR, _ = tracks(); LV, M = wide_menu(); OFF = np.r_[0, np.cumsum(M[:, 2] * M[:, 3])].astype(np.int64)
    print("wide level-pattern choices", len(M), "(page 12 expects 13,926); marks", OFF[-1], flush=True); assert len(M) == 13926
    E.clock(5760, 1510 / RISE, 495, 0); clear = np.zeros(OFF[-1], bool); jobs = [range(i, min(i + 24, len(TR))) for i in range(0, len(TR), 24)]; cuts = np.searchsorted(LV, range(0, 76, 15)); got = []
    for PART in zip(cuts[:-1], cuts[1:]):                                        # five batches of heights keep memory near 0.5 GB
        a, b = OFF[PART[0]], OFF[PART[1]]; np.full(b - a, np.inf).tofile(SHM)
        with get_context("fork").Pool(int(sys.argv[1])) as p: got += [x for x in p.imap_unordered(track_work, jobs) if x]
        clear[a:b] = np.fromfile(SHM) > 8780; print("heights", PART, round(time.time() - t0), "s", flush=True)
    os.remove(SHM); np.savez(S / "wide_menu.npz", level=LV, m=M, off=OFF); np.save(S / "wide_clear.npy", np.packbits(clear))
    np.save(S / "axis_bg.npy", np.concatenate([x[0] for x in got]))
    np.savez(S / "ring.npz", bg=np.concatenate([x[1] for x in got]), knot=~np.any([x[2] for x in got], 0), mk=ring_marks())
    ms, os_ = E.tables("short"); SETS = {"axis": (ms, os_, np.load(S / "first_short.npy") > 8780), "wide": (M, OFF, clear)}
    for name in SETS:
        with get_context("fork").Pool(int(sys.argv[1])) as p: h = np.concatenate(p.map(mark_work, [(name, g) for g in range(len(SETS[name][0]))], chunksize=8))
        np.save(S / f"{name}_mk.npy", h); print(name, "line contacts", len(h), round(time.time() - t0), "s", flush=True)
