"""Section 3.4 of the paper: longest departure interval one proposed satellite blocks, against 2L/v (L = D/2 + 5.01 km, v = RISE)."""
import numpy as np
from access import DS, H
from capacity import S
from patterns import MU, R, RISE, SID
f = np.load(S / "marks.npy", mmap_mode="r"); top = np.zeros(4); n = 0
for i in range(0, len(f), 2_000_000):
    h = f[i:i + 2_000_000]; h = h[(h["lo"] > 0) & (h["hi"] < H) & (h["ic"] < 4)]; n += len(h); np.maximum.at(top, h["ic"], h["hi"] - h["lo"])
u = (MU / (R + 2000))**.5 - 2 * np.pi * (R + 2000) / SID   # slowest sideways speed of a satellite past the rotating path; its motion adds the 1/u term
low = np.array([2 * (D / 2 + 5.01) / RISE for D in DS]); want = low * (1 + (RISE / u)**2)**.5
print(n, "intervals; longest", top.round(2), "2L/v", low.round(2), "with sideways motion", want.round(2)); assert (abs(top - want) < .05).all()
