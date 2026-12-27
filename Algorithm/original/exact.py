"""Functions copied from the original solve.py, ranks.py and verify.py. Only the imports and the two check helpers around them are new."""
import warnings
from array import array
from collections import defaultdict
import numpy as np
from scipy.optimize import milp, Bounds, LinearConstraint
from scipy.sparse import coo_matrix

H, D, W = 259200_000000, 86400_000000, 30_000000


def require(ok, message):
    if not ok: raise ValueError(message)


check = require
def log(*args): pass


# Ten/feasible/solve.py
def load_ranked(path,extra):
    rows=set()
    pool={}
    with path.open() as f:
        for line in f:
            _,*specs=line.split()
            row=[]
            for spec in specs:
                if spec not in pool:pool[spec]=tuple(map(int,spec.split(',')))
                g=pool[spec]
                if row and extra>=0 and len(g)>len(row[0])+extra:break
                row.append(g)
            assert row and all(row)
            rows.add(tuple(row))
    return sorted(rows)


def eliminate(rows):
    """Drop any row implied by a retained, stronger row.

    A term permits every row containing a subset of itself. Intersect those
    permitted row sets across all terms of a row to find its implications.
    """
    postings=defaultdict(list)
    for k,row in enumerate(rows):
        for g in row:postings[g].append(k)
    first=defaultdict(list)
    subset_rows={}
    for g,idx in postings.items():first[g[0]].append((g,idx))
    for g,idx in postings.items():
        options=set(idx)
        for i in g:
            for h,other in first[i]:
                if len(h)<len(g) and all(x in g for x in h):
                    options.update(other)
        subset_rows[g]=options
    gone=set()
    for k,row in enumerate(rows):
        if k in gone:continue
        candidates=subset_rows[row[0]].copy()
        candidates.discard(k)
        for g in row[1:]:
            if not candidates:break
            candidates.intersection_update(subset_rows[g])
        gone.update(candidates)
    return [row for k,row in enumerate(rows) if k not in gone]


def solver(rows,seconds,compress=False):
    ids=sorted({i for row in rows for g in row for i in g})
    mark={i:k for k,i in enumerate(ids)}
    n=len(ids)
    terms={}
    r,c,v,rhs=array('i'),array('i'),array('d'),array('d')
    by_first=defaultdict(list)
    for g in sorted({g for row in rows for g in row},key=lambda g:(len(g),g)):
        if len(g)==1:  # RECONSTRUCTED: original lines 123-125
            terms[g]=mark[g[0]]
            continue
        y=terms[g]=n
        n+=1
        left=set(g)
        inputs=[]
        if compress:
            parts=[h for i in g for h in by_first[i] if len(h)<len(g) and left.issuperset(h)]
            while parts and len(left)>1:
                best=max(parts,key=lambda h:len(left.intersection(h)))
                if len(left.intersection(best))<2:break
                inputs.append(terms[best])
                left.difference_update(best)
            by_first[g[0]].append(g)
        inputs.extend(mark[i] for i in sorted(left))
        for j in inputs:
            r.extend((len(rhs),len(rhs)))
            c.extend((y,j))
            v.extend((1.,-1.))
            rhs.append(0.)
    for row in rows:
        r.extend((len(rhs),)*len(row))
        c.extend(terms[g] for g in row)
        v.extend((-1.,)*len(row))
        rhs.append(-1.)
    A=coo_matrix((np.asarray(v),(np.asarray(r),np.asarray(c))),shape=(len(rhs),n)).tocsc()
    del r,c,v,terms,by_first
    cost=np.zeros(n);cost[:len(ids)]=1
    log('matrix',A.shape,A.nnz,'marks',len(ids))
    if not seconds:return None
    with warnings.catch_warnings():
        warnings.simplefilter('ignore')
        result=milp(cost,integrality=cost,bounds=Bounds(0,1),
            constraints=LinearConstraint(A,-np.inf,np.asarray(rhs)),
            options={'time_limit':seconds,'mip_rel_gap':0.,'threads':1})
    log('MILP status',result.status,'objective',result.fun,'dual',result.mip_dual_bound)
    assert result.x is not None
    return {i for i,k in mark.items() if result.x[k]>.5}


# Ten/proof/ranks.py
def network(leaf, level, price, held=(), changed=()):
    """Account for every routed network charge before issuing daily credit."""
    d = leaf["denominator"]
    marks = [d] * len(level)
    marks[0] = 0
    budgets = [q * d for q in price]
    for j in changed:
        budgets[j] = 0
    for j in held:
        budgets[j] = len(level) * d
    total = 0
    for terms, payments in leaf["rows"]:
        bill = dict(payments)
        for m, q in bill.items():
            marks[m] -= q
        peak = {}
        minimum = None
        for term in terms:
            costs = {}
            for m in term:
                if m in bill:
                    j = level[m]
                    costs[j] = costs.get(j, 0) + bill[m]
            amount = sum(costs.values())
            minimum = amount if minimum is None else min(amount, minimum)
            for j, q in costs.items():
                peak[j] = max(q, peak.get(j, 0))
        for j, q in peak.items():
            budgets[j] -= q
        total += minimum
    check(min(marks) >= 0 and min(budgets) >= 0, "Network credit exceeded")
    return total, marks, budgets


# Ten/checker/verify.py
def ranges(line, width, horizon=H):
    """Union the closed intervals of excluded beginnings on a sorted path."""
    start = end = -1
    for a, b in line:
        left, right = max(0, a - width), min(b, horizon - width)
        if left > end:
            if end >= 0:
                yield start, end
            start = left
        end = max(end, right)
    if end >= 0:
        yield start, end


def readiness(lines, width, horizon=H):
    """Count distinct blocked sites. Enter before leaving a closed endpoint."""
    events = []
    for line in lines:
        for a, b in ranges(line, width, horizon):
            events.append((a, -1))
            events.append((b, 1))
    ready = fewest = len(lines)
    runs = total = longest = 0
    since = None
    for t, change in sorted(events):
        ready += change
        fewest = min(ready, fewest)
        if ready == 0:
            since = t
            runs += 1
        elif since is not None:
            total += t - since
            longest = max(longest, t - since)
            since = None
    require(ready == len(lines) and fewest >= 0, "Unbalanced path sweep")
    return fewest, runs, total, longest


def service(data, size, width, removed, horizon=H, day=D, daily=W):
    """Check continuous joint availability and each rolling path separately."""
    require(0 <= width <= horizon and 0 < daily <= day <= horizon, "Widths")
    lines = [[] for _ in range(2 * size)]
    for a, b, path, mark in data:
        if mark not in removed:
            lines[path].append((a, b))
    for line in lines:
        line.sort()
    longest = [max((b - a for a, b in ranges(line, daily, horizon)), default=-1) for line in lines]
    paths = sum(x < day - daily for x in longest)
    both = [sorted(x + y) for x, y in zip(lines[::2], lines[1::2], strict=True)]
    fewest, runs, total, max_run = readiness(both, width, horizon)
    # Each instant lies in at least one requested interval, including H.
    # A joint interval also supplies both separate directional intervals.
    return dict(daily_paths=paths, total_paths=len(lines), worst_daily_run_us=max(longest),
                minimum_joint_sites=fewest, joint_lost_runs=runs, joint_total_loss_us=total,
                joint_longest_loss_us=max_run, feasible=(paths == len(lines) and fewest > 0))
