"""The 420 cases outside the regional family, resumable. Usage: families.py run FAMILY[,FAMILY] seconds workers | families.py table
One JSON per case in Data/cases/ID.json. Layout = pattern index per height in the menu named by "grid"; a mark is present when its first
traffic contact is after "support" and its index is not in "removed"."""
import json, sys, time
from functools import lru_cache
from multiprocessing import get_context
import numpy as np
from data import DATA, SITES, roster
from patterns import height
import engine as E
import serve as V
from access import load

OUT = DATA / "cases"; S = DATA / "screen"; DS = [5, 10, 20, 50]; ROSTERS = [0, 365, 180, 90, 30]; WIDTHS = [0, 5, 10, 15, 20, 25, 30, 60]
HR, HS, TR, TS = 259200.0, 5760.0, 262900, 8780
EXTRA = [9460, 9470, 10900, 10940, 10950, 14500, 25300, 46900, 75700, 76620, 86390, 90100, 176500, 259190, 262900]; LONG = [8780, 10800, 21600, 43200, 86400, 172800, 259200]
name_ = [s[0] for s in SITES]; country = {"China": ["Hainan Commercial", "Jiuquan", "Taiyuan", "Wenchang", "Xichang"], "Russia": ["Kapustin Yar", "Plesetsk", "Svobodny", "Vostochny", "Yasny"],
    "US": ["Cape Canaveral", "Barking Sands", "Kennedy", "Alaska", "Vandenberg S", "Starbase", "Vandenberg N", "Wallops"]}
NETS = {"three": [name_.index(x) for x in ("Jiuquan", "Plesetsk", "Cape Canaveral")], "countries": sorted(name_.index(x) for v in country.values() for x in v), "historical": list(range(35))}
CASES = {}
def reg(fam, id, **k): assert id not in CASES; CASES[id] = dict(family=fam, id=id, **k)
reg("short", "short_empty", rule="spacing, no traffic"); reg("short", "short_traffic", rule="spacing")
for D in DS:
    for w in WIDTHS:
        for d in ("in", "out", "common"): reg("short", f"short_D{D}_w{w}_{d}", D=D, w=w, dir=d, rule="one opening")
    for r in ("continuous", "rolling", "both"): reg("short", f"short_D{D}_{r}", D=D, rule=r)
for i in range(1, 6): reg("ring", f"ring_{i}", stage=i, D=5)
for i in range(1, 8): reg("inclination", f"incl_{i}", study=i, D=5)
for i, n in enumerate(["mean", "repeated", "15", "30", "45", "60", "75", "90", "46.2", "98.186", "90eq"]): reg("reference", f"ref_{n}", item=n)
for D in (5, 10):
    for r in ROSTERS:
        for w in WIDTHS: reg("waiting", f"wait_D{D}_r{r}_w{w}", D=D, roster=r, w=w)
    for w in WIDTHS: reg("outage", f"outage_D{D}_w{w}", D=D, roster=365, w=w)
    reg("backup", f"backup_D{D}", D=D, roster=365, w=30)
    for lo in (160, 200, 300, 500):
        for k in (1, 7): reg("altitude", f"alt_D{D}_from{lo}_C{k}", D=D, roster=365, low=lo, rule=k, w=30 if k == 7 else 0)
for D in DS:
    for r in ROSTERS:
        for d in ("in", "out"): reg("direction", f"one_D{D}_r{r}_{d}", D=D, roster=r, dir=d, w=30)
for net in NETS:
    for ch in ("either", "both"):
        for T in (24, 48): reg("network", f"net_{net}_{ch}_{T}h", D=5, net=net, choice=ch, hours=T)
for s in sorted({3600 * h for h in range(3, 73)} | set(EXTRA)): reg("duration", f"dur_{s}", support=s)
for s in LONG:
    for d in ("spacing", "in", "out"): reg("duration", f"dur_short_{s}_{d}", support=s, dir=d, D=5)
for s in (9460, 86400, 172800, 259200, 262900):
    for c in ("full", "at_or_before", "before"): reg("cutoff", f"cut_{s}_{c}", support=s, cohort=c)
CASES_N = {"short": 110, "ring": 5, "reference": 11, "inclination": 7, "waiting": 80, "outage": 16, "altitude": 16, "direction": 40, "network": 12, "duration": 106, "cutoff": 15, "backup": 2}


