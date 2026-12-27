"""One promise covers every access rule. (groups, w, delta): for every request d in [0, H-w-delta] some start s in [d, d+delta] and
some group of paths stay clear on all of [s, s+w]. C4/C6: single-path groups, delta 0. C7: both directions of a site. Daily: delta = 86370.
Closures are records (id, path, lo, hi) with id < 0 for traffic. best_open() is the exact optimum for one opening anywhere (delta = H-w)."""
import time
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import coo_array
from local import improve
from access import union, common, toucher

REC = np.dtype([("id", "i4"), ("path", "i4"), ("lo", "f8"), ("hi", "f8")])


def records(h, ic, traffic=False):
    """Engine hits at one diameter; path = 2*site + direction."""
    h = h[h["ic"] == ic]; out = np.empty(len(h), REC); out["id"] = -1 if traffic else h["id"]; out["path"] = 2 * h["site"] + h["dir"]; out["lo"], out["hi"] = h["lo"], h["hi"]; return out


def broken(rec, promise, H):
    """Runs of failed starts that contain a whole waiting period."""
    groups, w, delta = promise; lo, hi = np.maximum(rec["lo"] - w, 0), np.minimum(rec["hi"], H - w); ok = lo <= hi; U = {}
    for p in {p for g in groups for p in g}: k = ok & (rec["path"] == p); U[p] = union(lo[k], hi[k])
    f = common([union(*np.concatenate([U[p] for p in g]).T) for g in groups]); return f[f[:, 1] - f[:, 0] >= delta]


