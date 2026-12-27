"""Page 10: replay all 64 subsets of the two-site example against the interval code. Run directly."""
from itertools import product
import numpy as np
import engine as E
import access as A

A.H = 60.0; A.DAY = 1e9                                                        # one 60 s record, daily rule off
fake = type("C", (), {"ns": 2, "bg": np.empty(0, E.HIT)})()
def hits(keep):  # site 0 = A, 1 = B; dir 0 inward, 1 outward
    v = [(i, 0, 1, 0, 9., 15.) for i in (1, 2) if keep[i - 1]] + [(i, 1, 0, 0, 18., 25.) for i in (3, 4) if keep[i - 1]]
    return np.array(v, E.HIT)
for w, want7 in ((30., 4), (0., 6)):
    top = {r: max(sum(k) for k in product((0, 1), repeat=6) if not len(A.failures(fake, hits(k), r, w)[0])) for r in (6, 7)}
    assert top == {6: 6, 7: want7}, (w, top)
u = A.union(np.array([0., 2., 5.]), np.array([2., 3., 6.])); assert u.tolist() == [[0, 3], [5, 6]]            # touching ends join
assert A.common([np.array([[0., 2.]]), np.array([[2., 4.]])]).tolist() == [[2, 2]]                                # contact at an endpoint counts
print("64-subset example, endpoint and merging checks pass")
