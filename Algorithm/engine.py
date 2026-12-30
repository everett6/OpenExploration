"""ctypes wrapper around engine.cpp."""
import ctypes as C, os, subprocess
from pathlib import Path
import numpy as np
from patterns import menu, RISE

_d = Path(__file__).resolve().parent
_so, _src = _d / "libcontact.so", [_d / "engine.cpp", _d / "patterns.py", *(_d / "original").glob("*project.*"), *(_d / "original").glob("*.hpp")]
if not _so.exists() or _so.stat().st_mtime < max(f.stat().st_mtime for f in _src):
    t, o = _d / f"libcontact.{os.getpid()}.tmp", _d / f"project.{os.getpid()}.o"    # renamed when finished: another program may be loading the old one
    g = ["g++", "-O3", f"-DRISE={RISE}", "-march=native", "-std=c++17", "-fPIC", "-ffp-contract=off"]  # the proven intervals need plain IEEE arithmetic
    subprocess.run([*g, "-c", _d / "original/project.cpp", "-o", o], check=True); subprocess.run([*g, "-shared", _d / "engine.cpp", o, "-o", t], check=True); o.unlink(); t.replace(_so)
L = C.CDLL(str(_so))
HIT = np.dtype([("id", "i4"), ("site", "i4"), ("dir", "i4"), ("ic", "i4"), ("lo", "f8"), ("hi", "f8")])
P = lambda a: a.ctypes.data_as(C.c_void_p)
L.back.restype = L.catalog.restype = L.marks.restype = L.fixed.restype = C.c_int64
L.probe.restype = C.c_double


def tables(grid):
    """float menu rows (h, inc, p, q, f) and first-mark offsets."""
    m = np.array([x[2:] for x in menu(grid)], float)
    return m, np.r_[0, np.cumsum(m[:, 2] * m[:, 3])].astype(np.int64)


def screen(X, dt, lim, m, off, first):
    X = np.ascontiguousarray(X, float)
    L.screen(P(X), X.shape[0], X.shape[1], C.c_double(dt), C.c_double(lim), P(m), P(off), len(m), P(first))


def _hits(call, cap=1 << 16):
    while True:
        out = np.empty(cap, HIT); n = call(out, cap)
        if n < 0: raise ArithmeticError("original project.cpp refused an arc")
        if n <= cap: return out[:n].copy()
        cap = n


def back(X, ids, dt, sites, cs):
    X, ids, cs = np.ascontiguousarray(X, float), np.asarray(ids, np.int32), np.asarray(cs, float)
    return _hits(lambda o, c: L.back(P(X), P(ids), X.shape[0], X.shape[1], C.c_double(dt), P(sites), len(sites), P(cs), len(cs), P(o), C.c_int64(c)))


def catalog(X, ids, deg, gmst):
    """Existing objects at D = 5, 10, 20, 50 km from 10 s knots, whole microseconds as seconds: ic 0-3 outer, 4-7 inner."""
    X, ids, deg = np.ascontiguousarray(X, float), np.asarray(ids, np.int32), np.ascontiguousarray(deg, float)
    return _hits(lambda o, c: L.catalog(P(X), P(ids), X.shape[0], X.shape[1], P(deg), C.c_double(gmst), len(deg), P(o), C.c_int64(c)))


def clock(h, age, low, spin):
    """Regional default: 259200, 1850/RISE, 155, 2 pi/86164. Short grid: 5760, 1510/RISE, 495, 0."""
    L.clock_(*map(C.c_double, (h, age, low, spin)))


def marks(row, base, ok, sites):
    """Added satellites at D = 5, 10, 20, 50 km, ic as in catalog()."""
    ok, row = np.ascontiguousarray(ok, np.uint8), np.ascontiguousarray(row, float)
    return _hits(lambda o, c: L.marks(P(row), C.c_int64(base), P(ok), P(sites), len(sites), P(o), C.c_int64(c)))


def fixed(row, base, ok, sites, cs):
    """Short grid: lines fixed in space, any distance limits."""
    ok, cs, row = np.ascontiguousarray(ok, np.uint8), np.asarray(cs, float), np.ascontiguousarray(row, float)
    return _hits(lambda o, c: L.fixed(P(row), C.c_int64(base), P(ok), P(sites), len(sites), P(cs), len(cs), P(o), C.c_int64(c)))


def probe(row, k, j, site, d, a, dr):
    return L.probe(P(np.ascontiguousarray(row, float)), int(k), int(j), P(np.ascontiguousarray(site, float)), int(dr), C.c_double(d), C.c_double(a))
