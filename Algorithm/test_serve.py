"""serve.py against full enumeration on small random problems. Run: test_serve.py SEED"""
import sys
from itertools import product
import numpy as np
from serve import REC, broken, solve, best_open

rng = np.random.default_rng(int(sys.argv[1])); H = 60.0; done = 0; bad_state = 0
for trial in range(60):
    npat = 3; per = 4; level = np.array([0, 0, 1]); ids = np.arange(npat * per); owner_of = ids // per; elig = rng.random(len(ids)) < .85
    n = np.bincount(owner_of[elig], minlength=npat); top = np.array([n[:2].max(), n[2]]); fixed = np.array([int(np.argmax(n[:2])), 2]); fixed[top == 0] = -1
    def rand(k, who): r = np.empty(k, REC); r["id"] = who; r["path"] = rng.integers(0, 4, k); r["lo"] = rng.uniform(-3, 58, k); r["hi"] = r["lo"] + rng.uniform(.5, 9, k); r["lo"] = np.maximum(r["lo"], 0); r["hi"] = np.minimum(r["hi"], H); return r
    bg = rand(3, -1); mk = rand(34, rng.choice(ids[elig], 34)); own = owner_of[mk["id"]]; w = float(rng.choice([0, 4, 8]))
    P = [[([(0, 1), (2, 3)], w, 0.)], [([(0,), (2,)], w, 0.), ([(1,), (3,)], w, 0.)], [([(0,), (1,), (2,), (3,)], w, 0.), ([(1,)], 3., 20.)], [([(0, 1), (2, 3)], w, 6.)]][trial % 4]
    best = None
    for lay in product((0, 1), (2,)):
        cand = [i for i in ids[elig] if owner_of[i] in lay and i in mk["id"]]; free = sum(n[list(lay)]) - len(cand)
        for keep in product((0, 1), repeat=len(cand)):
            v = free + sum(keep)
            if best is not None and v <= best: continue
            ks = [i for i, k in zip(cand, keep) if k]
            if not any(len(broken(np.concatenate([bg, mk[np.isin(mk["id"], ks)]]), p, H)) for p in P): best = v
    r = solve(bg, mk, own, n, level, top, fixed, P, H, 60, budget=99, nopt=10**6)
    if best is None: assert r["state"] == "infeasible", r
    else: assert r["loss"] == top.sum() - best and r["state"] == "exact", (trial, r, top.sum() - best); done += 1
    q = best_open(bg, mk, own, n, level, (0, 1), w, H)                         # one opening: check against a fine scan of starts
    scan = np.inf
    for s in np.arange(.0005, H - w, .01):
        k = (mk["path"] < 2) & (mk["lo"] - w <= s) & (mk["hi"] >= s); b = (bg["path"] < 2) & (bg["lo"] - w <= s) & (bg["hi"] >= s)
        if not b.any(): h = np.bincount(owner_of[np.unique(mk["id"][k])], minlength=3); scan = min(scan, top.sum() - max(n[0] - h[0], n[1] - h[1]) - n[2] + h[2])
    assert (q is None and np.isinf(scan)) or q["loss"] <= scan and (scan - q["loss"] == 0 or q["room"] < .02), (q, scan)
print("solver and one-opening search match enumeration; solvable cases:", done)
