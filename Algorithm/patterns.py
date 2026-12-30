"""Orbit patterns (pages 05-06), grids and circular-orbit geometry (page 04). Run to self-check."""
import numpy as np

R, MU, SID = 6378.135, 398600.8, 86164.0
RISE = 0.58  # vertical speed of the spacecraft, km/s: 1,850 km in the 3,205 s of a Hohmann transfer. After a change, delete Data/screen and rebuild.
THETA0 = 2.907237437512933
# i, p, q, f, S0, S1, R0, R1, Sum
_T = """
15 338 37 56 29 31 38 39 583
15 423 28 184 3 6 17 19 695
15 879 14 32 16 22 27 32 1037
15 947 17 943 66 66 68 68 2190
15 1023 12 30 8 15 21 26 1150
15 1073 15 1067 63 65 66 67 2431
15 1097 13 33 44 45 50 51 1348
15 1297 11 31 46 55 52 59 1566
15 1314 9 744 0 2 14 16 2114
15 1643 8 226 32 34 40 42 2040
15 1789 9 893 67 74 69 74 2990
15 2081 6 1928 28 28 37 37 4160
15 2196 6 1213 35 41 43 47 3596
15 2277 6 1540 42 43 48 49 4020
15 2293 7 1143 56 62 60 65 3701
15 2385 5 852 7 7 20 20 3311
15 2489 5 1493 23 27 33 36 4121
30 215 91 135 18 37 29 44 599
30 1181 20 593 74 74 74 74 2120
30 1723 12 189 41 52 48 56 2151
30 1807 12 206 53 73 57 73 2311
30 1878 10 925 0 74 2 74 2993
30 2555 8 2513 38 40 45 47 5276
38 221 91 187 32 40 40 47 696
38 345 53 101 4 17 17 28 603
38 816 25 140 41 43 48 49 1200
38 1095 18 1049 26 31 35 39 2331
38 1159 17 1112 23 25 33 34 2441
38 1933 10 1502 18 22 29 32 3584
38 1999 12 598 71 74 72 74 2938
38 2342 9 1038 44 44 50 50 3615
38 2566 9 2014 45 70 51 71 4864
38 2584 7 1448 0 3 7 16 4103
45 304 63 290 28 35 37 43 845
45 661 34 330 36 74 44 74 1298
45 1905 10 1459 0 27 10 36 3492
53 728 25 352 0 74 0 74 1306
53 1146 16 1019 6 15 19 26 2300
53 1176 20 111 29 74 38 74 1575
53 1255 16 100 21 28 31 37 1541
53 1287 15 625 16 20 27 30 2073
60 333 65 185 71 74 72 74 934
60 607 34 294 24 70 34 71 1194
60 2128 9 1654 0 23 13 33 3920
67 588 35 282 53 74 57 74 1230
67 1071 19 154 36 52 44 56 1499
67 1115 14 256 0 2 4 16 1474
67 1351 13 1149 17 35 28 43 2703
67 1955 8 577 3 8 17 21 2656
67 2021 8 355 9 16 22 27 2525
75 383 35 317 15 19 26 29 899
75 398 44 325 74 74 74 74 1138
75 451 28 219 0 5 13 18 809
75 825 16 576 8 14 21 25 1560
75 1577 10 1022 40 73 47 73 2917
75 1587 8 1469 6 7 19 20 3191
75 1846 8 899 20 39 30 46 2963
"""
ROWS = np.array([[int(v) for v in ln.split()] for ln in _T.strip().splitlines()])


def height(grid, l):
    return 160 + 1840 * l / 74 if grid == "regional" else 500 + 1500 * l / 74


def menu(grid):
    """[(level, row, h, inc_deg, p, q, f)] for every allowed level-pattern choice, sorted by level then row."""
    a = 6 if grid == "regional" else 4
    return sorted((l, r, height(grid, l), *map(int, ROWS[r, :4]))
                  for r in range(len(ROWS)) for l in range(ROWS[r, a], ROWS[r, a + 1] + 1))


def dmin(h, inc, p, q, f):
    """Smallest full-revolution chord between mark (0,0) and every other mark."""
    k, j = np.meshgrid(np.arange(p), np.arange(q), indexing="ij")
    b, c = np.pi * k / p, np.pi * (j / q - f * k / (p * q))
    d = 2 * (R + h) * np.abs(np.cos(b) * np.sin(c) + np.cos(np.radians(inc)) * np.sin(b) * np.cos(c))
    d[0, 0] = np.inf
    return d.min()


if __name__ == "__main__":
    assert len(ROWS) == 57 and (ROWS[:, :8].sum(1) == ROWS[:, 8]).all()
    assert ROWS[:29, :8].sum(0).tolist() == [663, 40472, 575, 21060, 933, 1151, 1160, 1344]
    assert ROWS[29:, :8].sum(0).tolist() == [1659, 36189, 590, 19117, 672, 1123, 907, 1305]
    for g, n, marks in (("short", 726, 13_656_139), ("regional", 639, 11_958_560)):
        m = menu(g)
        assert len(m) == n and sum(x[4] * x[5] for x in m) == marks
        sep = min(dmin(*x[2:]) for x in m)
        assert sep > 20
        best = {}
        for x in m:
            best[x[0]] = max(best.get(x[0], 0), x[4] * x[5])
        print(g, "choices", n, "marks", marks, "min separation km", round(sep, 5), "empty-sky maximum", sum(best.values()))
        if g == "short":
            assert sum(best.values()) == 1_650_959
    print("all pattern checks pass")
