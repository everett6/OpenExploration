"""All 420 regional cases with the original method (page 09): the original search on proven contact calendars, the original integer
row solver, exact integer limits, and the original rules for carrying results between cases. Finished steps are kept, so it can be stopped and resumed.
Usage: regional.py run WORKERS | regional.py table. Work files go to Data/regional_work/, one JSON per case to Data/regional/."""
import json, subprocess, sys, time
from array import array
from collections import defaultdict
from contextlib import nullcontext
from itertools import islice
from multiprocessing import get_context
from pathlib import Path
import numpy as np
import highspy
from scipy.sparse import coo_array
from data import DATA, SITES, roster
from access import load
import families as F, serve as V
sys.path.insert(0, str(Path(__file__).parent / "original"))
import exact as X

OUT, WORK, OLD = DATA / "regional", DATA / "regional_work", DATA / "earlier"; SRC = Path(__file__).parent / "original"
ROSTERS = [0, 365, 180, 90, 30]; WIDTHS = [0, 5, 10, 15, 20, 25, 30, 60]; DS = [5, 10, 20, 50]; STEPS = [(k, s) for k in range(3) for s in (0, 1)]
MODES = {2: "once", 3: "rolling", 4: "immediate", 5: "point", 6: "separate", 7: "joint"}
CASES = [(D, r, k, w) for D in DS for r in ROSTERS for k, w in [(1, 0), (2, 30), (3, 30), (4, 0), (5, 0)] + [(k, w) for k in (6, 7) for w in WIDTHS]]
stem = lambda c: "D{}_r{}_C{}_w{}".format(*c)
name = lambda c: OUT / f"{stem(c)}.json"
ORDER = [i for r in (30, 90, 180, 365, 0) for i in roster(r)]; ORDER = list(dict.fromkeys(ORDER)); KEY = 65      # shorter rosters are the first rows of the longer ones


def layouts():
    """Eligible marks per pattern, best and price per height, and the pattern per height of every branch with its cost."""
    n, top, fix = F.spacing("regional", F.TR); lv = F.grid("regional")[0]
    price = [int(top[l] - sorted(n[lv == l])[-2]) if (lv == l).sum() > 1 else int(top[l]) for l in range(75)]
    opts = sorted((int(top[KEY] - n[g]), int(g)) for g in np.flatnonzero(lv == KEY) if n[g]); lay = {}
    for rank in (0, 1, 2, 3, 4):                                               # 0 = no split; 4 = every pattern after the third, relaxed
        g = fix.copy(); g[KEY] = -1 if rank == 4 else opts[max(rank, 1) - 1][1]; lay[rank] = (g, opts[max(rank, 1) - 1][0])
    return n, top, price, lay


def ids(lay):
    """Mark number (position in the regional grid) of serial 1..n; a swapped pattern uses the serials of the height it replaces."""
    _, _, off, first = F.grid("regional"); n, top, _, _ = LAY; out = np.full(int(top.sum()) + 1, -1); at = np.r_[1, 1 + np.cumsum(top)]
    for l, g in enumerate(lay):
        if g >= 0: k = off[g] + np.flatnonzero(first[off[g]:off[g + 1]] > F.TR); out[at[l]:at[l] + len(k)] = k
    return out


def write(job):
    """Calendars of one diameter: existing objects, and the added satellites of every branch."""
    D = job; ic = DS.index(D); us = lambda x: np.rint(x * 1e6).astype(np.int64); word = np.array(["in", "out"]); w = WORK / str(D); w.mkdir(exist_ok=True)
    ranks = (0, 1, 2, 3, 4) if D in (10, 20) else (0,); use = np.zeros(len(F.grid("regional")[0]), bool)
    for r in ranks: g = LAY[3][r][0]; use[g[g >= 0]] = True
    for side, c in (("inner", ic + 4), ("outer", ic)):
        h = load("background.npy", c, np.arange(35))
        with open(w / f"catalog-{side}.csv", "w") as f: f.write("site_id,direction,start_us,stop_us\n"); f.writelines(f"p{s},{d},{a},{b}\n" for s, d, a, b in zip(h["site"], word[h["dir"]], us(h["lo"]), us(h["hi"])))
        h = load("marks.npy", c, np.arange(35), use)
        for r in ranks:
            if side == "outer" and r in (1, 4): continue                       # branch 1 is the layout without a split; branch 4 only gives limits
            g = ids(LAY[3][r][0]); s = np.flatnonzero(g >= 0); o = np.argsort(g[s]); s, g = s[o], g[s][o]; i = np.minimum(np.searchsorted(g, h["id"]), len(g) - 1); k = g[i] == h["id"]; x = h[k]
            with open(w / f"add-{side}-{r}.csv", "w") as f: f.write("id,site_id,direction,start_us,stop_us\n"); f.writelines(f"{i},p{s},{d},{a},{b}\n" for i, s, d, a, b in zip(s[i[k]], x["site"], word[x["dir"]], us(x["lo"]), us(x["hi"])))
    (w / "done").touch(); return D