@lru_cache(None)
def grid(g):
    """(level, menu, offsets, first-contact array) of a grid."""
    if g == "wide": z = np.load(S / "wide_menu.npz"); return z["level"], z["m"], z["off"], None
    m, off = E.tables(g); return np.array([x[0] for x in E.menu(g)]), m, off, np.load(S / f"first_{g}.npy", mmap_mode="r")


@lru_cache(None)
def counts(g, support):
    lv, m, off, first = grid(g)
    ok = np.unpackbits(np.load(S / "wide_clear.npy"), count=off[-1]) if g == "wide" else first > support
    n = np.add.reduceat(ok, off[:-1], dtype=np.int64); top = np.zeros(75, int); np.maximum.at(top, lv, n); return n, top


def spacing(g, support, mask=None):
    lv = grid(g)[0]; n = counts(g, support)[0].copy(); n[~mask if mask is not None else []] = 0; top = np.zeros(75, int); np.maximum.at(top, lv, n)
    return n, top, np.array([next((int(i) for i in np.flatnonzero(lv == l) if n[i] == top[l] > 0), -1) for l in range(75)])


def axis(D, g="axis", support=TS):
    """Closures on the short line at one diameter: traffic, marks, pattern of each mark record."""
    ic = DS.index(D); bg = V.records(np.load(S / "axis_bg.npy"), ic, True); mk = V.records(np.load(S / f"{g}_mk.npy", mmap_mode="r"), ic); off = grid("wide" if g == "wide" else "short")[2]
    if support > TS: mk = mk[grid("short")[3][mk["id"]] > support]
    return bg, mk, np.searchsorted(off, mk["id"], "right") - 1


def sites(D, idx, use=None):
    """Closures for a list of launch points; path = 2*position in the list + direction. use: only these patterns (saves memory)."""
    ic = DS.index(D); pos = np.full(35, -1); pos[idx] = range(len(idx)); u = None
    if use is not None: u = np.zeros(len(grid("regional")[0]), bool); u[use] = True
    bg, mk = V.records(load("background.npy", ic, pos), ic, True), V.records(load("marks.npy", ic, pos, u), ic); return bg, mk, np.searchsorted(grid("regional")[2], mk["id"], "right") - 1


single = lambda ps: [(p,) for p in ps]
def rule(ns, k, w=0.):
    """Promises of C4..C7 for ns launch points."""
    now = [([(2 * s, 2 * s + 1) for s in range(ns)], w, 0.)] if k == 7 else [(single(range(d, 2 * ns, 2)), w, 0.) for d in (0, 1)]
    return now + ([] if k == 4 else [(single([p]), 30., 86370.) for p in range(2 * ns)])


def wait_needed(rec, ns, w):
    """Smallest whole-second wait after which a common window of length w starts, for every request."""
    f = V.broken(rec, ([(2 * s, 2 * s + 1) for s in range(ns)], float(w), 0.), HR); return int(np.floor(np.ptp(f, 1).max())) + 1 if len(f) else 0


def regional(D, r, k, w):
    x = json.loads((DATA / f"regional/D{D}_r{r}_C{k}_w{w}.json").read_text()); _, _, fix = spacing("regional", TR); assert set(x["layout"]) <= {*fix.tolist(), 542, 545, 482, -1}; return x
def kept(mk, owner, lay, gone): return mk[np.isin(owner, [g for g in lay if g >= 0]) & ~np.isin(mk["id"], gone)]
def centers(idx):  # the two Vandenberg points are one launch center
    v = [i for i, s in enumerate(idx) if name_[s].startswith("Vandenberg")]; return [[i] for i in range(len(idx)) if i not in v] + [v]


