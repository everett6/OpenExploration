"""C1 capacities from the screen, then site-line intervals for every eligible mark. Writes Data/screen/marks.npy"""
import json
from multiprocessing import get_context
import numpy as np
from data import DATA, site_array
from patterns import menu
import engine as E

S = DATA / "screen"
LATE = [9460, 9470, 10900, 10940, 10950, 14500, 25300, 46900, 75700, 76620, 86390, 90100, 176500, 259190, 262900]
m, off = E.tables("regional"); LEVEL = np.array([x[0] for x in menu("regional")])


def best(first, off, level, support):
    """C1 maximum: largest eligible pattern per independent level."""
    n = np.add.reduceat(first > support, off[:-1]); b = np.zeros(75, int); np.maximum.at(b, level, n)
    return b, n


def work(g):
    ok = FIRST[off[g]:off[g + 1]] > 262900
    return E.marks(m[g], off[g], ok, site_array()) if ok.any() else np.empty(0, E.HIT)


if __name__ == "__main__":
    FIRST = np.load(S / "first_regional.npy")
    b, n = best(FIRST, off, LEVEL, 262900)
    print("C1 regional:", b.sum(), "occupied levels:", (b > 0).sum(), "eligible over all patterns:", n.sum())
    curve = [(s, int(best(FIRST, off, LEVEL, s)[0].sum())) for s in sorted(set(range(10800, 259201, 3600)) | set(LATE))]
    print("duration curve:", len(curve), "points; first", curve[0], "last", curve[-2:])
    fs = np.load(S / "first_short.npy"); ms, os_ = E.tables("short"); ls = np.array([x[0] for x in menu("short")])
    short = [(s, int(best(fs, os_, ls, s)[0].sum())) for s in (8780, 10800, 21600, 43200, 86400, 172800, 259200)]
    print("short grid spacing:", short)
    ring = np.load(S / "first_ring.npy"); print("ring marks clear to 5780 s (continuous):", int((ring > 5780).sum()))
    json.dump({"c1": int(b.sum()), "levels": b.tolist(), "curve": curve, "short": short}, open(S / "c1.json", "w"))
    with get_context("fork").Pool(24) as p: h = np.concatenate(p.map(work, range(len(m)), chunksize=4))
    np.save(S / "marks.npy", h); print("site-line intervals:", len(h))
