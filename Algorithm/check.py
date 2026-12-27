"""Consistency of all finished cases in Data/catalog.json: totals, bounds and order. A stricter rule can never allow more.
An impossible order between proven results is an error; between unproven ones it means a better layout is known."""
import collections, json
from data import DATA
C = json.loads((DATA / "catalog.json").read_text())["cases"]; by = {c["id"]: c for c in C}; bad, better = [], []
assert len(C) == 840 and collections.Counter(c["family"] for c in C) == dict(regional=420, short=110, ring=5, reference=11, inclination=7, waiting=80, outage=16, altitude=16, direction=40, network=12, duration=106, cutoff=15, backup=2)
for c in C:
    if c["count"] is not None and c["upper"] is not None and c["count"] > c["upper"] or c["status"] == "exact" and c["count"] is None: bad.append((c["id"], "bounds"))
R = [c for c in C if c["family"] == "regional" and c["status"] not in ("pending", "unresolved")]


def order(easy, hard):
    if easy["status"] == "infeasible" and hard["count"]: bad.append((easy["id"], "impossible but", hard["id"], "works"))
    elif easy["count"] is not None and hard["count"] is not None and hard["count"] > easy["count"]: (bad if easy["status"] == "exact" else better).append((easy["id"], easy["count"], "<", hard["id"], hard["count"]))


for a in R:
    for b in R:
        # C1 to C4 weaken into each other, C5 adds to C4, C7 implies C6 at the same window, wider windows and corridors are harder
        if a is not b and a["roster"] == b["roster"] and a["D"] <= b["D"] and a["rule"] <= b["rule"] and (a["w"] <= b["w"] or a["rule"] <= 5) and (b["rule"] >= 4 or a["rule"] == 1 or a["rule"] == b["rule"]): order(a, b)
for f, keys in (("duration", None),):
    for short in (True, False):
        L = sorted((c for c in C if c["family"] == f and ("short grid" in c["title"]) == short and "opening" not in c["title"] and c["title"].endswith(("s", "only"))), key=lambda c: c["support"]); L = [c for c in L if not short or "spacing only" in c["title"]]
        for a, b in zip(L, L[1:]): order(a, b)
print("cases", dict(collections.Counter(c["status"] for c in C))); print("errors", len(bad), *bad[:10], sep="\n  "); print("known improvements", len(better), *better[:8], sep="\n  "); assert not bad
