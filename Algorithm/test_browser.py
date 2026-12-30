"""Browser checks of the viewer, opened from disk with all web requests blocked. Usage: python3 test_browser.py [folder with index.html] [part ...]
Needs playwright with Chromium. Writes screenshots to Data/screenshots."""
import re, sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent; A = sys.argv[1:]; V = Path(A.pop(0)).resolve() if A and "/" in A[0] else ROOT / "Visualization"; SHOT = ROOT / "Data/screenshots"; SHOT.mkdir(exist_ok=True)
ST = "OE.app.state()"


def page(b, w=1280, h=720, frag="", init=None, **k):
    c = b.new_context(viewport=dict(width=w, height=h), accept_downloads=True, **k); c.set_offline(True); g = c.new_page(); g.set_default_timeout(6000); g.bad = []
    g.on("pageerror", lambda e: g.bad.append(str(e))); g.on("console", lambda m: m.type == "error" and g.bad.append(m.text)); g.on("request", lambda r: r.url.startswith("http") and g.bad.append("web request " + r.url))
    if init: g.add_init_script(init)
    g.goto((V / "index.html").as_uri() + frag); g.evaluate("OE.ready"); g.wait_for_timeout(150); return g


def number(t): return int(re.sub(r"\D", "", t))


def layout(b):
    g = page(b); assert not g.evaluate("(a => a.filter((x, i) => a.indexOf(x) !== i))([...document.querySelectorAll('[id]')].map(e => e.id)).join()"); box = lambda s: tuple(round(g.locator(s).bounding_box()[k]) for k in ("width", "height"))
    assert box("header")[1] == 59 and box("#side")[0] == 333 and box("#stage") == (947, 599) and box("#clock")[1] == 62, [box(s) for s in ("header", "#side", "#stage", "#clock")]
    assert abs(g.evaluate("OE.app.S.rho()") - 202.46) < .01 and "case=D10_r365_C7_w30" in g.url and g.input_value("#speed") == "60" and g.inner_text("#now") == "00:00:00"
    g.screenshot(path=SHOT / "desktop_1280x720.png"); assert not g.bad, g.bad
    for w, h in ((320, 640), (360, 740), (390, 844), (700, 900), (819, 900)):
        for frag in ("", "#case=incl_6"):
            g = page(b, w, h, frag, has_touch=True); g.click("#tabCross"); g.click("#tabSat"); assert g.evaluate("document.documentElement.scrollWidth") <= w, w
            over = g.evaluate("[...document.querySelectorAll('header *, #clock *, #side *, #foot *')].filter(e => { const r = e.getBoundingClientRect(); return r.width > 1 && (r.right > innerWidth + .5 || r.left < -.5) }).map(e => e.id || e.tagName)"); assert not over, (w, over)
            if w == 390 and not frag: g.screenshot(path=SHOT / "phone_390x844.png")
            g.click("#viewTable"); assert g.evaluate("document.documentElement.scrollWidth") <= w; assert not g.bad, g.bad


def camera(b):
    g = page(b); s = lambda: g.evaluate("(({L,b,zoom})=>[L,b,zoom])(OE.app.S)"); at = s(); g.focus("#over"); g.keyboard.press("ArrowLeft"); assert s()[0] != at[0]; g.keyboard.press("ArrowUp"); assert s()[1] > at[1]; g.keyboard.press("+"); assert s()[2] > 1; g.keyboard.press("Home"); assert s() == at
    g.mouse.move(800, 350); g.mouse.wheel(0, -300); g.wait_for_timeout(50); assert s()[2] > 1
    for _ in range(30): g.click("#in")
    assert s()[2] == 16
    for _ in range(40): g.click("#out")
    assert s()[2] == .55; g.click("#home"); assert s() == at
    g.mouse.move(806, 330); g.mouse.down(); g.mouse.move(900, 380, steps=5); g.mouse.up(); assert s()[0] < at[0] and s()[1] > at[1] and g.locator("#card").is_hidden(), "a drag must not select"
    before = g.inner_text("#drawn"); g.click("#in"); assert g.inner_text("#drawn") == before
    g.click("#home"); g.click("#full"); g.wait_for_timeout(200); assert g.evaluate("document.fullscreenElement && document.fullscreenElement.id") == "stage"; assert not g.bad, g.bad
    g = page(b); ok = g.evaluate("""() => { const S = OE.app.S, m = OE.data.meta, R = Math.PI / 180, out = []; for (const t of [0, 21541]) { S.t = t; for (const s of m.sites) { const l = s.lon * R + S.theta(), X = [Math.cos(s.lat * R) * Math.cos(l), Math.cos(s.lat * R) * Math.sin(l), Math.sin(s.lat * R)]; S.L = l; S.b = s.lat * R; const p = S.project(X), w = document.getElementById('stage'); out.push(Math.hypot(p[0] - w.clientWidth / 2, p[1] - .48 * w.clientHeight)); } } return Math.max(...out); }"""); assert ok < 1e-6, "sites stay on their longitude after a quarter turn"


