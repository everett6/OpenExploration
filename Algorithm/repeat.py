"""Short-grid promises that repeat for the whole record (page 11): dynamic programs over the timeline, then checked with serve.broken().
A mark is paid for when its closure meets a time its direction must be clear. Marks paid twice make the program an upper bound on losses,
so results are valid layouts, not proven optima. Usage: repeat.py (improves Data/cases/short_D*_{continuous,rolling,both}.json)"""
import json
import numpy as np
import families as F, serve as V

STEP = 1.0; N = 5760; G = np.arange(N + 1) * STEP
DY = lambda w, l: ([([(0,), (1,)], 0., 0.)] if w != "rolling" else []) + ([([(p,)], 30., 150.) for p in (0, 1)] if w != "continuous" else [])


def costs(bg, mk):
    """new[d][i]: closures starting in (G[i], G[i+1]]; live[d][i]: closures covering G[i]; bad[d]: prefix count of cells traffic blocks."""
    new, live, bad = [], [], []
    for d in (0, 1):
        r = mk[mk["path"] == d]; h = bg[bg["path"] == d]; a = np.clip(np.ceil(r["lo"]).astype(int), 0, N); b = np.clip(np.floor(r["hi"]).astype(int), -1, N)
        s = np.bincount(np.maximum(a, 1) - 1, weights=(r["lo"] > 0), minlength=N + 1); L = np.zeros(N + 2); np.add.at(L, a[a <= b], 1); np.add.at(L, b[a <= b] + 1, -1)
        x = np.zeros(N + 2); np.add.at(x, np.clip(np.floor(h["lo"]).astype(int), 0, N), 1); np.add.at(x, np.clip(np.ceil(h["hi"]).astype(int), 0, N) + 1, -1)
        new.append(np.r_[0, np.cumsum(s)]); live.append(np.cumsum(L)[:N + 1]); bad.append(np.r_[0, np.cumsum(np.cumsum(x)[:N + 1] > 0)])
    return new, live, bad


def seg(C, d, i, j):
    """Cost of keeping direction d clear on [G[i], G[j]] (arrays allowed)."""
    new, live, bad = C; c = live[d][i] + new[d][j] - new[d][i]; return np.where(bad[d][j + 1] - bad[d][i] > 0, np.inf, c)


def alternate(C, rolling):
    """Segments of alternating direction covering the record. Rolling: every segment 30..120 s so each direction keeps its promise."""
    lo, hi = (30, 120) if rolling else (1, N); best = np.full((2, N + 1), np.inf); prev = np.zeros((2, N + 1), int); best[:, 0] = 0
    for j in range(1, N + 1):
        for d in (0, 1):
            i = np.arange(max(0, j - hi), j - (lo if j < N or not rolling else 1) + 1)
            if len(i): c = best[1 - d][i] + seg(C, d, i, j); k = int(np.argmin(c)); best[d][j], prev[d][j] = c[k], i[k]
    d = int(np.argmin(best[:, N])); j = N; out = []
    if not np.isfinite(best[d][N]): return None
    while j > 0: i = prev[d][j]; out.append((d, G[i], G[j])); j = i; d = 1 - d
    return out


def windows(C, d):
    """30 s windows with starts at most 150 s apart, first by 150 s, last from 5,580 s."""
    s = np.arange(N - 29); c = seg(C, d, s, s + 30); best = np.where(s <= 150, c, np.inf); prev = np.full(len(s), -1)
    for i in s[1:]:
        a = max(0, i - 150); k = a + int(np.argmin(best[a:i])); v = best[k] + c[i]
        if v < best[i]: best[i], prev[i] = v, k
    i = 5580 + int(np.argmin(best[5580:])); out = []
    while i >= 0: out.append((d, float(i), i + 30.)); i = prev[i]
    return out


def finish(bg, mk, plan, promises):
    """Marks the plan removes, then put back every one that no promise needs gone."""
    gone = set()
    for d, a, b in plan: gone |= set(mk["id"][(mk["path"] == d) & (mk["lo"] <= b) & (mk["hi"] >= a)].tolist())
    ok = lambda g: not any(len(V.broken(np.concatenate([bg, mk[~np.isin(mk["id"], list(g))]]), p, F.HS)) for p in promises)
    if not ok(gone): return None
    def back(block):                                                           # halving finds most restorable marks quickly
        nonlocal gone
        if ok(gone - set(block)): gone -= set(block)
        elif len(block) > 1: back(block[:len(block) // 2]); back(block[len(block) // 2:])
    order = sorted(gone); [back(order[i:i + 16]) for i in range(0, len(order), 16)]; return sorted(gone)


def one(D):
    n, top, fix = F.spacing("short", F.TS); bg, mk, ow = F.axis(D); mk = mk[np.isin(ow, fix)]; C = costs(bg, mk); out = {}
    for w in ("both", "continuous", "rolling"):
        P = DY(w, D); plans = [alternate(C, True)] + ([alternate(C, False)] if w == "continuous" else []) + ([windows(C, 0) + windows(C, 1)] if w == "rolling" else [])
        got = [g for g in (finish(bg, mk, p, P) for p in plans if p) if g is not None]; f = F.OUT / f"short_D{D}_{w}.json"; r = json.loads(f.read_text())
        if got and r["state"] != "infeasible":
            g = min(got, key=len)
            if r.get("loss") is None or len(g) < r["loss"]: r |= dict(state="feasible", how="timeline program", loss=len(g), capacity=r["c1"] - len(g), layout=fix.tolist(), removed=g); f.write_text(json.dumps(r))
        out[w] = (r["state"], r.get("loss"), r.get("floor_offered"), [len(g) for g in got])
    return D, out


if __name__ == "__main__":
    from multiprocessing import get_context
    with get_context("fork").Pool(3) as p:
        for r in p.imap_unordered(one, [5, 10, 20]): print(*r, flush=True)