def run(c, limit):
    f = c["family"]; T = TR
    if f == "duration" and c["id"].startswith("dur_short") or f == "short":
        s = c.get("support", TS); empty = c["id"] == "short_empty"; n, top, fix = spacing("short", -1 if empty else s); base = dict(grid="short", support=-1 if empty else s, c1=int(top.sum())); lv = grid("short")[0]
        if "D" not in c or c.get("dir") == "spacing": return base | dict(state="exact", capacity=int(top.sum()), layout=fix.tolist(), removed=[])
        bg, mk, ow = axis(c["D"], support=s)
        if c.get("rule") in ("continuous", "rolling", "both"):
            P = ([([(0,), (1,)], 0., 0.)] if c["rule"] != "rolling" else []) + ([([(p,)], 30., 150.) for p in (0, 1)] if c["rule"] != "continuous" else [])
            r = V.solve(bg, mk, ow, n, lv, top, fix, P, HS, limit)
        else: r = V.best_open(bg, mk, ow, n, lv, {"in": (0,), "out": (1,), "common": (0, 1)}[c["dir"]], float(c.get("w", 0)), HS)
        return base | (r or dict(state="infeasible"))
    if f == "ring":
        z = np.load(S / "ring.npz"); first = np.load(S / "first_ring.npy"); clear = first > 5780; base = dict(grid="ring", support=5780, c1=1440, layout=[0])
        if c["stage"] < 3: k = z["knot"] if c["stage"] == 2 else np.ones(1440, bool); return base | dict(state="exact", support=-1, capacity=int(k.sum()), removed=np.flatnonzero(~k).tolist())
        bg, mk = [np.array([(-1 if j else h["id"], h["site"], h["lo"], h["hi"]) for h in z[k]], V.REC) for j, k in ((1, "bg"), (0, "mk"))]; mk = mk[clear[mk["id"]]]; n = np.array([clear.sum()]); one = np.zeros(1, int); ow = np.zeros(len(mk), int); base["c1"] = int(n[0])
        if c["stage"] == 3:
            r = min((x for x in (V.best_open(bg, mk, ow, n, one, (p,), 0., HS) for p in range(3)) if x), key=lambda x: x["loss"]); return base | r
        P = [(single(range(3)), 0., 0.)] + ([(single([p]), 30., 150.) for p in range(3)] if c["stage"] == 5 else [])
        return base | V.solve(bg, mk, ow, n, one, n, one, P, HS, limit, budget=1440, nopt=10**6)
    if f == "inclination":
        if c["study"] > 5: import mixed; return mixed.run(c["study"] == 7, limit)
        lv, m, off, _ = grid("wide"); t = m[:, 1]; k = np.ones(len(m), bool); i = c["study"]
        if i == 1: k = t == 90
        if i in (3, 4): k = (lv != 0) | ((t >= 75) & (t <= 105) if i == 3 else t == 90)
        if i == 5:
            for l, a in ((3, 30), (10, 30), (23, 30), (4, 97.7), (11, 97.2), (24, 99.4)): k &= (lv != l) | (t == a)
        n, top, _ = spacing("wide", TS, k); bg, mk, ow = axis(5, "wide"); return dict(grid="wide", support=TS, c1=int(top.sum())) | (V.best_open(bg, mk, ow, n, lv, (0,), 0., HS) or dict(state="infeasible"))
    if f == "reference": import refs; return refs.run(c["item"])
    if f in ("duration", "cutoff"):
        if c.get("cohort", "full") != "full": return dict(state="unavailable", reason="The original HTTP response dates of the CelesTrak files were not kept, and an element epoch cannot replace them.")
        n, top, fix = spacing("regional", c["support"]); return dict(grid="regional", support=c["support"], c1=int(top.sum()), state="exact", capacity=int(top.sum()), layout=fix.tolist(), removed=[])
    n, top, fix = spacing("regional", T); lv, m, off, _ = grid("regional"); base = dict(grid="regional", support=T, c1=int(top.sum())); C1 = dict(state="exact", loss=0, layout=fix.tolist(), removed=[])
    if f == "altitude":
        k = m[:, 0] >= c["low"]; n, top, fix = spacing("regional", T, k); base["c1"] = int(top.sum())
        if c["rule"] == 1: return base | C1 | dict(layout=fix.tolist())
    idx = NETS[c["net"]] if f == "network" else roster(c["roster"]); ns = len(idx); use = None if f == "network" else np.r_[fix[fix >= 0], 542, 545, 482]; bg, mk, ow = sites(c["D"], idx, use); full = np.concatenate([bg, kept(mk, ow, fix, [])])
    if f == "direction":
        P = (single(range(c["dir"] == "out", 2 * ns, 2)), 30., HR - 30); return base | (dict(state="infeasible") if len(V.broken(bg, P, HR)) else C1 if not len(V.broken(full, P, HR)) else dict(state="pending", reason="C1 layout has no opening"))
    if f == "network":
        P = ([(single(range(2 * ns)), 0., 0.)] if c["choice"] == "either" else rule(ns, 4)) + [(single([p]), 30., c["hours"] * 3600 - 30.) for p in range(2 * ns)]
        r = V.solve(bg, mk, ow, n, lv, top, fix, P, HR, limit)
        if r["state"] == "infeasible": r["traffic_gaps"] = [int(len(V.broken(bg, p, HR))) for p in P]
        return base | (V.solve(bg, mk, ow, n, lv, top, fix, P, HR, limit, budget=r["loss"]) if r.get("loss") and r["loss"] < 100 else r)
    if f == "altitude":
        rs = []
        for alt in ({}, {65: 542}, {65: 542, 59: 482}):
            g = fix.copy(); [g.__setitem__(l, p) for l, p in alt.items()]
            if c["D"] == 5 and alt: continue
            rs.append(V.solve(bg, mk, ow, n, lv, top, g, rule(ns, 7, 30.), HR, limit / 2))
        return base | min((r for r in rs if r["loss"] is not None), key=lambda r: r["loss"])
    if f == "waiting":
        x = regional(c["D"], c["roster"], 5, 0); lay, gone, w = x["layout"], x["removed"], float(c["w"]); loss = x["c1"] - x["capacity"]; hist = wait_needed(bg, ns, w)
        r = base | dict(state="feasible", loss=loss, layout=lay, removed=gone, wait=wait_needed(np.concatenate([bg, kept(mk, ow, lay, gone)]), ns, w), wait_floor=hist)
        if c["roster"] in (0, 365) and r["wait"] > hist:                       # search other layouts with the same C5 loss
            lo, hi, t0 = hist, r["wait"], time.time(); fixed = np.array(lay); best = None; sure = True
            while lo < hi and time.time() - t0 < limit:
                mid = (lo + hi) // 2; q = V.solve(bg, mk, ow, n, lv, top, fixed, rule(ns, 5) + [([(2 * s, 2 * s + 1) for s in range(ns)], w, float(mid))], HR, 60)
                if q["loss"] is not None and q["loss"] <= loss: hi = mid; best = q
                else: lo = mid + 1; sure = q["state"] == "infeasible" or min(q["floor_offered"], q["cut"] or np.inf) > loss   # the last refusal is one second below the answer
            if best: r |= dict(wait=hi, layout=best["layout"], removed=best["removed"], loss=best["loss"])
            r["wait_search"] = "complete for this pattern choice" if lo == hi and sure else "not proven: a shorter wait may exist"
        return r
    if f == "outage":
        x = regional(c["D"], 365, 7, c["w"]); rec = np.concatenate([bg, kept(mk, ow, x["layout"], x["removed"])]); bad = {}
        for ce in centers(idx):
            g = [(2 * s, 2 * s + 1) for s in range(ns) if s not in ce]; q = V.broken(rec, (g, float(c["w"]), 0.), HR)
            if len(q): bad[name_[idx[ce[0]]].replace("Vandenberg S", "Vandenberg")] = dict(gaps=len(q), seconds=round(float(np.ptp(q, 1).sum()), 2), traffic_alone=bool(len(V.broken(bg, (g, float(c["w"]), 0.), HR))))
        return base | dict(state="feasible", loss=x["c1"] - x["capacity"], layout=x["layout"], removed=x["removed"], centers=len(centers(idx)), failures=len(bad), failed=bad)
    if f == "backup":
        P = rule(ns, 7, 30.) + [([(2 * s, 2 * s + 1) for s in range(ns) if s not in ce], 30., 0.) for ce in centers(idx)]; return base | V.solve(bg, mk, ow, n, lv, top, fix, P, HR, limit)


