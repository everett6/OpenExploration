"""Orbital and deep-space launch attempts (failures included) at each launch point over the days up to 12 Dec 2026 UTC. Run to check."""
import csv, datetime as dt
from data import DATA, SITES, roster

COUNTRY = dict(zip([s[0] for s in SITES], "Algeria,Australia,Australia,Brazil,China,China,China,China,China,France (French Guiana),India,Iran,Iran,Japan,Japan,Japan,Kazakhstan,Kenya,Marshall Islands,New Zealand,Norway,Russia,Russia,Russia,Russia,Russia,South Korea,United States,United States,United States,United States,United States,United States,United States,United States".split(",")))

FULL = "Hammaguir (CIEES)|Bowen Orbital Spaceport|Woomera Test Range|Alcântara Launch Center|Hainan Commercial Space Launch Site|Jiuquan Satellite Launch Center|Taiyuan Satellite Launch Center|Wenchang Space Launch Site|Xichang Satellite Launch Center|Guiana Space Centre|Satish Dhawan Space Centre, Sriharikota|Semnan Space Center|Shahroud Launch Site|Spaceport Kii|Tanegashima Space Center|Uchinoura Space Center|Baikonur Cosmodrome|San Marco Platform|Omelek Island, Kwajalein Atoll|Rocket Lab Launch Complex 1, Māhia|Andøya Spaceport|Kapustin Yar|Plesetsk Cosmodrome|Svobodny Cosmodrome|Vostochny Cosmodrome|Yasny Launch Base|Naro Space Center|Cape Canaveral Space Force Station|Pacific Missile Range Facility, Barking Sands|Kennedy Space Center|Pacific Spaceport Complex, Alaska|Vandenberg Space Force Base, south|Starbase|Vandenberg Space Force Base, north|Wallops Flight Facility".split("|")
ALIAS = {"VSFBS": "VS", "VSFB": "V", "CCSFS": "CC"}


def table(name):
    f = open(DATA / f"raw/{name}.tsv", encoding="utf-8", errors="replace"); head = f.readline().lstrip("#").rstrip("\n").split("\t")
    return [dict(zip(head, (x.strip() for x in ln.rstrip("\n").split("\t")))) for ln in f if not ln.startswith("#")]


def attempts(days):
    """Attempts per launch point (index in SITES); a pad belongs to the nearest listed point within 0.45 degrees."""
    pads = {(p["Site"], p["Code"]): p for p in table("lp")}; site = {p["Site"]: p for p in table("sites")}; n = [0] * 35; end = dt.date(2026, 12, 12); lost = []
    for r in table("launch"):
        if r["LaunchCode"][:1] not in "OD" or r["Launch_Date"][:4] not in ("2025", "2026"): continue
        d = dt.datetime.strptime(" ".join(r["Launch_Date"].replace("?", "").split()[:3]), "%Y %b %d").date()
        if not end - dt.timedelta(days) < d <= end: continue
        if r["Platform"] not in ("-", ""): continue                            # aircraft and ships are not fixed points
        w = ALIAS.get(r["Launch_Site"], r["Launch_Site"]); p = pads.get((w, r["Launch_Pad"].rstrip("?"))) or pads.get((w, r["Launch_Pad"].split("/")[0].rstrip("?"))) or site.get(r["Launch_Site"])
        if w == "CC" or not p or "-" == p["Latitude"]: p = site.get(r["Launch_Site"])    # Cape Canaveral counts by range, other gaps use the site
        if not p or p["Latitude"] == "-": lost.append((r["Launch_Tag"], r["Launch_Site"], r["Launch_Pad"])); continue
        la, lo = float(p["Latitude"]), float(p["Longitude"])
        i = min(range(35), key=lambda i: (SITES[i][1] - la)**2 + (SITES[i][2] - lo)**2)
        if max(abs(SITES[i][1] - la), abs(SITES[i][2] - lo)) < .45: n[i] += 1
        else: lost.append((r["Launch_Tag"], r["Launch_Site"], r["Launch_Pad"]))
    return n, lost


if __name__ == "__main__":
    for d in (365, 180, 90, 30):
        n, lost = attempts(d); print(d, sum(n), sorted(i for i in range(35) if n[i]) == roster(d), len(lost), lost[:6], [(SITES[i][0], n[i]) for i in range(35) if n[i] and i not in roster(d) or not n[i] and i in roster(d)])
