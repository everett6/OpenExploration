"""Collect all 840 cases into Data/catalog.json and write the viewer's data scripts. Usage: export.py [tables ID ...]  (tables writes CSV.gz files).
A layout is stored once: ordered groups [level, height, tilt, p, q, f, node offset, phase offset, count, has mask, name] plus the occupied bits."""
import base64, collections, gzip, hashlib, io, json, os, subprocess, sys
from pathlib import Path
import numpy as np
import datetime as dt
from data import DATA, EPOCH, FR, JD, SITES, roster, tracks
from attempts import COUNTRY, FULL, attempts
import families as F, regional as G
from patterns import R, MU, THETA0
from run_short import PATHS

VIEW = DATA.parent / "Visualization"; b64 = lambda b: base64.b64encode(b).decode()
RULES = {1: "Spacing only", 2: "One opening each way in 72 h", 3: "One opening each way every day", 4: "Some site always open, each way", 5: "Plus a daily opening at every site", 6: "Separate sites", 7: "One common site"}
NAMES = dict(regional="Recurring access", short="Short access", ring="Single ring", reference="References", inclination="Inclinations", waiting="Waiting", outage="Outages", altitude="Altitude", direction="One direction", network="Networks", duration="Duration", cutoff="Cutoffs", backup="Backups")
INCL = {1: "Polar only", 2: "All 92 tilts", 3: "Near-polar at 500 km", 4: "Polar at 500 km", 5: "Six published tilts", 6: "Mixed low, high and polar", 7: "Mixed, always seen from both poles"}
clear = {}


def mask(grid, g, support, gone):
    """Occupied bits of one menu pattern."""
    _, m, off, first = F.grid(grid); a, b = off[g], off[g + 1]
    if grid == "wide":
        if "wide" not in clear: clear["wide"] = np.unpackbits(np.load(F.S / "wide_clear.npy"), count=off[-1]).astype(bool)
        k = clear["wide"][a:b].copy()
    else: k = np.asarray(first[a:b]) > support
    x = gone[(gone >= a) & (gone < b)] - a; assert k[x].all(); k[x] = False; return k


def layout(d):
    """(groups, bits) of a case record, or None."""
    if "capacity" not in d: return None
    out, bits = [], []
    def put(l, h, i, p, q, f, O, U, k, name=""):
        n = int(k.sum()) if k is not None else p * q
        if n: out.append([int(l), round(float(h), 9), float(i), int(p), int(q), int(f), O, U, n, int(n < p * q), name]); bits.append(np.packbits(k, bitorder="little").tobytes() if n < p * q else b"")
    gone = np.array(sorted(d.get("removed", [])), int)
    if d["grid"] == "ring":
        k = np.load(F.S / "first_ring.npy") > d["support"]; k[gone] = False; put(0, 500, 53, 1, 1440, 0, 0., 0., k)
    elif d["grid"] == "custom":
        z = np.load(F.OUT / d["masks"]) if "masks" in d else None; hs = sorted({g[0] for g in d["groups"]}); lv = (lambda h: round((h - 500) * 74 / 1500)) if z else hs.index if len(hs) < 100 else lambda h: int(h - 650)
        for j, g in enumerate(d["groups"]):
            h, i, p, q, f, O, U = g[:7]; put(lv(h), h, i, p, q, f, O, U, None if z is None else np.unpackbits(z[f"arr_{j}"], bitorder="little", count=int(p * q)).astype(bool), g[7] if len(g) > 7 else "")
    else:
        m = F.grid(d["grid"])[1]
        for l, g in enumerate(d["layout"]):
            if g >= 0: put(l, *m[g], 0., 0., mask(d["grid"], g, d["support"], gone))
    assert sum(g[8] for g in out) == d["capacity"], (d.get("id"), sum(g[8] for g in out), d["capacity"]); return out, b"".join(bits)


