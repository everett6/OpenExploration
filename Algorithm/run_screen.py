"""Screen every candidate mark and site line against the historical tracks. Usage: run_screen.py [max_objects]
Writes Data/screen/: first_regional.npy, first_short.npy (first contact time per mark), ring.npy, background.npy, tracks.json"""
import json, os, sys, time
from multiprocessing import get_context
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
from sgp4.api import SatrecArray
from data import DATA, JD, FR, tracks, site_array, SITES
import engine as E

DT, NT = 10.0, 26291                      # 0 .. 262900 s
OUT = DATA / "screen"
RING = np.array([[500., 53., 1., 1440., 0.]])
GRIDS = {"regional": (*E.tables("regional"), 15.0), "short": (*E.tables("short"), 15.0), "ring": (RING, np.array([0, 1440], np.int64), 15.0)}
GRIDS["wide"] = (*GRIDS["regional"][:2], 15.0 + 1e-6)                          # the original sweep.py screens with two limits and needs the same answer
SHM = lambda g: f"/dev/shm/openexp_{g}.f8"
T = np.arange(NT) * DT / 86400


def work(ids):
    first = {g: np.memmap(SHM(g), float, "r+") for g in GRIDS}
    e, r, v = SatrecArray([TR[i][1] for i in ids]).sgp4(np.full(NT, JD), FR + T)
    bad = {TR[i][0]: [int(np.argmax(x != 0) * DT), int(x[np.argmax(x != 0)])] for i, x in zip(ids, e) if x.any()}
    good = ~e.any(1); X = np.concatenate([r[good], v[good]], 2); num = [TR[i][0] for i, g in zip(ids, good) if g]
    if not num: return bad, np.empty(0, E.HIT)
    for g, (m, off, lim) in GRIDS.items(): E.screen(X, DT, lim, m, off, first[g])
    return bad, E.catalog(X, num, [s[1:3] for s in SITES], site_array()[0, 2])


if __name__ == "__main__":
    TR, log = tracks(); full = len(sys.argv) < 2
    if not full: TR = TR[:: max(1, len(TR) // int(sys.argv[1]))]
    for g, (m, off, _) in GRIDS.items(): np.full(off[-1], np.inf).tofile(SHM(g))
    t0 = time.time(); bad = {}; hits = []
    with get_context("fork").Pool(24) as pool:
        for n, (b, h) in enumerate(pool.imap_unordered(work, [range(i, min(i + 24, len(TR))) for i in range(0, len(TR), 24)])):
            bad |= b; hits.append(h)
            if n % 100 == 0: print(n * 24, "tracks", round(time.time() - t0), "s", flush=True)
    hits = np.concatenate(hits); print("done", round(time.time() - t0), "s; tracks", len(TR), "failed", bad, "background intervals", len(hits))
    if full:
        OUT.mkdir(exist_ok=True); a, b = np.fromfile(SHM("regional")), np.fromfile(SHM("wide"))
        assert ((a > 262900) == (b > 262900)).all(), "the two screen limits disagree"
        from capacity import best, m, off, LEVEL                               # shorter support times: one satellite passes within 1 mm of the limit, no capacity may depend on it
        assert all((best(a, off, LEVEL, s)[0] == best(b, off, LEVEL, s)[0]).all() for s in range(10800, 259201, 3600)), "a capacity depends on the screen limit"
        for g in ("regional", "short", "ring"): np.save(OUT / f"first_{g}.npy", np.fromfile(SHM(g)))
        np.save(OUT / "background.npy", hits)
        json.dump({"used": len(TR) - len(bad), "failed": bad, "rejected": log}, open(OUT / "tracks.json", "w"))
    for g in GRIDS: os.remove(SHM(g))
