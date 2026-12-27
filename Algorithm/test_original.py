"""The original programs on 60 tiny random problems (6 marks at 3 heights, 1 or 2 sites) against trying every set of omissions. About 20 seconds."""
import itertools, multiprocessing, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
import families as F, regional as G, serve as V

rng = np.random.default_rng(int(sys.argv[1]) if len(sys.argv) > 1 else 1); T = Path(tempfile.mkdtemp()); N = 6; layer = [0, 0, 0, 1, 1, 2]; H = 259200 * 10**6; seen = set(); tight = [0, 0]
for p in ("search", "ranked"): subprocess.run(["g++", "-std=c++20", "-O1", f"-DPOPULATION={N}", G.SRC / f"{p}.cpp", "-o", T / p], check=True)
G.WORK = T; (T / "rank0/inputs").mkdir(parents=True); I = T / "rank0/inputs"; (I / "points.txt").write_text("".join(f"p{i}\n" for i in range(35))); (I / "reference_omission.txt").write_text("1")
G.roster = lambda r: list(range(r))                                            # "roster" is simply the number of sites here
def alone(f, j):                                                               # a fresh process each time, as in regional.py: HiGHS keeps its first thread setting
    with multiprocessing.get_context("fork").Pool(1) as p: return p.apply(f, (j,))


for trial in range(60):
    ns = 1 + trial % 2; price = [int(x) for x in rng.integers(1, 4, 3)]; (I / "levels.txt").write_text(" ".join(map(str, price + [0] * 72)) + "\n" + " ".join(map(str, layer)))
    k = int(rng.integers(8, 26)); rec = np.zeros(k, V.REC); rec["id"] = np.where(np.arange(k) < 2, -1, rng.integers(1, N + 1, k)); rec["path"] = rng.integers(0, 2 * ns, k); long = rng.random() < .5
    lo = np.sort(rng.integers(0, H, k)); lo = rng.permutation(lo); hi = np.minimum(lo + rng.integers(0, (10**11 if long else 4 * 10**10), k), H); lo[2:5] = lo[5]; rec["lo"], rec["hi"] = np.minimum(lo, hi), hi   # some share an exact start
    rec["hi"][:2] = np.minimum(rec["lo"][:2] + 10**9, H); w = ["in", "out"]
    for f, bg in (("cat", True), ("add", False)): (T / f).write_text(("" if bg else "id,") + "site_id,direction,start_us,stop_us\n" + "".join(("" if bg else f"{x['id']},") + f"p{x['path'] // 2},{w[x['path'] % 2]},{int(x['lo'])},{int(x['hi'])}\n" for x in rec if (x["id"] < 0) == bg))
    cs = [(10, ns, q, 0 if q < 6 else int(v)) for q in range(2, 8) for v in ((0, 30) if q > 5 else (0,))]; (T / "tasks").write_text("".join(f"{G.stem(c)} {ns} {G.MODES[c[2]]} {c[3]}\n" for c in cs))
    run = lambda *a: {ln.split(",")[0]: ln.split(",") for ln in subprocess.run([str(x) for x in a], check=True, capture_output=True, text=True).stdout.splitlines()[1:]}
    got = [run(T / "search", T / "rank0", T / "cat", T / "add", T / "tasks", T, side, s, r) for side in ("inner", "outer") for s, r in ((trial % 3, 0), (trial % 3, 1))]
    for c in cs:
        fits = lambda gone: not any(len(V.broken(rec[~np.isin(rec["id"], gone)], p, H)) for p in G.promises(c))
        free = [g for n in range(N + 1) for g in itertools.combinations(range(1, N + 1), n) if fits(g)]; ok = got[0][G.stem(c)][2] == "1"; assert ok == bool(free), (trial, c); seen.add((c[2], ok))
        if not ok: continue
        # a height can also be emptied or changed for its price: that caps what its marks can cost
        best = min(sum(min(price[l], sum(layer[i - 1] == l for i in g)) for l in range(3)) for g in free); most = len(free[0]); a, b = max(int(x[G.stem(c)][5]) for x in got[:2]), min(int(x[G.stem(c)][5]) for x in got[2:])
        assert a <= best <= most <= b, (trial, c, a, best, most, b); gone = np.loadtxt(T / f"{G.stem(c)}.txt", int, ndmin=1) if int(got[3][G.stem(c)][5]) else []; assert fits(gone); tight[0] += b == most; tight[1] += 1
        if c[2] > 3:
            fs = [T / f"rows{d}" for d in ((2,) if c[2] == 7 else (0, 1))]; subprocess.run([T / "ranked", T / "rank0", T / "cat", T / "add"], input="".join(f"{ns} {d} {c[3]} {f}\n" for d, f in zip((2,) if c[2] == 7 else (0, 1), fs)), text=True, check=True, capture_output=True)
            G.LAY = None, np.array([3, 2, 1] + [0] * 72), price + [0] * 72, {}; low = alone(G.limit, (c, 0, fs, 20)); assert low[2] <= best and low[3] in ("charges", "no rows"), "limit"; assert low[2] <= best, (trial, c, low, best)
            if c[2] == 4 and low[3] == "charges": out = T / "seed"; out.unlink(missing_ok=True); n = alone(G.design, (c, 0, fs, 20, out))[2]; assert isinstance(n, int), (n, [open(f).read() for f in fs]); assert n >= most and fits(np.loadtxt(out, int, ndmin=1)), (n, most)
assert {(q, x) for q in (4, 5, 7) for x in (True, False)} <= seen, seen; print("original search, rows, limits and row solver agree with enumeration;", tight[0], "of", tight[1], "designs were the minimum")