def solve(bg, mk, owner, n, level, top, fixed, promises, H, limit, budget=0, nopt=40):
    """Fewest losses against top.sum(). owner = pattern of each record of mk; n = eligible marks per pattern; fixed = pattern per level (-1 empty).
    budget offers other patterns costing at most that much. Returns loss None if no valid layout was found."""
    t0 = time.time(); offer = np.zeros(len(n), bool); offer[fixed[fixed >= 0]] = True
    if budget: offer |= (n > 0) & (top[level] - n <= budget) & (fixed[level] >= 0)
    k = offer[owner]; rec = np.concatenate([bg, mk[k]]); pat = np.r_[np.full(len(bg), -1), owner[k]]; real = rec["id"] >= 0; own = dict(zip(rec["id"][real].tolist(), pat[real].tolist()))
    gs = np.flatnonzero(offer); gi = {g: i for i, g in enumerate(gs)}; rows, when, seen, cut = [], [], set(), np.inf; clock = {}; same = {}
    for _, w, _ in promises: lo, hi = np.maximum(rec["lo"] - w, 0), np.minimum(rec["hi"], H - w); clock[w] = lo, hi, toucher(lo, hi, lo <= hi)
    for pr in promises:
        if len(broken(bg, pr, H)): return dict(state="infeasible", loss=None)

    def options(ts, w, groups):
        """Per time: the sets of marks that must go for some group to be clear (None = traffic blocks it)."""
        lo, hi, touch = clock[w]; out = [[] for _ in ts]; near = touch(ts[0], ts[-1]) if len(ts) else np.zeros(0, int); on = rec["path"][near]
        for g in groups:
            k = near[np.isin(on, g)]; a, b = np.searchsorted(ts, lo[k], "left"), np.searchsorted(ts, hi[k], "right"); c = b - a
            q = np.repeat(a, c) + np.arange(c.sum()) - np.repeat(np.cumsum(c) - c, c); r = np.repeat(k, c); o = np.argsort(q, kind="stable"); q, r = q[o], r[o]
            e = np.searchsorted(q, np.arange(len(ts) + 1)); ids = rec["id"][r]
            for i in range(len(ts)):
                x = ids[e[i]:e[i + 1]]
                if not (x < 0).any(): x = frozenset(x.tolist()); out[i].append(same.setdefault(x, x))
        return out

    def add(alts, t):
        nonlocal cut
        alts = sorted(set(alts), key=len); keep = []
        for a in alts:
            if len(keep) == nopt: cut = min(cut, len(a)); break
            if not any(b <= a for b in keep): keep.append(a)
        r = frozenset(keep)
        if keep and keep[0] and r not in seen: seen.add(r); rows.append(r); when.append(t); return 1
        return 0

    def find(kept):
        new = bad = 0
        for groups, w, delta in promises:
            f = broken(rec[kept], (groups, w, delta), H); bad += len(f); lo, hi, touch = clock[w]; every = np.isin(rec["path"], [p for g in groups for p in g])
            for a, b in f:
                near = touch(a, b); near = near[every[near]]
                if delta == 0:                                                 # worst instants: a start directly followed by an end
                    k = near[kept[near]]; t = np.r_[lo[k], hi[k]]; e = np.repeat([0, 1], len(k)); o = np.lexsort((e, t)); t, e = t[o], e[o]
                    u = np.unique(t[np.flatnonzero((e[:-1] == 0) & (e[1:] == 1))]); u = u[(u >= a) & (u <= b)]; u = u if len(u) else np.array([(a + b) / 2])
                    new += sum(add(x, t) for x, t in zip(options(u, w, groups), u))
                else:
                    for d in np.unique(np.linspace(a, b - delta, 5)):
                        ev = np.unique(np.r_[lo[near], hi[near], d, d + delta]); ev = ev[(ev >= d) & (ev <= d + delta)]; new += add([s for x in options((ev[1:] + ev[:-1]) / 2, w, groups) for s in x], d)
        return new, bad

    layout = fixed.copy(); gone = []; floor = 0; loss = None; how = "solver"; res = None
    inuse = lambda: np.r_[layout[layout >= 0], -1]
    kept_ = lambda: np.isin(pat, inuse()) & ~np.isin(rec["id"], gone) | ~real
    cost_ = lambda: int(top.sum() - n[layout[layout >= 0]].sum() + len(gone))
    while True:
        new, bad = find(kept_())
        if not bad: loss = cost_(); break
        if not new or time.time() - t0 > limit or len(rows) > 20000: break      # shortcut: above 20,000 rows only local search (memory, time)
        marks = sorted({x for r in rows for a in r for x in a}); mi = {x: len(gs) + i for i, x in enumerate(marks)}; nx = len(gs); nz = nx + len(marks); I, J, V, lb = [], [], [], []; z = {}
        for l in np.unique(level[gs]): v = [gi[g] for g in gs[level[gs] == l]]; I += [len(lb)] * len(v); J += v; V += [-1.] * len(v); lb.append(-1.)
        for r in rows:
            for a in r:
                if a not in z:
                    z[a] = nz; nz += 1
                    for x in a: I += [len(lb)] * 3; J += [mi[x], z[a], gi[own[x]]]; V += [1., -1., -1.]; lb.append(-1.)
            I += [len(lb)] * len(r); J += [z[a] for a in r]; V += [1.] * len(r); lb.append(1.)
        c = np.zeros(nz); c[:nx] = -n[gs]; c[nx:nx + len(marks)] = 1; whole = np.ones(nz); whole[nx:nx + len(marks)] = 0
        res = milp(c, constraints=LinearConstraint(coo_array((V, (I, J)), shape=(len(lb), nz)).tocsr(), lb, np.inf), integrality=whole, bounds=Bounds(0, 1), options=dict(time_limit=max(5, limit / 4), mip_rel_gap=0))
        if res.mip_dual_bound is not None: floor = max(floor, int(np.ceil(top.sum() + res.mip_dual_bound - 1e-6)))
        if res.x is None or res.status: break
        layout = np.full(len(fixed), -1); on = gs[res.x[:nx] > .5]; layout[level[on]] = on; gone = [x for x in marks if res.x[mi[x]] > .5 and layout[level[own[x]]] == own[x]]
    if loss is None:                                                           # not solved to the end: local search on the fixed patterns
        how = "local"; layout = fixed.copy(); out = set(); use = set(inuse().tolist()); trial = 0
        while True:
            done = -1
            while len(out) != done:
                done = len(out)
                for r in rows: out.update(min(([x for x in a if x not in out] for a in r if all(own[x] in use for x in a)), key=len))
            gone = list(out); new, bad = find(kept_())
            if new: continue
            if bad: break
            if loss is None or cost_() < loss: loss, best = cost_(), gone
            left = limit - (time.time() - t0); trial += 1
            if left < 5 or budget: break
            out = improve(rows, when, out, time.time() + max(5, left / 4), trial)
        if loss is not None: gone = best
    # the floor covers every layout only if all useful patterns were offered and no dropped option was cheaper than the loss
    proven = loss is not None and (loss == 0 or loss == floor and loss <= cut and budget >= loss)
    return dict(state="unresolved" if loss is None else "exact" if proven else "feasible", loss=loss, floor_offered=floor, cut=None if np.isinf(cut) else float(cut), how=how, rows=len(rows), layout=layout.tolist(), removed=sorted(map(int, gone)), seconds=round(time.time() - t0, 1))


