"""Zip the offline viewer: app, maps, scripts, credits, orbit indexes and a hash manifest. Usage: package.py  -> OpenExploration-viewer.zip"""
import hashlib, json, zipfile
from data import DATA
V = DATA.parent / "Visualization"; Z = DATA.parent / "OpenExploration-viewer.zip"; rows = json.loads((DATA / "catalog.json").read_text())["cases"]
need = {f"layouts/{r['layout']}.js" for r in rows if r["layout"]}; files = {str(f.relative_to(V)): f for f in sorted(V.rglob("*")) if f.is_file()}; assert need <= set(files), need - set(files)
man = "".join(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  Visualization/{n}\n" for n, f in files.items())
with zipfile.ZipFile(Z, "w", zipfile.ZIP_DEFLATED) as z:
    for n, f in files.items(): z.write(f, f"OpenExploration/Visualization/{n}")
    z.write(DATA / "catalog.json", "OpenExploration/Data/catalog.json"); z.writestr("OpenExploration/MANIFEST.sha256", man)
print(Z, len(files), "files", round(Z.stat().st_size / 1e6, 1), "MB")