def title(c):
    f = c["family"]; D = f'{c["D"]} km' if "D" in c else ""; r = f'{len(roster(c["roster"]))} sites' if "roster" in c else ""; w = f'{c["w"]} s' if "w" in c else ""
    way = {"in": "inward", "out": "outward", "common": "both ways", "spacing": "spacing only"}
    if f == "regional": return f'C{c["rule"]}, {D}, {r}, {w}'
    if f == "short": return {"short_empty": "Empty sky", "short_traffic": "Traffic only"}.get(c["id"]) or f"{D}, " + (f'one {way[c["dir"]]} opening, {w}' if "dir" in c else {"continuous": "always one way open", "rolling": "30 s each way every 180 s", "both": "always open and every 180 s"}[c["rule"]])
    if f == "ring": return ["Full ring", "After 10 s spacing checks", "After traffic screening", "Always one path open", "Always open, plus 30 s every 180 s"][c["stage"] - 1] if c["stage"] != 3 else "Traffic screened, one opening"
    if f == "inclination": return INCL[c["study"]]
    if f == "reference": return {"mean": "44° illustration, 1,350 heights", "repeated": "98.186° illustration, 1,350 heights", "90eq": "90° ring, spacing of exactly 1° allowed"}.get(c["item"], f'{c["item"]}° lattice at 700 km')
    if f in ("waiting", "outage"): return f"{D}, {r}, {w} window" + (", one center closed" if f == "outage" else "")
    if f == "altitude": return f'C{c["rule"]}, {D}, from {c["low"]} km up'
    if f == "direction": return f'{D}, {r}, one {way[c["dir"]]} opening'
    if f == "network": return {"three": "3 sites", "countries": "China, Russia and US sites", "historical": "All 35 sites"}[c["net"]] + f', {"either way" if c["choice"] == "either" else "both ways"}, every {c["hours"]} h'
    if f == "duration": return f'{c["support"]:,} s' + (f', short grid, {way[c["dir"]]}' if "dir" in c else "")
    if f == "cutoff": return f'{c["support"]:,} s, ' + {"full": "full cohort", "at_or_before": "files dated at or before the start", "before": "files dated before the start"}[c["cohort"]]
    return f"{D}, {r}, two centers each way"


def evidence(c, d, s):
    up = d["c1"] - d.get("floor", 0) if "c1" in d else None
    if s == "exact": return "Proven maximum for the offered pattern menu and inputs."
    if s == "bounded": return f"Valid layout. No layout from this menu can exceed {up:,}, so the true maximum is between the two numbers."
    if s == "infeasible": return "Existing traffic alone already breaks this rule, so no number of additions satisfies it."
    return d.get("reason") or d.get("note") or {"illustrative": "Geometric illustration. No traffic or access rule applies.", "feasible": "Valid layout; not proven to be the largest."}.get(s, "Not run yet. This says nothing about feasibility.")


def cases():
    """Catalog row and record of every case."""
    for D, r, k, w in G.CASES:
        c = dict(id=f"D{D}_r{r}_C{k}_w{w}", family="regional", D=D, roster=r, rule=k, w=w); f = G.name((D, r, k, w))
        d = json.loads(f.read_text()) if f.exists() else dict(state="pending"); d.pop("D", None); d.pop("w", None); d.pop("rule", None); d.pop("roster", None); yield c, c | dict(grid="regional", support=F.TR) | d
    for i, c in F.CASES.items(): f = F.OUT / f"{i}.json"; yield c, json.loads(f.read_text()) if f.exists() else c | dict(state="pending")


