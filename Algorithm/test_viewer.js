// Checks of Visualization/library.js against the tables written by export.py. Usage: node test_viewer.js [CASE ...]
const fs = require("fs"), path = require("path"), assert = require("assert"), V = path.join(__dirname, "../Visualization/"), T = path.join(__dirname, "../Data/tables/");
const load = f => (0, eval)(fs.readFileSync(V + f, "utf8")); load("library.js"); load("data.js");
const get = async id => { const c = OE.data.cases.find(c => c.id === id); if (!c.layout) return [c, OE.make([])]; const p = new Promise(f => OE.expect(c.layout, f)); load(`layouts/${c.layout}.js`); return [c, await OE.unpack(...await p)]; };
const file = b => new Blob([b]), fails = async (p, re) => { await assert.rejects(p, e => { assert.match(e.message, re); return true; }); };
(async () => {
  assert.equal(OE.data.cases.length, 840); assert.equal(new Set(OE.data.cases.map(c => c.id)).size, 840); assert.equal(Object.keys(OE.data.meta.families).length, 13);
  const names = process.argv.slice(2);
  for (const id of names.length ? names : fs.readdirSync(T).map(f => f.replace(".csv.gz", ""))) {
    const [c, L] = await get(id), t = Date.now(); assert.equal(L.count, c.count || 0);
    const got = await OE.read(file(fs.readFileSync(T + id + ".csv.gz"))); assert(OE.same(L, got), id + ": Python table differs from the stored layout"); assert.equal(got.epoch, L.count ? c.epoch : "");
    for (const gz of L.count < 4e5 ? [true, false] : []) { const b = await OE.csv(L, OE.select(L), c.epoch, gz); assert(OE.same(L, await OE.read(b)), id + ": round trip"); }
    for (const lim of [1400, 6000]) { const S = OE.select(L), x = OE.sample(S, lim); assert.equal(x.length, Math.min(L.count, lim)); for (let i = 1; i < x.length; i++) assert(x[i] > x[i - 1]); assert(!x.length || x[x.length - 1] < L.count); assert.equal(S.count, L.count); }
    if (id === "ref_mean") { const r = OE.row(L, L.count - 1); assert.deepEqual([r.id, r.layer, r.orbit, r.slot], [2295000, 1349, 169, 9]); }
    if (id === "D10_r365_C7_w30") {
      const all = OE.select(L), g = L.groups[0], S = OE.select(L, { group: 0, plane: 3 }); let n = 0; for (let i = 0; i < g.n; i++) if (OE.locate(L, i).m / g.q >> 0 === 3) n++; assert.equal(S.count, n); assert.equal(S.offered, g.q);
      const part = await OE.read(await OE.csv(L, S, c.epoch, false)); assert.equal(part.count, n); assert.equal(OE.idAt(part, 0), OE.idAt(L, OE.nth(S, 0))); assert.equal(OE.find(part, OE.idAt(L, OE.nth(S, n - 1))), n - 1); assert.equal(OE.find(part, 1e9), -1); assert.equal(OE.rankIn(all, 77), 77);
      const text = Buffer.from(await (await OE.csv(L, S, c.epoch, false)).arrayBuffer()).toString(), gz = Buffer.from(await (await OE.csv(L, S, c.epoch, true)).arrayBuffer()), rows = text.split("\n");
      const edit = (n, col, v) => { const r = [...rows], f = r[n].split(","); f[col] = v; r[n] = f.join(","); return file(r.join("\n")); };
      await fails(OE.read(file(gz.subarray(0, gz.length >> 1))), /damaged/); const broken = Buffer.from(gz); broken[gz.length >> 1] ^= 255; await fails(OE.read(file(broken)), /damaged|Row|header/);
      await fails(OE.read(edit(3, 8, "1234.5")), /coordinates/); await fails(OE.read(edit(3, 11, "5000")), /period/); await fails(OE.read(edit(3, 0, "1")), /IDs/); await fails(OE.read(edit(3, 12, "530001")), /pattern ID/); await fails(OE.read(file("a,b\n1,2\n")), /header/); await fails(OE.read(file("")), /empty/);
      const stop = new AbortController(); stop.abort(); await fails(OE.read(file(gz), () => {}, stop.signal), /cancelled/);
    }
    if (id === "incl_1") { let hi = -1, lo = 1; for (const n of OE.sample(OE.select(L), 6000)) { const z = OE.basis(OE.locate(L, n).g, OE.locate(L, n).m)[2]; hi = Math.max(hi, z); lo = Math.min(lo, z); } assert(hi > .99 && lo < -.99, "polar design reaches both poles"); }
    console.log("ok", id, L.count, Date.now() - t, "ms");
  }
  const g = OE.make([{ level: 0, h: 500, i: 53, p: 72, q: 22, f: 1, O: 0, U: 0, n: 1584 }]); for (let n = 0; n < 1584; n++) { const b = OE.basis(g.groups[0], n); for (const [x, y] of [[b[2], 0], [b[5], 0]]) assert(Math.abs(x) <= Math.sin(53 * Math.PI / 180) + 1e-12); const r = Math.hypot(b[0], b[1], b[2]); assert(Math.abs(r - 1) < 1e-12 && Math.abs(b[0] * b[3] + b[1] * b[4] + b[2] * b[5]) < 1e-12); }
  const c = OE.data.cases.find(c => c.clock === "regional"), m = OE.data.meta; for (const [out, h] of [[true, 1155], [false, 1005]]) for (let s = 0; s < 35; s++) { const k = OE.track(c, s, out, m); assert.equal(k.height(2000), h); assert(Math.abs(Math.hypot(...k.at(2000)) - OE.R - h) < 1e-6); }
  assert.deepEqual([0, 1, 2].map(k => { const t = OE.track({ clock: "ring" }, k, true, m); return Math.round(Math.hypot(...t.at(10)) - OE.R); }), [500, 500, 500]);
  console.log("all viewer data checks pass");
})().catch(e => { console.error(e); process.exit(1); });