def homes():
    """points.txt, levels.txt and reference_omission.txt as the original programs read them, one folder per branch."""
    n, top, price, lay = LAY; layer = np.repeat(np.arange(75), top)
    for r, (g, _) in lay.items():
        p = list(price); p[KEY] = price[KEY] if r == 0 else 0 if r == 4 else int(n[g[KEY]]); d = WORK / f"rank{r}/inputs"; d.mkdir(parents=True, exist_ok=True)
        (d / "points.txt").write_text("".join(f"p{i}\n" for i in ORDER)); (d / "levels.txt").write_text(" ".join(map(str, p)) + "\n" + " ".join(map(str, layer)) + "\n"); (d / "reference_omission.txt").write_text("1\n")


def call(j):
    """One run of an original program; the result file appears only when it has finished."""
    args, out, stdin = j; t = time.time()
    if not out.exists():
        with open(out.with_suffix(".tmp"), "w") as f: subprocess.run(list(map(str, args)), stdout=f, input=stdin, text=True, check=True)
        out.with_suffix(".tmp").rename(out)
    return out.parent.name, out.parent.parent.name, round(time.time() - t)


def searches(D, tasks, tag="", seeds=None, styles=range(3)):
    """The original search: designs on the outer calendar and disjoint charges on the inner one, 3 styles on the forward and reversed clock."""
    w = WORK / str(D); jobs = []
    for r in ((0, 1, 2, 3, 4) if D in (10, 20) and not seeds else (seeds[1],) if seeds else (0,)):
        for side in ("outer",) if seeds else ("outer", "inner"):
            if side == "outer" and r in (1, 4): continue
            for style in styles:
                for rev in (0, 1):
                    d = w / f"{tag}{side}-{r}-{style}-{rev}"; d.mkdir(exist_ok=True); jobs.append(([WORK / "search", WORK / f"rank{r}", w / f"catalog-{side}.csv", w / f"add-{side}-{r}.csv", tasks, d, side, style, rev, *([seeds[0]] if seeds else [])], d / "result.csv", None))
    return jobs


class Every:
    """Every step-th line of a row file. shortcut: above 6 MB a limit uses only part of the rows (memory); any part still gives a valid limit."""
    def __init__(self, path, step): self.path, self.step = path, step
    def open(self): return nullcontext(islice(self.path.open(), 0, None, self.step))


def pdlp(cost, A, b, seconds):
    """Approximate solution of min cost x, A x <= b, x >= 0 by the same kind of solver as the original (PDLP), from HiGHS."""
    h = highspy.Highs(); q = highspy.HighsLp(); q.num_col_, q.num_row_ = len(cost), len(b); q.col_cost_ = cost; q.col_lower_ = np.zeros(len(cost)); q.col_upper_ = np.full(len(cost), highspy.kHighsInf); q.row_lower_ = np.full(len(b), -highspy.kHighsInf); q.row_upper_ = b
    q.a_matrix_.format_ = highspy.MatrixFormat.kColwise; q.a_matrix_.start_, q.a_matrix_.index_, q.a_matrix_.value_ = A.indptr, A.indices, A.data
    for k, v in dict(output_flag=False, solver="pdlp", threads=1, time_limit=float(seconds), run_crossover="off", presolve="off", pdlp_optimality_tolerance=1e-3).items(): h.setOptionValue(k, v)
    h.passModel(q); h.run(); return np.array(h.getSolution().col_value)