def playback(b):
    g = page(b); drawn = g.evaluate("Array.from(OE.sample(OE.app.state().sel, 6000)).join()"); t = lambda: g.evaluate("OE.app.S.t"); L = g.evaluate("OE.app.S.L"); g.click("#play"); g.wait_for_timeout(700); g.click("#play"); a = t(); assert 5 < a < 120, a; g.wait_for_timeout(200); assert t() == a and g.evaluate("OE.app.S.L") == L
    g.set_viewport_size(dict(width=1100, height=700)); g.wait_for_timeout(100); assert t() == a and drawn == g.evaluate("Array.from(OE.sample(OE.app.state().sel, 6000)).join()")
    g.click("#play"); g.evaluate("(() => { const s = document.getElementById('slider'); s.value = 262890; s.dispatchEvent(new Event('input')); })()"); assert not g.evaluate(ST + ".playing") and t() == 262890
    g.select_option("#speed", "3600"); g.click("#play"); g.wait_for_timeout(300); assert t() == 262900 and not g.evaluate(ST + ".playing"); g.click("#rewind"); assert t() == 0
    g.click("#tabCross"); assert g.locator("#site option").count() == 22 and "Jiuquan" in g.locator("#site option:checked").inner_text()
    for way, h in (("out", "1,315.0"), ("in", "845.0")):
        g.select_option("#way", way); g.evaluate("(() => { const s = document.getElementById('slider'); s.value = 2000; s.dispatchEvent(new Event('input')); })()"); g.wait_for_timeout(80); assert h in g.inner_text("#trip") and g.inner_text("#now") == "00:33:20", g.inner_text("#trip")
        for i in range(22): g.select_option("#site", index=i); g.wait_for_timeout(20); assert g.evaluate("(() => { const k = OE.app.state().crossing, S = OE.app.S; return [0, k.time / 2, k.time].every(a => S.project(k.at(a).map(x => x / OE.R))) })()"), (way, i)
    g.select_option("#way", "out"); g.evaluate("(() => { const s = document.getElementById('slider'); s.value = 2000; s.dispatchEvent(new Event('input')); })()"); g.wait_for_timeout(80); g.screenshot(path=SHOT / "crossing.png"); g.select_option("#speed", "3600"); g.click("#cross"); g.wait_for_timeout(1500); assert abs(t() - 1850 / .58) < 1e-6 and "2,005.0" in g.inner_text("#trip"); assert not g.bad, g.bad
    g = page(b, frag="#case=ref_mean"); g.click("#tabCross"); assert g.locator("#crossBox").is_hidden()
    g = page(b, frag="#case=ring_3"); g.click("#tabCross"); assert g.locator("#site option").count() == 3 and g.evaluate("OE.app.S.vehicle !== null"); assert not g.bad, g.bad


