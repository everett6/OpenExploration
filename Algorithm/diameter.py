"""Figure 7: largest corridor diameter (0.01 km steps) at which historical traffic alone still permits C7, per window and site list.
Usage: diameter.py [workers]. Writes Data/diameter.json. About 5 minutes."""
import json, os, sys, time
from multiprocessing import get_context
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np
from sgp4.api import SatrecArray
import engine as E, families as F, serve as V
from data import DATA, FR, JD, roster, site_array, tracks

LISTS, WINDOWS, NT = [30, 90, 180, 365, 0], [0, 5, 10, 15, 20, 25, 30, 60], 26291


def work(j):
    ids, cs = j; e, r, v = SatrecArray([TR[i][1] for i in ids]).sgp4(np.full(NT, JD), FR + np.arange(NT) * 10 / 86400); assert not e.any()
    return E.back(np.concatenate([r, v], 2), [TR[i][0] for i in ids], 10., site_array(), cs)


def passes(h, days, w):
    pos = np.full(35, -1); idx = roster(days); pos[idx] = range(len(idx)); h = h[pos[h["site"]] >= 0]; h["site"] = pos[h["site"]]
    rec = np.empty(len(h), V.REC); rec["id"] = -1; rec["path"] = 2 * h["site"] + h["dir"]; rec["lo"], rec["hi"] = h["lo"], h["hi"]
    return not any(len(V.broken(rec, p, F.HR)) for p in F.rule(len(idx), 7, float(w)))


if __name__ == "__main__":
    TR = tracks()[0]; lim = {(w, d): [1000, 5000] for w in WINDOWS for d in LISTS}; known = {}                # hundredths of a km: passes, fails
    while any(b - a > 1 for a, b in lim.values()):
        t = time.time(); first = not known
        ask = sorted({1000, 2000, 5000, *range(1250, 5000, 250)} if first else {a + (b - a) * k // 4 for a, b in lim.values() for k in (1, 2, 3)} - set(known) - {a for a, _ in lim.values()})
        with get_context("fork").Pool(int(sys.argv[1]) if len(sys.argv) > 1 else 12) as p: h = np.concatenate(p.map(work, [(range(i, min(i + 24, len(TR))), [d / 200 + .01 for d in ask]) for i in range(0, len(TR), 24)], 8))
        for i, d in enumerate(ask):
            x = h[h["ic"] == i]
            for (w, r), (a, b) in lim.items():
                if first and d in (1000, 2000, 5000): assert passes(x, r, w) == ("capacity" in json.loads((DATA / f"regional/D{d // 100}_r{r}_C7_w{w}.json").read_text())), (d, r, w)   # agrees with the 160 C7 cases
                if a < d < b:
                    if passes(x, r, w): lim[w, r][0] = d
                    else: lim[w, r][1] = d
            known[d] = 1
        print(len(ask), "diameters", len(h), "closures", round(time.time() - t), "s", flush=True)
    G = [[lim[w, r][0] / 100 for r in LISTS] for w in WINDOWS]; assert all(x <= y for A, B in zip(G[1:], G) for x, y in zip(A, B)) and all(A[4] == max(A) for A in G)
    (DATA / "diameter.json").write_text(json.dumps(dict(sites=[len(roster(r)) for r in LISTS], windows=WINDOWS, diameters=G))); print(*G, sep="\n")
