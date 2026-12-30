/* Orbit layouts, row numbers, samples and CSV tables. No page access, so the tests can load this file in Node. */
(function (root) {
  "use strict";
  const OE = root.OE = root.OE || {}, R = OE.R = 6378.135, MU = 398600.8, RAD = Math.PI / 180, TAU = 2 * Math.PI;
  OE.SIDEREAL = 86164;
  OE.HEADER = "id,layer,altitude_km,orbit,slot,node_deg,inclination_deg,phase_deg,x_km,y_km,z_km,period_s,pattern_id,local_index,p_planes,q_slots,f_twist,epoch_utc";
  const mod = (a, n) => ((a % n) + n) % n;

  // Data scripts call these when they load.
  const waiting = new Map();
  OE.catalog = c => { OE.data = c; };
  OE.maps = m => { OE.images = m; };
  OE.bytes = s => { const b = atob(s), a = new Uint8Array(b.length); for (let i = 0; i < a.length; i++) a[i] = b.charCodeAt(i); return a; };
  OE.traffic = (n, s) => { OE.objects = { n, el: new Float32Array(OE.bytes(s).buffer) }; };
  OE.layout = (key, groups, bits) => { const f = waiting.get(key); if (f) f([groups, bits]); };
  OE.expect = (key, f) => waiting.set(key, f);
  OE.forget = key => waiting.delete(key);

  const pipe = (bytes, stream) => new Response(new Blob([bytes]).stream().pipeThrough(stream));
  OE.unpack = async (groups, bits) => {
    const raw = bits ? new Uint8Array(await pipe(OE.bytes(bits), new DecompressionStream("gzip")).arrayBuffer()) : new Uint8Array(0);
    let at = 0;
    return OE.make(groups.map(([level, h, i, p, q, f, O, U, n, has, name]) => {
      const size = has ? Math.ceil(p * q / 8) : 0, mask = has ? raw.subarray(at, at += size) : null;
      return { level, h, i, p, q, f, O, U, n, name, mask };
    }));
  };

  /** Finish a list of groups: running totals and checks. */
  OE.make = (groups, ids) => {
    let start = 0;
    for (const g of groups) {
      if (!g.mask && g.n !== g.p * g.q) throw new Error("A group without a membership map must be full.");
      if (g.mask) { let c = 0; for (const b of g.mask) for (let x = b; x; x &= x - 1) c++; if (c !== g.n) throw new Error("Membership map does not match the count."); }
      g.start = start; start += g.n; g.r = R + g.h; g.rate = Math.sqrt(MU / g.r ** 3); g.period = TAU / g.rate; g.marks = null;
    }
    return { groups, count: start, ids: ids || null };
  };

  /** Occupied places of a group in order; built on first use. */
  const marks = g => {
    if (!g.mask) return null;
    if (!g.marks) { g.marks = new Uint32Array(g.n); let k = 0; for (let m = 0; m < g.p * g.q; m++) if (g.mask[m >> 3] >> (m & 7) & 1) g.marks[k++] = m; }
    return g.marks;
  };
  const place = (g, rank) => g.mask ? marks(g)[rank] : rank;
  /** First rank whose place is at least m. */
  const rankOf = (g, m) => { if (!g.mask) return Math.min(m, g.n); const a = marks(g); let lo = 0, hi = g.n; while (lo < hi) { const c = lo + hi >> 1; a[c] < m ? lo = c + 1 : hi = c; } return lo; };
  const last = (n, f) => { let lo = 0, hi = n - 1; while (lo < hi) { const c = lo + hi + 1 >> 1; f(c) ? lo = c : hi = c - 1; } return lo; };

  OE.idAt = (L, n) => L.ids ? L.ids[n] : n + 1;                       // zero-based position -> table ID
  OE.find = (L, id) => {                                              // table ID -> zero-based position or -1
    if (!Number.isInteger(id)) return -1;
    if (!L.ids) return id >= 1 && id <= L.count ? id - 1 : -1;
    if (!L.count) return -1; const n = last(L.count, c => L.ids[c] <= id); return L.ids[n] === id ? n : -1;
  };
  OE.locate = (L, n) => { const gi = last(L.groups.length, c => L.groups[c].start <= n), g = L.groups[gi]; return { gi, g, m: place(g, n - g.start) }; };

  OE.patternId = g => (g.name ? g.name + "." : "") + (Number.isInteger(g.i) ? g.i || "" : 1000 + Math.round(10 * g.i)) + [g.p, g.q, g.f].map(x => String(x).padStart(4, "0")).join("");
  OE.angles = (g, m) => { const k = Math.floor(m / g.q), j = m - k * g.q, pq = g.p * g.q; return { k, j, node: mod(g.O + 360 * k / g.p, 360), phase: mod(g.U + 360 * mod(j * g.p - g.f * k, pq) / pq, 360) }; };
  /** Unit vectors A (at time zero) and B (a quarter revolution later): X = r (A cos nt + B sin nt). */
  OE.basis = (g, m) => {
    const a = OE.angles(g, m), O = a.node * RAD, u = a.phase * RAD, i = g.i * RAD, cO = Math.cos(O), sO = Math.sin(O), c = Math.cos(u), s = Math.sin(u), ci = Math.cos(i), si = Math.sin(i);
    return [cO * c - sO * s * ci, sO * c + cO * s * ci, s * si, -cO * s - sO * c * ci, -sO * s + cO * c * ci, c * si];
  };
  OE.row = (L, n) => {
    const { g, m } = OE.locate(L, n), a = OE.angles(g, m), b = OE.basis(g, m);
    return { id: OE.idAt(L, n), layer: g.level, altitude_km: g.h, orbit: a.k, slot: a.j, node_deg: a.node, inclination_deg: g.i, phase_deg: a.phase, x_km: g.r * b[0], y_km: g.r * b[1], z_km: g.r * b[2],
      period_s: g.period, pattern_id: OE.patternId(g), local_index: m, p_planes: g.p, q_slots: g.q, f_twist: g.f };
  };

  /** Satellites that pass the filters, as runs of consecutive positions. */
  OE.select = (L, { level = null, tilt = null, group = null, plane = null } = {}) => {
    const runs = []; let count = 0, offered = 0;
    L.groups.forEach((g, gi) => {
      if (level !== null && g.level !== level || tilt !== null && g.i !== tilt || group !== null && gi !== group) return;
      const lo = plane === null ? 0 : rankOf(g, plane * g.q), hi = plane === null ? g.n : rankOf(g, (plane + 1) * g.q);
      if (plane !== null && plane >= g.p) return;
      offered += plane === null ? g.p * g.q : g.q;
      if (hi > lo) { runs.push({ at: g.start + lo, from: count, n: hi - lo }); count += hi - lo; }
    });
    return { runs, count, offered };
  };
  OE.nth = (S, j) => { const r = S.runs[last(S.runs.length, c => S.runs[c].from <= j)]; return r.at + j - r.from; };
  OE.rankIn = (S, n) => { for (const r of S.runs) if (n >= r.at && n < r.at + r.n) return r.from + n - r.at; return -1; };

  /** Stable stratified sample: positions drawn from S, never more than limit. */
  OE.sample = (S, limit) => {
    const M = S.count, N = Math.min(M, limit), out = new Float64Array(N); let s = 0x6a09e667;
    for (let b = 0; b < N; b++) { s = (Math.imul(1664525, s) + 1013904223) >>> 0; const lo = Math.floor(b * M / N), hi = Math.floor((b + 1) * M / N); out[b] = OE.nth(S, lo + Math.floor(s * (hi - lo) / 4294967296)); }
    return out;
  };

  const num = v => { const n = Math.round(Math.abs(v) * 1e9), f = n % 1e9; return (v < 0 && n ? "-" : "") + (n - f) / 1e9 + (f ? "." + String(f).padStart(9, "0").replace(/0+$/, "") : ""); };
  const angle = v => num(v >= 359.9999999995 ? 0 : v);
  OE.line = (r, epoch) => [r.id, r.layer, num(r.altitude_km), r.orbit, r.slot, angle(r.node_deg), num(r.inclination_deg), angle(r.phase_deg), num(r.x_km), num(r.y_km), num(r.z_km), num(r.period_s), r.pattern_id, r.local_index, r.p_planes, r.q_slots, r.f_twist, epoch].join(",");

  /** Whole selection as a CSV or CSV.gz Blob, written in pieces. */
  OE.csv = (L, S, epoch, gz, progress = () => {}, signal) => {
    let j = -1; const enc = new TextEncoder();
    let s = new ReadableStream({
      async pull(c) {
        if (signal && signal.aborted) return c.error(new Error("Cancelled."));
        if (j < 0) { j = 0; return c.enqueue(enc.encode(OE.HEADER + "\n")); }
        if (j >= S.count) return c.close();
        const t = []; for (const e = Math.min(S.count, j + 5000); j < e; j++) t.push(OE.line(OE.row(L, OE.nth(S, j)), epoch));
        c.enqueue(enc.encode(t.join("\n") + "\n")); progress(j / S.count); await new Promise(f => setTimeout(f));
      }
    });
    if (gz) s = s.pipeThrough(new CompressionStream("gzip"));
    return new Response(s).blob();
  };

  /** Read a CSV or CSV.gz table. Every row is checked against circular-orbit geometry; anything inconsistent stops the import. */
  OE.read = async (file, progress = () => {}, signal) => {
    const head = new Uint8Array(await file.slice(0, 2).arrayBuffer()); let s = file.stream(), seen = 0;
    s = s.pipeThrough(new TransformStream({ transform(x, c) { seen += x.length; progress(seen / file.size); c.enqueue(x); } }));
    if (head[0] === 0x1f && head[1] === 0x8b) s = s.pipeThrough(new DecompressionStream("gzip"));
    const rd = s.pipeThrough(new TextDecoderStream("utf-8", { fatal: true })).getReader(), groups = [], ids = []; let rest = "", line = 0, g = null, epoch = null, plain = true;
    const bad = t => { throw new Error(`Row ${line}: ${t}`); }, near = (a, b, e) => Math.abs(a - b) <= e, turn = (a, b) => Math.abs(mod(a - b + 180, 360) - 180);
    const take = text => {
      line++;
      if (line === 1) { if (text.replace(/^\uFEFF/, "") !== OE.HEADER) throw new Error("This is not an orbit table: the header does not match."); return; }
      const c = text.split(","); if (c.length !== 18) bad("expected 18 fields.");
      const v = c.map(x => x.trim() === "" ? NaN : Number(x)), [id, level, h, k, j, node, i, phase, x, y, z, T, , m, p, q, f] = v, pid = c[12];
      for (const n of [id, level, k, j, m, p, q, f]) if (!Number.isInteger(n) || n < 0) bad("a whole number is missing or negative.");
      for (const n of [h, node, i, phase, x, y, z, T]) if (!Number.isFinite(n)) bad("a number is missing.");
      if (id < 1 || ids.length && id <= ids[ids.length - 1]) bad("IDs must start at 1 or more and increase.");
      if (h <= 0 || h > 50000 || i < 0 || i > 180 || p < 1 || q < 1 || p * q > 5e6 || k >= p || j >= q || m !== k * q + j) bad("the pattern numbers do not fit together.");
      if (epoch === null) epoch = c[17]; else if (epoch !== c[17]) bad("the epoch changes inside the table.");
      if (!g || g.level !== level || g.h !== h || g.i !== i || g.p !== p || g.q !== q || g.f !== f || g.pid !== pid) {
        if (g && (level < g.level || level === g.level && h !== g.h)) bad("rows are not sorted by layer.");
        const a = OE.angles({ p, q, f, O: 0, U: 0 }, m), O = mod(node - a.node, 360), U = mod(phase - a.phase, 360), snap = o => near(o, Math.round(o * 100) / 100, 1e-7) ? mod(Math.round(o * 100) / 100, 360) : o;
        g = { level, h, i, p, q, f, pid, O: snap(O), U: snap(U), n: 0, name: pid.slice(0, Math.max(0, pid.lastIndexOf("."))).slice(0, 20), mask: new Uint8Array(Math.ceil(p * q / 8)), last: -1 };
        if (pid !== OE.patternId(g)) bad("the pattern ID does not match its numbers.");
        groups.push(g);
      }
      if (m <= g.last) bad("places inside a pattern must increase."); g.last = m;
      const a = OE.angles(g, m), b = OE.basis(g, m), r = R + h;
      if (turn(a.node, node) > 1e-6 || turn(a.phase, phase) > 1e-6) bad("node or phase does not match the pattern.");
      if (!near(x, r * b[0], 1e-3) || !near(y, r * b[1], 1e-3) || !near(z, r * b[2], 1e-3)) bad("the coordinates do not match the orbit.");
      if (!near(T, TAU * Math.sqrt(r ** 3 / MU), 1e-3)) bad("the period does not match the altitude.");
      g.mask[m >> 3] |= 1 << (m & 7); g.n++; if (id !== ids.length + 1) plain = false; ids.push(id);
    };
    try {
      for (;;) {
        if (signal && signal.aborted) throw new Error("Import cancelled.");
        const { done, value } = await rd.read(); if (done) break;
        const t = (rest + value).split("\n"); rest = t.pop(); for (const x of t) take(x.replace(/\r$/, ""));
      }
    } catch (e) { rd.cancel().catch(() => {}); throw e instanceof TypeError ? new Error("The file is damaged or not a valid table.") : e; }
    if (rest) take(rest.replace(/\r$/, "")); if (!line) throw new Error("The file is empty.");
    for (const x of groups) if (x.n === x.p * x.q) x.mask = null;
    const L = OE.make(groups, plain ? null : Float64Array.from(ids)); L.epoch = epoch || ""; return L;
  };
  OE.same = (a, b) => a.count === b.count && !a.ids && !b.ids && a.groups.length === b.groups.length && a.groups.every((g, n) => { const h = b.groups[n]; return ["level", "h", "i", "p", "q", "f", "n", "name"].every(k => g[k] === h[k]) && ["O", "U"].every(k => Math.abs(g[k] - h[k]) < 1e-9) && (!g.mask && !h.mask || g.mask.every((x, i) => x === h.mask[i])); });

  /** Moving probe of the Crossing tab. Returns {time, at(age) -> [x, y, z] km, height(age)} or null. */
  OE.track = (row, site, out, meta) => {
    if (row.clock === "regional") {
      const s = meta.sites[site], la = s.lat * RAD, height = a => out ? 155 + meta.rise * a : 2005 - meta.rise * a;
      return { time: 1850 / meta.rise, height, at: a => { const r = R + height(a), l = s.lon * RAD + meta.theta0 + TAU * a / OE.SIDEREAL; return [r * Math.cos(la) * Math.cos(l), r * Math.cos(la) * Math.sin(l), r * Math.sin(la)]; } };
    }
    if (row.clock === "short") { const height = a => out ? 495 + meta.rise * a : 2005 - meta.rise * a; return { time: 1510 / meta.rise, height, at: a => [R + height(a), 0, 0] }; }
    if (row.clock === "ring") {
      const [al, be, v] = meta.paths[site], c = Math.cos(53 * RAD), s = Math.sin(53 * RAD), A = al * RAD, B = be * RAD, tilt = ([x, y, z]) => [x, c * y - s * z, s * y + c * z];
      const P = tilt([Math.cos(A), Math.sin(A), 0]), Q = tilt([-Math.sin(A) * Math.cos(B), Math.cos(A) * Math.cos(B), Math.sin(B)]), height = a => 500 + meta.rise * (a - 10);
      return { time: 20, height, at: a => { const w = (a - 10) * v / (R + 500), r = R + height(a); return P.map((x, n) => r * (Math.cos(w) * x + Math.sin(w) * Q[n])); } };
    }
    return null;
  };
})(globalThis);