def select(b):
    g = page(b); total = number(g.inner_text("#count")); occ = g.locator("#layer option").count() - 1; assert f"All {occ} " in g.locator("#layer option").first.inner_text()
    g.select_option("#layer", index=occ); one = g.evaluate(ST + ".sel.count"); assert one < total and g.locator("#plane").is_enabled(); g.select_option("#plane", index=1); few = g.evaluate(ST + ".sel.count"); assert few < one and f"All {few} shown" in g.inner_text("#drawn"); g.click("#reset"); assert g.evaluate(ST + ".sel.count") == total
    for lim, txt in (("1400", "1,400"), ("60000", "60,000"), ("6000", "6,000")): g.select_option("#limit", lim); assert g.inner_text("#drawn").startswith(txt + " of") and number(g.inner_text("#count")) == total
    g.select_option("#limit", label="Draw all"); assert g.inner_text("#drawn") == f"All {total:,} shown"; g.wait_for_timeout(80); g.screenshot(path=SHOT / "all_satellites.png"); g.select_option("#limit", "6000")
    g.fill("#id", str(total)); g.press("#id", "Enter"); assert f"Satellite {total:,}" in g.inner_text("#card") and g.evaluate(ST + ".chosen") == total - 1; g.wait_for_timeout(80); xy = g.evaluate("(() => { const S = OE.app.S, { L, chosen } = OE.app.state(); return S.project(S.where(L, chosen)) })()"); assert xy and abs(xy[0] - 473.5) < 1, xy
    g.fill("#id", str(total + 1)); g.press("#id", "Enter"); assert g.evaluate(ST + ".chosen") == total - 1
    g.click("#card >> text=Table row"); assert g.locator("tr[aria-selected=true] td").first.inner_text() == f"{total:,}"; g.screenshot(path=SHOT / "table.png"); g.click("#prev"); g.locator("#body tr").nth(3).click(); n = g.evaluate(ST + ".chosen"); g.click("#viewOrbit"); assert f"Satellite {n + 1:,}" in g.inner_text("#card"); g.click("#card >> text=Isolate orbit"); assert g.evaluate("OE.rankIn(OE.app.state().sel, OE.app.state().chosen)") >= 0; g.keyboard.press("Escape"); assert g.locator("#card").is_hidden()
    g.click("#reset"); g.wait_for_timeout(80); p = g.evaluate("(() => { const S = OE.app.S; for (let x = 100; x < 900; x += 7) for (let y = 100; y < 550; y += 7) { const h = S.pick(x, y, 3); if (h && h.n !== undefined) return [x, y, h.n]; } })()"); g.mouse.click(333 + p[0], 59 + p[1]); assert g.evaluate(ST + ".chosen") == p[2] or g.locator("#card").is_visible(), p
    p = g.evaluate("(() => { const S = OE.app.S; for (let x = 100; x < 900; x += 2) for (let y = 100; y < 550; y += 2) { const h = S.pick(x, y, 3); if (h && h.site !== undefined) return [x, y, h.site]; } })()"); g.mouse.click(333 + p[0], 59 + p[1]); assert "Launch attempts" in g.inner_text("#card") and "Country" in g.inner_text("#card"); assert not g.bad, g.bad
    g.click("#browse"); g.fill("#query", "outages d10"); assert g.locator("#items button").count() == 8, g.locator("#items button").count(); g.fill("#query", f"{total}"); assert g.locator("#items button").count() >= 1; g.fill("#query", "ref_mean"); g.locator("#items button").first.click(); g.wait_for_function(ST + ".L.count === 2295000"); assert g.url.endswith("#case=ref_mean") and "2,295,000" in g.inner_text("#count")
    assert g.inner_text("#nsites") == "0"; seen = "(() => { const S = OE.app.S; S.home(); const i = OE.data.meta.sites.findIndex(s => /Baikonur/.test(s.name)), s = OE.data.meta.sites[i], a = s.lat * Math.PI / 180, l = s.lon * Math.PI / 180 + S.theta(), p = S.project([Math.cos(a) * Math.cos(l), Math.cos(a) * Math.sin(l), Math.sin(a)]); S.paint(); const h = S.pick(p[0], p[1], 3); return !!h && h.site === i })()"; assert g.evaluate(seen), "sites show in cases that do not use them"; g.evaluate("document.getElementById('sSites').click()"); assert not g.evaluate(seen); g.evaluate("document.getElementById('sSites').click()")
    g.evaluate("location.hash = '#case=D5_r365_C6_w0'"); g.wait_for_function(ST + ".row.id === 'D5_r365_C6_w0'"); g.click("#details"); assert "Proven" in g.inner_text("#info2") or "Valid" in g.inner_text("#info2")
    g.keyboard.press("Escape"); g.evaluate("for (const c of ['D5_r0_C7_w0','D5_r0_C6_w0','D10_r0_C1_w0']) location.hash = '#case=' + c"); g.wait_for_timeout(800); assert g.evaluate("(({row, L}) => L.count === row.count && row.id === 'D10_r0_C1_w0')(" + ST + ")"); g.check("#sTraffic"); g.wait_for_function("OE.objects && OE.app.S.show.traffic"); g.wait_for_timeout(300); g.screenshot(path=SHOT / "with_traffic.png"); assert not g.bad, g.bad