def work(j):
    c, limit = j; t = time.time()
    try: r = run(c, limit)
    except FileNotFoundError as e: return c["id"], "pending", f"needs {e.filename}"
    if "capacity" not in r and r.get("loss") is not None: r["capacity"] = r["c1"] - r["loss"]
    r = c | r | dict(seconds=round(time.time() - t, 1)); p = OUT / f"{c['id']}.json"; q = p.with_suffix(".tmp"); q.write_text(json.dumps(r)); q.rename(p)
    return c["id"], r["state"], r.get("capacity"), r.get("loss"), r.get("wait", ""), r.get("failures", ""), r["seconds"]


if __name__ == "__main__":
    import collections; assert len(CASES) == 420 and collections.Counter(c["family"] for c in CASES.values()) == CASES_N; OUT.mkdir(exist_ok=True)
    if sys.argv[1] == "run":
        todo = [(c, float(sys.argv[3])) for c in CASES.values() if c["family"] in sys.argv[2].split(",") and not (OUT / f"{c['id']}.json").exists()]
        with get_context("fork").Pool(int(sys.argv[4]), maxtasksperchild=1) as p:
            for r in p.imap_unordered(work, todo): print(*r, flush=True)
    else:
        n = collections.Counter()
        for c in CASES.values(): p = OUT / f"{c['id']}.json"; n[c["family"], json.loads(p.read_text())["state"] if p.exists() else "pending"] += 1
        for k, v in sorted(n.items()): print(*k, v)