def build():
    rows, done, V = [], {}, VIEW / "layouts"; V.mkdir(parents=True, exist_ok=True); size = 0
    for c, d in cases():
        s = d["state"]; x = layout(d); key = None
        if s == "feasible" and "c1" in d and c["family"] in ("regional", "short", "ring", "inclination", "altitude", "direction", "network", "backup"): s = "bounded"
        if x:
            head = json.dumps(x[0], separators=(",", ":")); key = hashlib.sha256(head.encode() + x[1]).hexdigest()[:16]
            if key not in done: done[key] = 1; t = f'OE.layout("{key}",{head},"{b64(gzip.compress(x[1], 9, mtime=0)) if x[1] else ""}");\n'; (V / f"{key}.js").write_text(t); size += len(t)
        reg = d.get("grid") == "regional" or c["family"] in ("regional", "waiting", "outage", "altitude", "direction", "network", "backup", "cutoff") or c["family"] == "duration" and "short" not in c["id"]
        clock = "regional" if reg else "none" if c["family"] == "reference" else "ring" if c["family"] == "ring" else "short"; n = d.get("capacity"); sites = F.NETS[c["net"]] if "net" in c else roster(c["roster"]) if "roster" in c else [] if not reg else roster(0)
        row = dict(id=c["id"], family=c["family"], title=title(c), status=s, count=n, upper=d["c1"] - d.get("floor", 0) if s == "bounded" else n if s == "exact" else None, spacing=d.get("c1"), layout=key, file=f'tables/{c["id"]}.csv.gz',
            epoch="" if clock == "none" else EPOCH.isoformat() + "Z", clock=clock, sites=sites, support=d.get("support") if d.get("support", -1) > 0 else {"regional": 262900, "short": 8780, "ring": 5780, "none": 0}[clock], evidence=evidence(c, d, s))
        for k in ("D", "roster", "rule", "w"):
            if k in c: row[k] = c[k]
        for k in ("wait", "wait_floor", "failures", "centers", "failed", "start", "conflict_free", "gaps", "gap_seconds"):
            if d.get(k) is not None: row[k] = round(d[k], 2) if isinstance(d[k], float) else d[k]
        rows.append(row)
    assert len(rows) == len({r["id"] for r in rows}) == 840 and all(r["count"] is None or r["layout"] for r in rows if r["count"] != 0)
    for f in V.glob("*.js"):
        if f.stem not in done: f.unlink()                                      # layouts this script wrote earlier that no case uses now
    n365 = attempts(365)[0]; jd = 2451545.0; T = (EPOCH - dt.datetime(2000, 1, 1, 12)).total_seconds() / 86400
    g, L = np.radians((357.529 + .98560028 * T) % 360), 280.459 + .98564736 * T; lam = np.radians(L + 1.915 * np.sin(g) + .02 * np.sin(2 * g)); eps = np.radians(23.439 - 3.6e-7 * T)
    meta = dict(epoch=EPOCH.isoformat() + "Z", theta0=THETA0, sun=[round(float(v), 6) for v in (np.cos(lam), np.cos(eps) * np.sin(lam), np.sin(eps) * np.sin(lam))], families=NAMES, rules=RULES, paths=PATHS,
        sites=[dict(name=n, country=COUNTRY[s[0]], lat=s[1], lon=s[2], days=s[3], attempts=a) for s, n, a in zip(SITES, FULL, n365)])
    out = dict(meta=meta, cases=rows); (DATA / "catalog.json").write_text(json.dumps(out, indent=1)); (VIEW / "data.js").write_text("OE.catalog(" + json.dumps(out, separators=(",", ":")) + ");\n")
    print("status", dict(collections.Counter(r["status"] for r in rows)), "| unique layouts", len(done), f"{size/1e6:.0f} MB")