def tables(b):
    T = ROOT / "Data/screenshots"; g = page(b, frag="#case=ring_3"); g.click("#viewTable")
    for btn, name in (("#csv", "ring_3.csv"), ("#gz", "ring_3.csv.gz")):
        with g.expect_download() as d: g.click(btn)
        assert d.value.suggested_filename == name; f = T / name; d.value.save_as(f); g.evaluate("location.hash = '#case=D10_r365_C7_w30'"); g.wait_for_function(ST + ".row.id === 'D10_r365_C7_w30'"); g.set_input_files("#file", f); g.wait_for_function(ST + ".row.id === 'ring_3'"); assert g.evaluate(ST + ".L.count") == 377
    raw = (T / "ring_3.csv").read_text().splitlines(); part = T / "part.csv"; part.write_text("\n".join([raw[0]] + raw[5:15])); g.set_input_files("#file", part); g.wait_for_function(ST + ".row.status === 'imported'"); assert "Local import" in g.inner_text("#status") and g.evaluate("OE.idAt(OE.app.state().L, 0)") == 5
    gz = (T / "ring_3.csv.gz").read_bytes(); bad = T / "bad.csv.gz"; bad.write_bytes(gz[:len(gz) // 2]); g.set_input_files("#file", bad); g.wait_for_selector("#info2[open]"); assert "damaged" in g.inner_text("#info2") and g.evaluate(ST + ".row.status") == "imported"; assert not g.bad, g.bad
    for f in (part, bad, T / "ring_3.csv", T / "ring_3.csv.gz"): f.unlink()


def fallback(b):
    g = page(b, init="const f = HTMLCanvasElement.prototype.getContext; HTMLCanvasElement.prototype.getContext = function (k, ...a) { return /webgl/.test(k) ? null : f.call(this, k, ...a) };"); assert g.evaluate("OE.app.S.renderer()") == "Canvas 2D"; g.wait_for_timeout(300); g.screenshot(path=SHOT / "without_webgl.png"); g.click("#in"); g.click("#play"); g.wait_for_timeout(500); assert g.evaluate("OE.app.S.t") > 0 and not g.bad, g.bad
    g = page(b); g.evaluate("document.getElementById('under').getContext('webgl2').getExtension('WEBGL_lose_context').loseContext()"); g.wait_for_timeout(300); assert g.evaluate("OE.app.S.renderer()") == "Canvas 2D" and not g.bad, g.bad


def every(b):
    g = page(b); r = g.evaluate("""async () => { const seen = [], ids = [...document.querySelectorAll('x')]; const by = new Map(OE.data.cases.map(c => [c.layout, c])); let k = 0; for (const [key, c] of by) { if (!key || k++ % 6) continue; location.hash = '#case=' + c.id; for (let i = 0; i < 400; i++) { await new Promise(f => setTimeout(f, 10)); if (OE.app.state().row.id === c.id && OE.app.state().L.count === c.count) break; } if (OE.app.state().L.count !== c.count) seen.push(c.id); } return [k, seen]; }"""); assert not r[1] and not g.bad, (r, g.bad)
    for s in ("infeasible", "unavailable"): i = g.evaluate(f"OE.data.cases.find(c => c.status === '{s}').id"); g = page(b, frag="#case=" + i); assert g.locator("#message").is_visible() and g.locator("#drawn").inner_text() == "Nothing to draw"; g.click("#viewTable"); assert g.locator("#body tr").count() == 0 and not g.bad, g.bad


with sync_playwright() as p:
    b = p.chromium.launch(args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    for f in A or ["layout", "camera", "playback", "select", "tables", "fallback", "every"]: globals()[f](b); print("ok", f, flush=True)
    b.close()