def best_open(bg, mk, owner, n, level, paths, w, H):
    """Exact fewest losses for one opening of width w (0 = any positive length) with all paths clear. Returns loss, start, opening length, layout, removed."""
    end = H - w; sel = lambda r: r[np.isin(r["path"], paths)]; k = np.isin(mk["path"], paths); mk, owner = mk[k], owner[k]; bg = sel(bg); ev, dv, L = [], [], []
    u = union(np.maximum(bg["lo"] - w, 0), np.minimum(bg["hi"], end)) if len(bg) else np.empty((0, 2)); u = u[u[:, 0] <= u[:, 1]]; big = 1e9
    ev += [u[:, 0], u[:, 1]]; dv += [np.full(len(u), big), np.full(len(u), -big)]
    top = np.zeros(level.max() + 1, int); np.maximum.at(top, level, n)
    lo, hi = np.maximum(mk["lo"] - w, 0), np.minimum(mk["hi"], end); ok = lo <= hi; lo, hi, ids, ow = lo[ok], hi[ok], mk["id"][ok], owner[ok]
    o = np.lexsort((lo, ids)); lo, hi, ids, ow = lo[o], hi[o], ids[o], ow[o]                 # one mark blocked twice at once counts once
    if len(paths) > 1 and len(lo):
        new = np.ones(len(lo), bool); run = hi.copy()
        for i in range(1, len(lo)):
            if ids[i] == ids[i - 1] and lo[i] <= run[i - 1]: new[i] = False; run[i] = max(run[i], run[i - 1])
        s = np.flatnonzero(new); hi = run[np.r_[s[1:] - 1, len(run) - 1]]; lo, ids, ow = lo[s], ids[s], ow[s]
    for l in range(len(top)):
        gs = np.flatnonzero((level == l) & (n > 0))
        if not len(gs): continue
        k = np.isin(ow, gs); t = np.r_[lo[k], hi[k]]; g = np.searchsorted(gs, np.r_[ow[k], ow[k]]); d = np.r_[np.ones(k.sum()), -np.ones(k.sum())]; o = np.argsort(t, kind="stable"); t = t[o]
        N = np.zeros((len(t) + 1, len(gs))); N[np.arange(1, len(t) + 1), g[o]] = d[o]; c = top[l] - (n[gs] - np.cumsum(N, 0)).max(1); ev.append(t); dv.append(np.diff(c)); 
    t = np.concatenate(ev); d = np.concatenate(dv); o = np.argsort(t, kind="stable"); t = np.r_[0, t[o], end]; c = np.r_[0, np.cumsum(d[o])]; gap = np.diff(t); c = np.where(gap > 1e-6, c, np.inf)
    i = int(np.argmin(c))
    if c[i] >= big / 2: return None
    best = c[i]; i = int(np.argmax(np.where(np.abs(c - best) < .5, gap, 0))); s = (t[i] + t[i + 1]) / 2; block = (lo <= s) & (hi >= s); hit = np.bincount(ow[block], minlength=len(n)); lay = np.full(len(top), -1)
    for l in range(len(top)):
        gs = np.flatnonzero((level == l) & (n > 0))
        if len(gs): lay[l] = gs[np.argmax(n[gs] - hit[gs])]
    gone = sorted(set(ids[block & np.isin(ow, lay)].tolist())); loss = int(top.sum() - n[lay[lay >= 0]].sum() + len(gone)); assert loss == round(best), (loss, best)
    return dict(state="exact", loss=loss, start=float(s), room=float(gap[i]), layout=lay.tolist(), removed=gone)
