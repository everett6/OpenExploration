"""Compare the fast contact engine with brute force. Run: test_engine.py screen|marks SEED (one small slice per seed)."""
import sys
import numpy as np
from patterns import R, MU, SID
from data import tracks, site_array, JD, FR
import engine as E

SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 1
rng = np.random.default_rng(SEED)


def all_marks(row, t):
    h, inc, p, q, f = row; p, q, f = int(p), int(q), int(f); r = R + h
    k, j = np.divmod(np.arange(p * q), q); Om = 2*np.pi*k/p; u = 2*np.pi*(j/q - f*k/(p*q)) + np.sqrt(MU/r**3)*t; i = np.radians(inc)
    return r*np.stack([np.cos(Om)*np.cos(u)-np.sin(Om)*np.sin(u)*np.cos(i), np.sin(Om)*np.cos(u)+np.cos(Om)*np.sin(u)*np.cos(i), np.sin(u)*np.sin(i)], 1)


def test_screen():
    m, off = E.tables("regional"); n = 121; s0 = 0 if SEED % 2 else 26170; T0 = s0 * 10.; t = T0 + np.arange(n) * 10.  # even seeds: final 20 minutes
    sats = [s for _, s in tracks()[0] if 540 < (MU/(s.no_kozai/60)**2)**(1/3) - R < 565][::700][:6]
    X = np.array([np.hstack(s.sgp4_array(np.full(n, JD), FR + t/86400)[1:]) for s in sats])
    full = np.full((len(X), s0 + n, 6), np.nan); full[:, s0:] = X
    first = np.full(off[-1], np.inf); E.screen(full, 10., 15., m, off, first)
    ts = np.arange(0, 1200, .5); tot = 0
    for g in np.flatnonzero(abs(m[:, 0] - 552) < 40)[SEED % 4::4]:
        best = np.full(off[g+1]-off[g], np.inf); when = best.copy()
        for x in ts:
            i = min(int(x//10), n-2); u = x/10-i; A, B = X[:, i], X[:, i+1]
            Y = (2*u**3-3*u*u+1)*A[:, :3]+(u**3-2*u*u+u)*10*A[:, 3:]+(3*u*u-2*u**3)*B[:, :3]+(u**3-u*u)*10*B[:, 3:]
            M = all_marks(m[g], T0 + x)
            d = np.sqrt(((M[None]-Y[:, None])**2).sum(2)).min(0); when = np.where((d <= 15) & np.isinf(when), T0 + x, when); best = np.minimum(best, d)
        fast = np.isfinite(first[off[g]:off[g+1]]); tot += fast.sum()
        assert not (~fast & (best <= 15)).any(), "missed contact"
        assert (best[fast] < 19).all(), "false contact"
        hit = np.isfinite(when); dt = when[hit]-first[off[g]:off[g+1]][hit]; assert ((dt >= -1e-6) & (dt < 3)).all()
    print("screen vs brute force ok, contacts:", tot)


def test_marks():
    m, off = E.tables("regional"); S = site_array(); cs = [7.51, 10.01, 15.01, 30.01]; seen = checked = 0
    for g in rng.choice(len(m), 1):
        row = m[g]; q = int(row[3]); N = off[g+1]-off[g]; hits = E.marks(row, 0, np.ones(N, np.uint8), S)
        def near(h, d):  # smallest separation on departure d, vehicle age near the layer
            a0 = 2*(row[0]-155) if h["dir"] else 2*(2005-row[0]); a = np.clip(np.linspace(a0-65, a0+65, 2601), 0, 3700)
            return min(E.probe(row, *divmod(int(h["id"]), q), S[h["site"]], d, x, h["dir"]) for x in a)
        inner, hits = hits[hits["ic"] > 3], hits[hits["ic"] < 4]; key = lambda x, i: set(zip(x["id"], x["site"], x["dir"], x["ic"] - i)); assert key(inner, 4) <= key(hits, 0)
        for h in rng.choice(hits, 12):
            c = cs[h["ic"]]; assert near(h, (h["lo"]+h["hi"])/2) <= c + 1e-6
            for d in (h["lo"]-.2, h["hi"]+.2):
                if 0 <= d <= 259200:
                    others = (hits["id"] == h["id"]) & (hits["site"] == h["site"]) & (hits["dir"] == h["dir"]) & (hits["ic"] == h["ic"]) & (hits["lo"] <= d) & (hits["hi"] >= d)
                    assert others.any() or near(h, d) > c, (h, d)
            checked += 1
        for _ in range(40):  # completeness on random departures
            d = rng.uniform(0, 259200); s = rng.integers(len(S)); dr = rng.integers(2)
            for a in np.arange(0, 3700.1, .5)[abs((155+.5*np.arange(0, 3700.1, .5) if dr else 2005-.5*np.arange(0, 3700.1, .5))-row[0]) <= 30][::2]:
                r = R+(155+.5*a if dr else 2005-.5*a); lon = S[s, 1]+S[s, 2]+2*np.pi*(d+a)/SID; la = S[s, 0]
                V = r*np.array([np.cos(la)*np.cos(lon), np.cos(la)*np.sin(lon), np.sin(la)])
                for i in np.flatnonzero(((all_marks(row, d+a)-V)**2).sum(1) <= 30.01**2):
                    k = hits[(hits["id"] == i) & (hits["site"] == s) & (hits["dir"] == dr) & (hits["ic"] == 3)]
                    assert ((k["lo"] <= d) & (k["hi"] >= d)).any(), "missed blocker"; seen += 1
    print("crossing vs brute force ok, intervals:", checked, "random contacts found:", seen)


if __name__ == "__main__":
    dict(screen=test_screen, marks=test_marks)[sys.argv[1]]()