def limit(j):
    """Lower limit on the loss of one branch from fractional network charges: HiGHS proposes them, network() of the original adds them up in integers."""
    c, r, files, seconds = j; step = int(sum(f.stat().st_size for f in files) // 6e6) + 1; rows = sorted({row for f in files for row in X.load_ranked(Every(f, step), -1)}); _, top, price, lay = LAY; debit = lay[r][1] if r else 0
    if not rows: return c, r, debit, "no rows"
    layer = np.r_[-1, np.repeat(np.arange(75), top)]; price = np.array(price); held = [KEY] if r in (1, 2, 3) else []; price[held] = len(layer); price[KEY] *= r != 4
    marks = np.array([(k, m) for k, row in enumerate(rows) for m in sorted({m for g in row for m in g})]); at = {(k, m): i for i, (k, m) in enumerate(marks.tolist())}; nb = len(marks); nv = nb + len(rows); peak = {}; count = np.bincount(layer[np.unique(marks[:, 1])], minlength=75); I, J, A, b = array("i"), array("i"), array("d"), []
    for k, row in enumerate(rows):
        for g in row:
            i = [at[k, m] for m in g]; I.extend([len(b)] * (len(i) + 1)); J.extend([nb + k, *i]); A.extend([1.] + [-1.] * len(i)); b.append(0.); by = defaultdict(list)
            for m, x in zip(g, i): by[int(layer[m])].append(x)
            for l, i in by.items():
                if price[l] < count[l]: p = peak.setdefault((k, l), nv + len(peak)); I.extend([len(b)] * (len(i) + 1)); J.extend([p, *i]); A.extend([-1.] + [1.] * len(i)); b.append(0.)
    nr = len(b); o, first = np.unique(marks[:, 1], return_inverse=True); I = np.r_[I, nr + first]; J = np.r_[J, np.arange(nb)]; A = np.r_[A, np.ones(nb)]; b += [1.] * len(o); nr = len(b); ls = sorted({l for _, l in peak})
    I = np.r_[I, [nr + ls.index(l) for _, l in peak]]; J = np.r_[J, list(peak.values())]; A = np.r_[A, np.ones(len(peak))]; b += [float(price[l]) for l in ls]; n = nv + len(peak); cost = np.zeros(n); cost[nb:nv] = -1
    x = pdlp(cost, coo_array((A, (I.astype(np.int32), J.astype(np.int32))), shape=(len(b), n)).tocsc(), np.array(b), seconds); unit = 10**7; pay = np.maximum(x[:nb], 0); lv = layer[marks[:, 1]]
    if not np.isfinite(pay).all(): return c, r, debit, "no answer in time"
    pay /= np.maximum(np.bincount(first, pay), 1)[first]                       # an approximate answer may overspend: scale each mark, then each height, back into its budget
    spent = np.zeros(75); i = 0
    for row in rows:
        near = {m: pay[i + t] for t, m in enumerate(sorted({m for g in row for m in g}))}; i += len(near); top_ = {}
        for g in row:
            by = defaultdict(float)
            for m in g: by[int(layer[m])] += near[m]
            for l, v in by.items(): top_[l] = max(top_.get(l, 0.), v)
        for l, v in top_.items(): spent[l] += v
    pay *= np.minimum(1, np.divide(price, spent, out=np.ones(75), where=spent > 0))[lv] * (1 - 1e-9); whole = np.floor(pay * unit).astype(np.int64); leaf = dict(denominator=unit, rows=[(row, []) for row in rows])
    for (k, m), v in zip(marks.tolist(), whole.tolist()):
        if v: leaf["rows"][k][1].append((m, v))
    return c, r, debit + -(-X.network(leaf, layer.tolist(), price.tolist(), held, [KEY] if r == 4 else [])[0] // unit), "charges"


answer = lambda j: WORK / f"{j[0][0]}/limit-{j[1]}-{stem(j[0])}.json"


def saved(j):
    """limit() with its answer kept on disk."""
    f = answer(j)
    if not f.exists(): t = f.with_suffix(".tmp"); t.write_text(json.dumps(limit(j)[2:])); t.replace(f)
    return *j[:2], *json.loads(f.read_text())


def spare(f, jobs, workers, big):
    """Results of f, small row files first, then the big ones, fewer at a time (memory)."""
    done = [j for j in jobs if f is saved and answer(j).exists()]; yield from map(f, done); jobs = [j for j in jobs if j not in done]   # no new process for these: hundreds of instant forks can deadlock
    size = lambda j: sum(q.stat().st_size for q in j[2]) / 1e6
    for a, b, n in ((0, 5, workers), (5, 1e9, big)):
        with get_context("fork").Pool(n, maxtasksperchild=1) as p: yield from p.imap_unordered(f, sorted((j for j in jobs if a <= size(j) < b), key=size))


def design(j):
    """Omissions proposed by the original row solver (network rows only); the original search then repairs the daily rule."""
    c, r, files, seconds, out = j
    if out.exists(): return c, r, "kept"
    rows = sorted({row for f in files for row in X.load_ranked(f, 1)}); size = sum(len(g) for row in rows for g in row)
    if size > 1_500_000: return c, r, "too large"                              # shortcut: memory; those cases keep the interval repair
    try: gone = X.solver(X.eliminate(rows), seconds, True) if rows else set()  # no rows: nothing to omit
    except AssertionError: return c, r, "no answer in time"
    assert all(any(gone.issuperset(g) for g in row) for row in rows); out.write_text("".join(f"{i}\n" for i in sorted(gone))); return c, r, len(gone)


def promises(c):
    """The case in whole microseconds, for serve.broken."""
    D, r, k, w = c; ns = len(roster(r)); us = 1e6
    if k <= 3: return [(F.single(range(d, 2 * ns, 2)), 30 * us, (F.HR - 30 if k == 2 else 86370.) * us) for d in (0, 1)]
    return [(g, a * us, d * us) for g, a, d in F.rule(ns, k, float(w))]


def check(j):
    """Replay layouts at one diameter and site list on the outer calendar in whole microseconds. C7 also goes through service() of the original."""
    D, r, todo = j; use = sorted({int(g) for _, lay, _ in todo for g in lay if g >= 0}); bg, mk, own = F.sites(D, roster(r), use); out = []
    for q in (bg, mk):
        for e in ("lo", "hi"): q[e] = np.rint(q[e] * 1e6)
    for c, lay, gone in todo:
        rec = np.concatenate([bg, F.kept(mk, own, lay, gone)]); good = not any(len(V.broken(rec, p, F.HR * 1e6)) for p in promises(c))
        if c[2] == 7: ns = len(roster(r)); s = X.service(zip(rec["lo"].astype(int).tolist(), rec["hi"].astype(int).tolist(), rec["path"].tolist(), rec["id"].tolist()), ns, c[3] * 10**6, set()); assert s["feasible"] == good, c
        out.append(good)
    return out


def applies(weak, strong):
    """Original rule: a stricter case at the same site list also solves the weaker one, and a limit for the weaker one limits the stricter."""
    a, b = [(D, r, 5 if (k, w) == (6, 0) else k, 0 if k <= 5 else w) for D, r, k, w in (weak, strong)]
    return a[1] == b[1] and a[0] <= b[0] and a[2] <= b[2] and a[3] <= b[3]


def main(workers):
    t0 = time.time(); log = lambda *a: print(round(time.time() - t0), *a, flush=True); WORK.mkdir(exist_ok=True); OUT.mkdir(exist_ok=True); homes(); _, top, _, lay = LAY; total = int(top.sum()); pool = lambda n=workers: get_context("fork").Pool(n, maxtasksperchild=1)
    for p in ("search", "ranked"): subprocess.run(["g++", "-std=c++20", "-O3", "-march=native", f"-DPOPULATION={total}", SRC / f"{p}.cpp", "-o", WORK / p], check=True)
    with pool(4) as p: log("calendars", p.map(write, [D for D in DS if not (WORK / f"{D}/done").exists()], 1))
    jobs = []
    for D in DS: f = WORK / f"{D}/tasks.txt"; f.write_text("".join(f"{stem(c)} {len(roster(c[1]))} {MODES[c[2]]} {c[3]}\n" for c in CASES if c[0] == D and c[2] > 1)); jobs += searches(D, f)
    with pool() as p:
        for x in p.imap_unordered(call, jobs): log("search", *x)
    zero, low, high = {}, defaultdict(lambda: (0, "spacing")), {}; case = {stem(c): c for c in CASES}; mark = {r: ids(lay[r][0]) for r in lay}; branch = defaultdict(dict)
    def lower(c, n, how):
        if n > low[c][0]: low[c] = (n, how)
    def read(jobs):
        for args, out, _ in jobs:
            side, r = out.parent.name.replace("milp-", "").split("-")[:2]; r = int(r)
            for ln in out.read_text().splitlines()[1:]:
                i, _, ok, net, day, cost, _ = ln.split(","); c = case[i]; cost = int(cost); assert zero.setdefault(c, ok == "0") == (ok == "0"), (c, "the two calendars disagree on existing objects")
                if ok == "0": continue
                if side == "inner":
                    if r: branch[c][r] = max(branch[c].get(r, 0), cost + lay[r][1])
                    else: lower(c, cost, "disjoint charges")
                elif cost + lay[r][1] < high.get(c, (total + 1,))[0]:
                    g = mark[r][np.loadtxt(out.parent / f"{i}.txt", int, ndmin=1)] if cost else np.empty(0, int); assert len(g) == cost and (g >= 0).all(); high[c] = (cost + lay[r][1], lay[r][0].tolist(), g.tolist(), "interval repair" if "milp" not in out.parent.name else "integer solver and interval repair", r)
    def split():
        for c, b in branch.items():
            if len(b) == 4: lower(c, min(b.values()), "split at one height")
    def spread():
        for c in high:
            for x in high:
                if x != c and applies(c, x):
                    if low[c][0] > low[x][0]: low[x] = (low[c][0], low[c][1] if low[c][1].startswith("carried") else "carried from " + stem(c))
                    if high[x][0] < high[c][0]: high[c] = (*high[x][:3], "layout of " + stem(x) if not high[x][3].startswith("layout of") else high[x][3], high[x][4])
        for c in high: assert low[c][0] <= high[c][0], (c, low[c], high[c][0])
    gap = lambda: sorted((c for c in high if low[c][0] < high[c][0]), key=lambda c: (c[0], c[2], c[3], c[1]))
    read(jobs); split(); spread(); log("after search:", len(zero) - len(high), "impossible,", len(high) - len(gap()), "exact,", len(gap()), "open")
    old = [(c, json.loads(f.read_text())) for c in high for d in ("regional", "proof", "speed050/regional", "speed058_first/regional") for f in [OLD / d / f"{stem(c)}.json"] if f.exists()]; old = [(c, x) for c, x in old if "capacity" in x and total - x["capacity"] < high[c][0]]
    groups = defaultdict(list)                                                 # earlier layouts count only after the same replay, like the original refine()
    for c, x in old: groups[c[:2]].append((c, x["layout"], x["removed"], x["capacity"]))
    with pool(min(workers, 5)) as p:
        for g, good in zip(groups.values(), p.imap(check, [(*k, [x[:3] for x in g]) for k, g in groups.items()])):
            for (c, l, gone, cap), ok in zip(g, good):
                if ok and total - cap < high[c][0]: high[c] = (total - cap, l, gone, "earlier layout, replayed", None)
            log("earlier layouts", g[0][0][:2], sum(good), "of", len(good), "valid")
    spread(); log("open", len(gap()))
    asks = defaultdict(dict)                                                   # witness rows; C2 and C3 have none
    for c in gap():
        D, r, k, w = c
        if k < 4: continue
        for side in ("inner", "outer"):
            for b in ((0, 1, 2, 3, 4) if D in (10, 20) and side == "inner" else (0, 2, 3) if D in (10, 20) else (0,)):
                asks[D, side, b][c] = [(len(roster(r)), d, w, WORK / f"{D}/rows-{side}-{b}-{len(roster(r))}-{d}-{w}.txt") for d in ((2,) if k == 7 else (0, 1))]
    todo = dict(inner=[], outer=[])
    for (D, side, b), g in asks.items():
        need = {q for v in g.values() for q in v if not q[3].exists()}
        if need: todo[side].append(([WORK / "ranked", WORK / f"rank{b}", WORK / f"{D}/catalog-{side}.csv", WORK / f"{D}/add-{side}-{b}.csv"], WORK / f"{D}/rows-{side}-{b}-{len(need)}.log", "".join(f"{n} {d} {w} {f}\n" for n, d, w, f in sorted(need))))
    def rows(side):
        with pool() as p:
            for x in p.imap_unordered(call, todo[side]): log("rows", *x)
    def clean(side):                                                           # row files are large: gone once their limits or designs are saved
        for f in WORK.glob(f"*/rows-{side}-*"): f.unlink()
    rows("inner")
    files = lambda c, side, b: [q[3] for q in asks[c[0], side, b][c]]
    jobs = [(c, 0, files(c, "inner", 0), 240) for c in gap() if c[2] > 3]
    for c, r, n, how in spare(saved, jobs, workers // 2, 5): log("limit", stem(c), n, how, "loss", high[c][0]); lower(c, n, "network charges")
    spread(); jobs = [(c, r, files(c, "inner", r), 240) for c in gap() if c[2] > 3 and c[0] in (10, 20) for r in (1, 2, 3, 4) if min(lay[2][1], high[c][0]) > branch[c].get(1, 0) or low[c][0] >= lay[2][1]]
    for c, r, n, how in spare(saved, jobs, workers // 2, 5): log("branch limit", stem(c), r, n, how); branch[c][r] = max(branch[c].get(r, 0), n)
    split(); spread(); log("open", len(gap())); jobs = []; clean("inner"); rows("outer")
    for c in gap():
        if c[2] > 3:
            for r in ((0, 2, 3) if c[0] in (10, 20) and high[c][0] > lay[2][1] else (0,)): d = WORK / f"{c[0]}/seed-{r}"; d.mkdir(exist_ok=True); jobs.append((c, r, files(c, "outer", r), 80, d / f"{stem(c)}.txt"))
    for x in spare(design, jobs, workers // 2, 3): log("row solver", stem(x[0]), *x[1:])
    clean("outer")
    jobs2 = []
    for D in DS:
        for r in (0, 2, 3):
            cs = [c for c, q, *_, f in jobs if c[0] == D and q == r and f.exists()]
            if cs: f = WORK / f"{D}/tasks-{r}.txt"; f.write_text("".join(f"{stem(c)} {len(roster(c[1]))} {MODES[c[2]]} {c[3]}\n" for c in cs)); jobs2 += searches(D, f, "milp-", (WORK / f"{D}/seed-{r}", r))
    with pool() as p:
        for x in p.imap_unordered(call, jobs2): log("repair", *x)
    read(jobs2); spread(); groups = defaultdict(list)
    for c in high: groups[c[:2]].append((c, high[c][1], high[c][2]))
    with pool(min(workers, 5)) as p:
        for g, good in zip(groups.values(), p.imap(check, [(*k, g) for k, g in groups.items()])): assert all(good), [x[0] for x, ok in zip(g, good) if not ok]; log("final replay", g[0][0][:2], len(good), "valid")
    n = LAY[0]
    for c in CASES:
        out = dict(D=c[0], roster=c[1], rule=c[2], w=c[3], c1=total)
        if c[2] == 1: out |= dict(state="exact", capacity=total, layout=lay[0][0].tolist(), removed=[])
        elif zero[c]:
            if c[:2] not in BG: BG[c[:2]] = existing(*c[:2])
            both = [x for p in promises(c)[:1 if c[2] == 7 else 2] for x in V.broken(BG[c[:2]], p, F.HR * 1e6)]      # C5 may fail only its daily part: 0 gaps
            out |= dict(state="infeasible", gaps=len(both), gap_seconds=float(sum(b - a for a, b in both)) / 1e6)
        else:
            loss, l, gone, how, _ = high[c]; g = np.array(l); assert int(n[g[g >= 0]].sum()) - len(set(gone)) == total - loss, c
            out |= dict(state="exact" if low[c][0] == loss else "feasible", capacity=total - loss, floor=low[c][0], floor_how=low[c][1], how=how, layout=l, removed=sorted(gone))
        f = name(c).with_suffix(".tmp"); f.write_text(json.dumps(out)); f.rename(name(c))
    log("finished; open", len(gap()))


BG = {}
def existing(D, r):
    q = F.sites(D, roster(r), [0])[0]
    for e in ("lo", "hi"): q[e] = np.rint(q[e] * 1e6)
    return q


if __name__ == "__main__":
    assert len(CASES) == len(set(CASES)) == 420
    if sys.argv[1] == "run": LAY = layouts(); main(int(sys.argv[2]))
    else:
        for D in DS:
            for r in ROSTERS:
                x = [json.loads(name(c).read_text()) if name(c).exists() else {} for c in CASES if c[:2] == (D, r)]; row = [("?" if not d else "-" if d["state"] == "infeasible" else str(d["c1"] - d["capacity"]) + ("" if d["state"] == "exact" else f"/{d['floor']}")) for d in x]
                print(f"D={D:<2} r={r:<3} C1-5:", *row[:5], "| C6:", *row[5:13], "| C7:", *row[13:])