def assets():
    """Map images and mean orbits of the existing objects, as scripts (a page opened from disk may not read files)."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None; raw = DATA / "raw"; im = {}; day = Image.open(raw / "day_large.jpg"); day.draft("RGB", (8192, 4096)); night = Image.new("RGB", (8192, 4096))
    for x, f in ((0, "night_west.png"), (4096, "night_east.png")): night.paste(Image.open(raw / f).convert("RGB"), (x, 0))
    for n, i, size in (("day", day, (8192, 4096)), ("night", night, (4096, 2048))): b = io.BytesIO(); i.resize(size, Image.LANCZOS).save(b, "JPEG", quality=82); im[n] = "data:image/jpeg;base64," + b64(b.getvalue())
    (VIEW / "maps.js").write_text("OE.maps(" + json.dumps(im) + ");\n")
    keep, _ = tracks(); jd0 = JD + FR
    E = []
    for _, s in keep:
        t = (jd0 - s.jdsatepoch - s.jdsatepochF) * 1440; n = s.mdot; a = (MU / (n / 60)**2)**(1 / 3); E.append([a / R, s.ecco, s.inclo, s.nodeo + s.nodedot * t, s.argpo + s.argpdot * t, (s.mo + n * t) % (2 * np.pi), n / 60, s.nodedot / 60, s.argpdot / 60])
    E = np.array(E); E[:, 3:5] %= 2 * np.pi; err = []
    for t in (0, 5400, 86400, 262900):
        a, e, i, O, w, M = (E[:, k].copy() for k in range(6)); M += E[:, 6] * t; O += E[:, 7] * t; w += E[:, 8] * t; x = M.copy()
        for _ in range(8): x -= (x - e * np.sin(x) - M) / (1 - e * np.cos(x))
        X = a * (np.cos(x) - e); Y = a * np.sqrt(1 - e * e) * np.sin(x); cw, sw, cO, sO, ci, si = np.cos(w), np.sin(w), np.cos(O), np.sin(O), np.cos(i), np.sin(i); u, v = X * cw - Y * sw, X * sw + Y * cw; P = R * np.stack([u * cO - v * ci * sO, u * sO + v * ci * cO, v * si], 1)
        T = np.array([s.sgp4(jd0, t / 86400)[1] for _, s in keep]); d = np.sqrt(((P - T)**2).sum(1)); d = d[np.isfinite(d)]; err.append(f"{t} s: {np.median(d):.0f}/{np.quantile(d, .95):.0f} km")
    print("traffic", len(E), "drawing error median/95%:", ", ".join(err)); (VIEW / "traffic.js").write_text(f'OE.traffic({len(E)},"{b64(E.astype("<f4").tobytes())}");\n')


def pattern_id(i, p, q, f, name): return (name + "." if name else "") + str((int(i) if i == int(i) else 1000 + round(10 * i)) * 10**12 + p * 10**8 + q * 10**4 + f)


def table(id):
    """Full CSV.gz of one case (page 17), written from the stored layout by the original write_csv.cpp."""
    d = {c["id"]: d for c, d in cases()}[id]; x = layout(d); f = DATA / "tables" / f"{id}.csv.gz"; f.parent.mkdir(exist_ok=True); src = Path(__file__).parent / "original/write_csv.cpp"; run = src.with_name("write_csv")
    if not run.exists() or run.stat().st_mtime < src.stat().st_mtime: t = src.with_name(f"write_csv.{os.getpid()}.tmp"); subprocess.run(["g++", "-std=c++17", "-O2", src, "-o", t, "-lz"], check=True); t.replace(run)
    groups, bits = x or ([], b""); out = [f"{'-' if d.get('family') == 'reference' else EPOCH.isoformat() + 'Z'} {len(groups)} {sum(g[8] for g in groups)}\n".encode()]; at = 0
    for l, h, i, p, q, tw, O, U, n, has, name in groups:
        size = (p * q + 7) // 8 * has; out += [f"{l} {h!r} {i!r} {p} {q} {tw} {pattern_id(i, p, q, tw, name)} {n} {O!r} {U!r} {size}\n".encode(), bits[at:at + size]]; at += size
    print(id, subprocess.run([run, f], input=b"".join(out), stdout=subprocess.PIPE, check=True).stdout.decode().strip(), f)


if __name__ == "__main__":
    if sys.argv[1:2] == ["tables"]: [table(i) for i in sys.argv[2:]]
    else: VIEW.mkdir(exist_ok=True); assets(); build()
