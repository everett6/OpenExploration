"""Local search for large access problems. Each row lists alternative sets of marks; at least one set per row must be fully removed.
Repeatedly frees the choices inside a random stretch of time and re-solves that stretch exactly, keeping everything else. Run to self-check."""
import time
from collections import Counter
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import coo_array


def pick(rows, extra, limit=1.0, most=12):
    """Cheapest alternative per row when the marks in extra are free: (choices, solved to optimality)."""
    zi, cols, I, J, V, lb = {}, {}, [], [], [], []; opts = []
    for r in rows:
        a = sorted(((x - extra, x) for x in r), key=lambda p: len(p[0]))[:most]; opts.append(a)
        if a[0][0]:
            for d, _ in a: zi.setdefault(d, len(zi))
    if not zi: return [a[0][1] for a in opts], True
    nz = len(zi)
    for d, z in zi.items():
        for m in d: I += [len(lb)] * 2; J += [nz + cols.setdefault(m, len(cols)), z]; V += [1., -1.]; lb.append(0.)
    for a in opts:
        if a[0][0]: I += [len(lb)] * len(a); J += [zi[d] for d, _ in a]; V += [1.] * len(a); lb.append(1.)
    n = nz + len(cols); c = np.r_[np.full(nz, 1e-6), np.ones(len(cols))]
    s = milp(c, constraints=LinearConstraint(coo_array((V, (I, J)), shape=(len(lb), n)).tocsr(), lb, np.inf), integrality=np.r_[np.ones(nz), np.zeros(len(cols))], bounds=Bounds(0, 1), options=dict(time_limit=limit))
    if s.x is None: return None, False
    out = set(extra).union(*(d for d, z in zi.items() if s.x[z] > .5)); return [next(x for d, x in a if d <= out) for a in opts], s.status == 0


def improve(rows, when, start, deadline, seed=1, step=None):
    """Lower the number of removed marks from a start set that satisfies every row. Returns the best set (always satisfies every row)."""
    rng = np.random.default_rng(seed); o = np.argsort(when, kind="stable"); rows = [rows[i] for i in o]; n = len(rows)
    ch = [min((x for x in r if x <= start), key=len) for r in rows]; cnt = Counter(m for x in ch for m in x); size = min(step or 150, n)
    while time.time() < deadline:
        i = int(rng.integers(-size // 2, n)); w = range(max(i, 0), min(i + size, n)); t = time.time()
        for j in w: cnt.subtract(ch[j])
        near = {m for j in w for x in rows[j] for m in x}; free = {m for m in near if cnt[m] > 0}; old = set().union(*(ch[j] for j in w)) - free
        new, best = pick([rows[j] for j in w], free, max(.5, min(3, deadline - time.time())))
        if new is not None and len(set().union(*new) - free) <= len(old):
            for j, x in zip(w, new): ch[j] = x
        for j in w: cnt.update(ch[j])
        t = time.time() - t; size = max(20, int(size * .7)) if not best or t > 2 else min(n, int(size * 1.15) + 1) if t < .5 else size
        if size == n and best and len(w) == n: break                           # whole problem solved with the offered alternatives
    return {m for m, k in cnt.items() if k > 0}


if __name__ == "__main__":
    rng = np.random.default_rng(3); gaps = 0
    for _ in range(40):
        rows = [frozenset(frozenset(rng.choice(30, rng.integers(1, 4), replace=False).tolist()) for _ in range(4)) for _ in range(25)]; rows = list(rows); when = np.arange(25.)
        exact = len(set().union(*pick(rows, set(), 20)[0])); got = improve(rows, when, set(range(30)), time.time() + .4, step=8); assert all(any(x <= got for x in r) for r in rows); assert len(got) >= exact; gaps += len(got) > exact
    print("local search valid on 40 random problems; missed the minimum in", gaps)
