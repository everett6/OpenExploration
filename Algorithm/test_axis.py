"""Short-grid line (+x, fixed in space) against brute force. Run: test_axis.py SEED"""
import sys
import numpy as np
from patterns import R, RISE
import engine as E
from test_engine import all_marks

rng = np.random.default_rng(int(sys.argv[1])); E.clock(5760, 1510 / RISE, 495, 0); m, off = E.tables("short"); X = np.zeros((1, 3)); cs = [7.51, 10.01, 15.01, 30.01]; seen = 0
for g in rng.choice(len(m), 6):
    N = off[g + 1] - off[g]; hits = E.fixed(m[g], 0, np.ones(N, np.uint8), X, cs); h0 = m[g, 0]
    for d in rng.uniform(0, 5760, 25):
        for dr in (0, 1):
            a0 = (h0 - 495) / RISE if dr else (2005 - h0) / RISE; low = np.full(N, np.inf)
            for a in np.arange(max(0, a0 - 62), min(1510 / RISE, a0 + 62), .5):
                x = all_marks(m[g], d + a); x[:, 0] -= R + (495 + RISE * a if dr else 2005 - RISE * a); low = np.minimum(low, np.sqrt((x * x).sum(1)))
            for ic, c in enumerate(cs):
                k = hits[(hits["dir"] == dr) & (hits["ic"] == ic) & (hits["lo"] <= d) & (hits["hi"] >= d)]["id"]
                assert set(np.flatnonzero(low <= c)) <= set(k), "missed"; assert (low[k] < c + 2.2).all(), "false"; seen += len(k)
print("short line vs brute force ok, contacts:", seen)
