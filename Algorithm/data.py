"""Historical inputs: archived orbit records (page 02) and launch points (page 03)."""
import csv, datetime as dt, hashlib
from pathlib import Path
import numpy as np
from sgp4 import omm
from sgp4.api import Satrec, jday
from sgp4.propagation import gstime

DATA = Path(__file__).resolve().parent.parent / "Data"
_sums = dict(reversed(x.split()) for x in (DATA / "SHA256SUMS").read_text().splitlines())
for _f in ("raw/satcat.csv", "omm/omm_data.csv"):                               # finished cases are never recomputed, so new inputs must not mix with them
    if hashlib.sha256((DATA / _f).read_bytes()).hexdigest() != _sums.get(_f):
        raise SystemExit(f"Data/{_f} is not the file the saved results were made from. See 'New input data' in README.md.")
EPOCH = dt.datetime(2026, 12, 13, 5, 38, 35)
JD, FR = jday(2026, 12, 13, 5, 38, 35)
# name, lat, lon, shortest qualifying lookback (0 = historical only)
SITES = [("Hammaguir",30.9,-3.1,0),("Bowen",-20.0,148.1,0),("Woomera",-30.9,136.5,0),("Alcantara",-2.3,-44.4,365),
 ("Hainan Commercial",19.6,110.9,30),("Jiuquan",41.1,100.5,30),("Taiyuan",38.9,111.6,30),("Wenchang",19.6,111.0,180),
 ("Xichang",28.2,102.0,30),("Guiana",5.2,-52.8,30),("Sriharikota",13.6,80.3,90),("Semnan",35.2,53.9,0),("Shahroud",36.2,55.3,0),
 ("Kii",33.5,135.9,365),("Tanegashima",30.4,131.0,90),("Uchinoura",31.3,131.1,0),("Baikonur",46.0,63.4,30),("San Marco",-2.9,40.2,0),
 ("Omelek",9.0,167.7,0),("Mahia",-39.3,177.9,30),("Andoya",69.1,15.6,180),("Kapustin Yar",48.6,46.3,0),("Plesetsk",62.9,40.5,30),
 ("Svobodny",51.8,128.3,0),("Vostochny",51.9,128.3,30),("Yasny",51.2,59.9,0),("Naro",34.4,127.5,90),("Cape Canaveral",28.5,-80.5,30),
 ("Barking Sands",22.1,-159.8,0),("Kennedy",28.6,-80.6,90),("Alaska",57.4,-152.3,0),("Vandenberg S",34.6,-120.6,30),
 ("Starbase",26.0,-97.2,30),("Vandenberg N",34.8,-120.6,365),("Wallops",37.8,-75.5,365)]


def roster(days):  # 0 = all historical points
    return [i for i, s in enumerate(SITES) if days == 0 or 0 < s[3] <= days]


def site_array():
    th = gstime(JD + FR)
    return np.array([[np.radians(s[1]), np.radians(s[2]), th] for s in SITES])


def tracks():
    """[(norad, Satrec)] and the rejection log."""
    cat = {int(r["NORAD_CAT_ID"]): r for r in csv.DictReader(open(DATA / "raw/satcat.csv"))}
    keep, log, seen = [], [], set()
    for r in csv.DictReader(open(DATA / "omm/omm_data.csv")):
        n = int(r["NORAD_CAT_ID"]); c = cat.get(n)
        age = (EPOCH - dt.datetime.fromisoformat(r["EPOCH"])).total_seconds() / 86400
        why = None
        if n in seen: why = "duplicate"
        elif not 0 <= age <= 14: why = "element age"
        elif c and c["ORBIT_CENTER"] != "EA": why = "not Earth orbit"
        elif c and c["DECAY_DATE"] and c["DECAY_DATE"] < "2026-12-13": why = "decayed " + c["DECAY_DATE"]
        elif c and c["LAUNCH_DATE"] > "2026-12-13": why = "launched later"
        if why: log.append((n, why)); continue
        seen.add(n)
        s = Satrec(); omm.initialize(s, r); keep.append((n, s))
    return keep, log


if __name__ == "__main__":
    import collections
    k, log = tracks()
    print("theta0", gstime(JD + FR), "roster sizes", [len(roster(d)) for d in (0, 365, 180, 90, 30)])
    print("kept", len(k), "rejected", collections.Counter(w.split()[0] for _, w in log))
