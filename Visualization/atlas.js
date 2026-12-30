/* Page logic: scenarios, filters, clock, selection, table, import and export. */
(function () {
  "use strict"; const OE = globalThis.OE, $ = id => document.getElementById(id), { meta, cases } = OE.data, byId = new Map(cases.map(c => [c.id, c])), N = n => n.toLocaleString("en-US"), START = "D10_r365_C7_w30";
  const el = (tag, text, props) => Object.assign(document.createElement(tag), text === undefined ? {} : { textContent: text }, props), options = (s, list, value) => { s.replaceChildren(...list.map(([v, t]) => new Option(t, v))); if (value !== undefined) s.value = value; };
  const STATUS = { exact: "Exact", bounded: "Bounded", feasible: "Feasible", infeasible: "Infeasible", illustrative: "Illustrative", unavailable: "Unavailable", pending: "Pending", failed: "Failed", unresolved: "Unresolved", imported: "Local import" };
  const S = new OE.Scene($("stage"), $("under"), $("over"), painted); Object.assign(S, { theta0: meta.theta0, sun: meta.sun, sites: meta.sites });
  const cache = new Map(); let row = null, L = OE.make([]), pick = {}, sel = OE.select(L), chosen = null, tab = "sat", playing = false, before = 0, ticket = 0, page = 0, crossing = null;

  /* Loading. A layout is a small script, so the page needs no server. */
  const script = src => new Promise((ok, no) => { const s = el("script", undefined, { src, onload: () => { s.remove(); ok(); }, onerror: () => { s.remove(); no(new Error("Missing file: " + src)); } }); document.head.append(s); });
  const fetchLayout = async key => {
    if (cache.has(key)) { const x = cache.get(key); cache.delete(key); cache.set(key, x); return x; }
    const got = new Promise(f => OE.expect(key, f)); try { await script(`layouts/${key}.js`); } finally { OE.forget(key); } const x = await OE.unpack(...await Promise.race([got, new Promise((_, no) => setTimeout(() => no(new Error("The layout file is damaged.")), 2000))]));
    cache.set(key, x); while (cache.size > 4) cache.delete(cache.keys().next().value); return x;
  };
  const say = t => { $("message").hidden = !t; $("message").textContent = t || ""; };
  async function show(next, ready) {
    const mine = ++ticket; stop(); say(ready || !next.layout ? "" : "Loading orbits…");
    let x; try { x = ready || (next.layout ? await fetchLayout(next.layout) : OE.make([])); } catch (e) { if (mine === ticket) say(e.message); return; } if (mine !== ticket) return;
    row = next; L = S.layout = x; S.hmax = Math.max(0, ...L.groups.map(g => g.h)); chosen = S.chosen = live = S.site = null; $("card").hidden = true; pick = {}; S.t = 0; crossing = null; say(L.count ? "" : row.status === "infeasible" ? "No layout satisfies this rule." : row.status === "unavailable" ? "The historical data for this case is not available." : row.count === 0 ? "This layout has no additions." : "This case has not been computed yet.");
    S.active = row.sites || []; $("nsites").textContent = S.active.length; if (row.status !== "imported") history.replaceState(null, "", "#case=" + row.id);
    side(); filters(); setTab(tab);
  }

  /* Scenario controls. */
  const regional = c => c.family === "regional";
  const rosterText = r => `${meta.sites.filter(s => r === 0 || s.days && s.days <= r).length} · ${r ? r + " days" : "all time"}`;
  const uniq = (k, list) => [...new Set(list.filter(regional).map(c => c[k]))];
  options($("rule"), uniq("rule", cases).sort().map(k => [k, `C${k} · ${meta.rules[k]}`])); options($("D"), uniq("D", cases).sort((a, b) => a - b).map(d => [d, d + " km"])); options($("roster"), uniq("roster", cases).sort((a, b) => (a || 1e9) - (b || 1e9)).reverse().map(r => [r, rosterText(r)]));
  options($("pick"), [["", "All groups"], ...Object.entries(meta.families)]);
  function side() {
    const imp = row.status === "imported", fam = Object.entries(meta.families); options($("family"), imp ? [["import", "Local import"], ...fam] : fam, imp ? "import" : row.family); $("regional").hidden = imp || !regional(row); $("other").hidden = imp || regional(row);
    if (!imp && regional(row)) { for (const k of ["rule", "D", "roster"]) $(k).value = row[k]; options($("w"), windows(row).map(c => [c.w, c.rule === 1 ? "None" : c.rule === 5 ? "30 seconds, daily" : c.w === 0 ? "0 seconds" : c.w === 1 ? "1 second" : c.w + " seconds"]), row.w); $("w").disabled = $("w").options.length < 2; }
    else if (!imp) options($("case"), cases.filter(c => c.family === row.family).map(c => [c.id, c.title]), row.id);
    const n = row.count; $("status").textContent = STATUS[row.status] || row.status; $("status").dataset.s = row.status; $("count").textContent = n == null ? { infeasible: "None possible", unavailable: "No data", pending: "Not computed" }[row.status] || "No result" : N(n); $("count").classList.toggle("words", n == null);
    $("gap").textContent = n == null ? "" : row.status === "bounded" && row.upper !== row.spacing ? `Ceiling: ${N(row.upper)}` : row.spacing != null && row.spacing > n ? `Removed satellites: ${N(row.spacing - n)}` : row.spacing === n && row.rule !== 1 ? "At the spacing capacity" : "";
  }
  const windows = r => cases.filter(c => regional(c) && c.rule === r.rule && c.D === r.D && c.roster === r.roster).sort((a, b) => a.w - b.w);
  const choose = () => { const want = { rule: +$("rule").value, D: +$("D").value, roster: +$("roster").value }, w = +$("w").value, list = windows(want); show(list.reduce((a, b) => Math.abs(b.w - w) < Math.abs(a.w - w) ? b : a)); };
  for (const k of ["rule", "D", "roster", "w"]) $(k).onchange = choose; $("case").onchange = () => show(byId.get($("case").value)); $("family").onchange = () => { const f = $("family").value; if (f !== "import") show(f === "regional" ? byId.get(START) : cases.find(c => c.family === f)); };

  /* Filters. */
  const tiltName = g => `${g.name ? g.name[0].toUpperCase() + g.name.slice(1) + ", " : ""}${g.i}°`;
  function filters() {
    const { level = null, tilt = null, group = null, plane = null } = pick; sel = OE.select(L, { level, tilt, group, plane });
    const layers = new Map(); for (const g of L.groups) { const x = layers.get(g.level); if (x) x.n += g.n; else layers.set(g.level, { h: g.h, n: g.n }); }
    options($("layer"), [["", L.count ? layers.size === 1 ? "The one occupied layer" : `All ${N(layers.size)} occupied layers` : "No layers"], ...[...layers].map(([l, x]) => [l, `${N(+x.h.toFixed(1))} km · ${N(x.n)}`])], level ?? ""); $("layer").disabled = !L.count;
    const here = L.groups.map((g, gi) => ({ g, gi })).filter(x => level === null || x.g.level === level), tilts = level === null ? [...new Set(here.map(x => x.g.i))].sort((a, b) => a - b).map(i => ["t" + i, i + "°"]) : here.map(({ g, gi }) => ["g" + gi, `${tiltName(g)} · ${N(g.n)}`]);
    options($("tilt"), [["", tilts.length > 1 ? `All ${tilts.length} inclinations` : tilts.length ? tilts[0][1] : "None"], ...(tilts.length > 1 ? tilts : [])], group !== null ? "g" + group : tilt !== null ? "t" + tilt : ""); $("tilt").disabled = tilts.length < 2;
    const one = group !== null ? L.groups[group] : level !== null && here.length === 1 ? here[0].g : null, planes = [];
    if (one) for (let k = 0; k < one.p; k++) { const n = OE.select(L, { group: L.groups.indexOf(one), plane: k }).count; if (n) planes.push([k, `Orbit ${N(k)} · ${N(n)}`]); }
    options($("plane"), [["", one ? "All orbits" : level === null ? "Set a layer" : "Set an inclination"], ...planes], plane ?? ""); $("plane").disabled = !one; $("id").placeholder = L.count ? L.ids ? "Row ID" : `1 to ${N(L.count)}` : "None"; $("id").disabled = !L.count;
    const hs = L.groups.map(g => g.h), orbits = countOrbits(); $("low").textContent = L.count ? N(Math.round(Math.min(...hs))) + " km" : ""; $("high").textContent = L.count ? N(Math.round(Math.max(...hs))) + " km" : ""; $("occ").textContent = L.count ? N(layers.size) + " occupied" : ""; $("slots").textContent = L.count ? `${N(sel.count)} of ${N(sel.offered)} offered places are occupied${Object.values(pick).some(v => v != null) ? " in this selection" : ""}.` : "";
    head.sub = L.count ? `${N(layers.size)} occupied ${layers.size === 1 ? "layer" : "layers"} · ${N(orbits)} ${orbits === 1 ? "orbit" : "orbits"} · ${layers.size === 1 ? $("low").textContent : $("low").textContent.replace(" km", "") + "–" + $("high").textContent}` : STATUS[row.status];
    chart(layers); redraw(); page = 0; rows(); titles();
  }
  const orbitCount = new WeakMap(), head = { sub: "" };
  function countOrbits() { if (!orbitCount.has(L)) { let n = 0; for (const g of L.groups) { if (!g.mask) { n += g.p; continue; } for (let k = 0; k < g.p; k++) for (let m = k * g.q; m < (k + 1) * g.q; m++) if (g.mask[m >> 3] >> (m & 7) & 1) { n++; break; } } orbitCount.set(L, n); } return orbitCount.get(L); }
  function redraw() {
    const list = OE.sample(sel, +$("limit").value); S.setPoints(L, list); S.traces = sel.count ? [...new Set([1, 3, 5].map(k => OE.nth(sel, Math.floor(k * sel.count / 6))))] : [];
    $("drawn").textContent = !sel.count ? "Nothing to draw" : list.length === sel.count ? `All ${N(sel.count)} shown` : `${N(list.length)} of ${N(sel.count)} · sample`; S.draw();
  }
  let bars = [];
  function chart(layers) {
    const c = $("chart"), w = c.clientWidth, h = 40, k = Math.min(2, devicePixelRatio || 1), x = c.getContext("2d"); if (!w) return; c.width = w * k; c.height = h * k; x.scale(k, k); bars = []; if (!layers.size) return;
    const ls = [...layers.keys()], lo = Math.min(...ls), n = Math.max(...ls) - lo + 1, top = Math.sqrt(Math.max(...[...layers.values()].map(v => v.n))), bw = w / n;
    x.fillStyle = "#26384F"; x.fillRect(0, h - 1, w, 1); for (const [l, v] of layers) { const y = Math.max(2, Math.sqrt(v.n) / top * (h - 2)); x.fillStyle = pick.level != null && pick.level !== l ? "#2F6B70" : "#5FD8CE"; x.fillRect((l - lo) * bw, h - 1 - y, Math.max(1, bw - (bw > 3 ? .6 : 0)), y); bars.push([(l - lo + .5) * bw, l]); }
  }
  $("chart").onclick = ev => { if (!bars.length) return; const l = bars.reduce((a, b) => Math.abs(b[0] - ev.offsetX) < Math.abs(a[0] - ev.offsetX) ? b : a)[1]; pick = pick.level === l ? {} : { level: l }; filters(); };
  $("layer").onchange = () => { pick = $("layer").value === "" ? {} : { level: +$("layer").value }; filters(); };
  $("tilt").onchange = () => { const v = $("tilt").value; pick = { level: pick.level, ...(v[0] === "g" ? { group: +v.slice(1) } : v[0] === "t" ? { tilt: +v.slice(1) } : {}) }; filters(); };
  $("plane").onchange = () => { pick = { level: pick.level, group: pick.group ?? L.groups.findIndex(g => g.level === pick.level), plane: $("plane").value === "" ? null : +$("plane").value }; if (pick.plane === null) { const many = L.groups.filter(g => g.level === pick.level).length > 1; if (!many) pick = { level: pick.level }; } filters(); };
  $("reset").onclick = () => { pick = {}; filters(); }; $("limit").onchange = redraw;
  const find = () => { const t = $("id").value.replace(/[,\s]/g, ""), n = /^\d+$/.test(t) ? OE.find(L, +t) : -1; $("id").setCustomValidity(n < 0 ? L.ids ? "This table has no such row ID." : `Enter a whole number from 1 to ${N(L.count)}.` : ""); if (n < 0) return $("id").reportValidity(); choosePoint(n); S.face(S.where(L, n)); };
  $("go").onclick = find; $("id").onkeydown = ev => { if (ev.key === "Enter") find(); }; $("id").oninput = () => $("id").setCustomValidity("");

  /* Selection card. */
  const facts = list => { const d = el("dl"); for (const [k, v] of list) d.append(el("dt", k), el("dd", v)); return d; }, acts = list => { const d = el("div"); for (const [t, f] of list) d.append(el("button", t, { onclick: f })); return d; };
  let live = null;
  function choosePoint(n) {
    chosen = S.chosen = n; S.site = null; const r = OE.row(L, n), { gi, g } = OE.locate(L, n); live = el("dd");
    const d = facts([["Height", `${N(+r.altitude_km.toFixed(2))} km`], ["Orbit, slot", `${N(r.orbit)} of ${N(r.p_planes)}, ${N(r.slot)} of ${N(r.q_slots)}`], ["Inclination", tiltName(g)], ["Period", `${N(+r.period_s.toFixed(1))} s`], ["Node at start", r.node_deg.toFixed(3) + "°"], ["Phase at start", r.phase_deg.toFixed(3) + "°"]]); d.append(el("dt", "x, y, z now"), live);
    $("card").replaceChildren(el("h3", `Satellite ${N(r.id)}`), d, acts([["Focus", () => S.face(S.where(L, n))], ["Isolate orbit", () => { pick = { level: g.level, group: gi, plane: r.orbit }; filters(); }], ["Table row", () => { view(true); if (OE.rankIn(sel, n) < 0) { pick = {}; filters(); } page = Math.floor(OE.rankIn(sel, n) / 50); rows(true); }], ["Clear", clear]])); $("card").hidden = false; S.draw(); if (!$("table").hidden) rows();
  }
  function chooseSite(i) { chosen = S.chosen = live = null; S.site = i; const s = meta.sites[i], ll = (v, a, b) => `${Math.abs(v).toFixed(1)}° ${v < 0 ? b : a}`; $("card").replaceChildren(el("h3", s.name), facts([["Country", s.country], ["Coordinates", `${ll(s.lat, "N", "S")}, ${ll(s.lon, "E", "W")}`], ["Launch attempts", `${N(s.attempts)} in 365 days`], ["Used in this case", S.active.includes(i) ? "Yes" : "No"]]), acts([["Clear", clear]])); $("card").hidden = false; S.draw(); }
  function clear() { chosen = S.chosen = live = S.site = null; $("card").hidden = true; S.draw(); if (!$("table").hidden) rows(); }
  S.onpick = h => h ? h.site !== undefined ? chooseSite(h.site) : choosePoint(h.n) : clear();

  /* Clock. In a crossing the clock is the age of the trip. */
  const limit = () => crossing ? crossing.time : row.support || 86400, hms = s => [s / 3600, s / 60 % 60, s % 60].map(x => String(Math.floor(x)).padStart(2, "0")).join(":");
  function painted() {
    if (!row) return; const t = S.t; $("now").textContent = hms(t); $("slider").value = t; $("slider").setAttribute("aria-valuetext", hms(t)); if (live && chosen !== null) live.textContent = S.where(L, chosen).map(x => N(Math.round(x * OE.R))).join(", ") + " km";
    if (crossing) { const h = crossing.height(t), a = crossing.height(0), hs = new Set(L.groups.map(g => g.h)), n = [...hs].filter(x => crossing.out ? x <= h && x >= a : x >= h && x <= a).length; $("trip").replaceChildren(el("b", crossing.out ? "Leaving Earth" : "Returning to Earth"), `${h.toLocaleString("en-US", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} km · ${n} of ${hs.size} occupied heights crossed`); $("cross").textContent = playing ? "Pause crossing" : t >= crossing.time ? "Replay crossing" : t > 0 ? "Resume crossing" : "Start crossing"; }
  }
  const at = t => { S.t = Math.min(limit(), Math.max(0, t)); S.age = S.t; S.draw(); };
  function stop() { playing = false; $("play").setAttribute("aria-label", "Play"); $("playIcon").setAttribute("d", "M7 4.5v11l9-5.5z"); S.draw(); }
  function start() { if (S.t >= limit()) at(0); playing = true; before = performance.now(); $("play").setAttribute("aria-label", "Pause"); $("playIcon").setAttribute("d", "M6 4.5h3v11H6zM11 4.5h3v11h-3z"); requestAnimationFrame(tick); }
  function tick(now) { if (!playing) return; at(S.t + Math.min(.15, Math.max(0, now - before) / 1000) * $("speed").value); before = now; if (S.t >= limit()) return stop(); requestAnimationFrame(tick); }
  const toggle = () => playing ? stop() : start(); $("play").onclick = $("cross").onclick = toggle; $("rewind").onclick = () => { stop(); at(0); }; $("slider").oninput = () => { stop(); at(+$("slider").value); };

  /* Crossing preview. */
  function setTab(next) {
    const was = tab; tab = next; const c = tab === "cross"; $("tabSat").setAttribute("aria-selected", !c); $("tabCross").setAttribute("aria-selected", c); $("tabSat").tabIndex = c ? -1 : 0; $("tabCross").tabIndex = c ? 0 : -1; $("paneSat").hidden = c; $("paneCross").hidden = !c; stop();
    if (c) { const ring = row.clock === "ring", short = row.clock === "short", ok = ["regional", "short", "ring"].includes(row.clock); $("crossBox").hidden = !ok; $("crossText").textContent = !ok ? "This case has no launch or return path, so there is no flight preview." : ring ? "Follow a vehicle through the ring on one of its three slanted paths, from 495 to 505 km." : short ? "Follow a vehicle between 495 and 2,005 km. The path is a straight line fixed in space." : "Follow a vehicle between 155 and 2,005 km. The radial path turns with the selected point on Earth.";
      const list = ring ? meta.paths.map((_, i) => [i, `Path ${i + 1}`]) : short ? [[0, "Fixed line"]] : row.sites.map(i => [i, `${meta.sites[i].name} · ${meta.sites[i].country}`]), old = $("site").value, want = list.find(x => String(x[0]) === old) || list.find(x => /^Jiuquan/.test(x[1])) || list[0]; $("siteLabel").textContent = ring || short ? "Path" : "Launch site"; if (ok) { options($("site"), list, want[0]); $("speed").value = ring ? 1 : 60; } trip(); }
    else { if (was === "cross") { S.home(); $("speed").value = 60; } trip(); }
  }
  function trip() {
    stop(); const out = $("way").value === "out"; crossing = tab === "cross" ? OE.track(row, +$("site").value, out, meta) : null; if (crossing) crossing.out = out; S.track = crossing; at(0); $("slider").max = limit(); $("slider").step = limit() < 100 ? .1 : 1; $("end").textContent = N(Math.round(limit())) + " s"; $("nowLabel").textContent = crossing ? "Crossing time" : "Elapsed time"; $("trip").hidden = !crossing; $("trip").className = out ? "" : "in"; $("hint").hidden = !!crossing;
    if (crossing) { const m = crossing.at(crossing.time / 2), off = row.clock === "ring" ? 9 : 58; S.zoom = row.clock === "ring" ? 7 : 1.1; S.L = Math.atan2(m[1], m[0]) - off * Math.PI / 180; S.b = Math.max(-60, Math.min(60, Math.asin(m[2] / Math.hypot(...m)) * 90 / Math.PI)) * Math.PI / 180; if (row.clock === "ring") S.b = Math.asin(m[2] / Math.hypot(...m)); S.draw(); }
    titles();
  }
  function titles() {
    const imp = row.status === "imported", fam = imp ? "Local import" : meta.families[row.family]; $("kicker").textContent = fam + (regional(row) ? ` · C${row.rule}` : "") + (crossing ? " · Path preview" : "");
    $("name").textContent = crossing ? crossing.out ? "Outward crossing" : "Inward crossing" : regional(row) ? meta.rules[row.rule] : row.title; $("sub").textContent = crossing ? `${$("site").selectedOptions[0].text} · ${N(Math.round(crossing.time))} seconds` : head.sub;
  }
  $("tabSat").onclick = () => setTab("sat"); $("tabCross").onclick = () => setTab("cross"); for (const t of ["tabSat", "tabCross"]) $(t).onkeydown = ev => { if (ev.key === "ArrowLeft" || ev.key === "ArrowRight") { const o = $(t === "tabSat" ? "tabCross" : "tabSat"); o.click(); o.focus(); } }; $("site").onchange = $("way").onchange = trip;

  /* Table. */
  const COLS = OE.HEADER.split(",").slice(0, 17); $("head").append((() => { const r = el("tr"); r.append(...COLS.map(c => el("th", c.replace(/_/g, " "), { scope: "col" }))); return r; })());
  const pages = () => Math.max(1, Math.ceil(sel.count / 50));
  function rows(jump) {
    if ($("table").hidden) return; page = Math.min(Math.max(0, page), pages() - 1); $("rows").textContent = sel.count === L.count ? `${N(L.count)} satellites` : `${N(sel.count)} of ${N(L.count)} satellites`; $("page").value = page + 1; $("pages").textContent = "of " + N(pages()); $("first").disabled = $("prev").disabled = page === 0; $("next").disabled = $("last").disabled = page >= pages() - 1; $("csv").disabled = $("gz").disabled = false;
    const out = []; for (let j = page * 50; j < Math.min(sel.count, page * 50 + 50); j++) { const n = OE.nth(sel, j), r = OE.row(L, n), tr = el("tr", undefined, { onclick: () => choosePoint(n) }); tr.setAttribute("aria-selected", n === chosen); COLS.forEach((c, i) => { const td = el("td"); if (!i) td.append(el("button", N(r.id), { ariaLabel: `Select satellite ${r.id}` })); else td.textContent = typeof r[c] === "number" && !Number.isInteger(r[c]) ? r[c].toFixed(/_km$/.test(c) ? 3 : 4) : r[c]; tr.append(td); }); out.push(tr); }
    $("body").replaceChildren(...out); if (jump) { const t = $("body").querySelector("[aria-selected=true]"); if (t) t.scrollIntoView({ block: "center", inline: "start" }); } else $("scroll").scrollTop = $("scroll").scrollTop;
  }
  function view(table) { $("stage").hidden = table; $("table").hidden = !table; $("viewOrbit").setAttribute("aria-pressed", !table); $("viewTable").setAttribute("aria-pressed", table); if (table) { stop(); if (chosen !== null && OE.rankIn(sel, chosen) >= 0) page = Math.floor(OE.rankIn(sel, chosen) / 50); rows(true); } else S.resize(); }
  $("viewOrbit").onclick = () => view(false); $("viewTable").onclick = () => view(true); const turn = p => { page = p; rows(); $("scroll").scrollTop = 0; }; $("first").onclick = () => turn(0); $("prev").onclick = () => turn(page - 1); $("next").onclick = () => turn(page + 1); $("last").onclick = () => turn(pages() - 1); $("page").onchange = () => turn((parseInt($("page").value.replace(/\D/g, ""), 10) || 1) - 1);

  /* Import and export. */
  let abort = null; const busy = async (text, work) => { abort = new AbortController(); $("busyText").textContent = text; $("bar").value = 0; $("busy").showModal(); try { return await work(x => { $("bar").value = x; }, abort.signal); } finally { abort = null; $("busy").close(); } }; $("stop").onclick = () => abort && abort.abort(); $("busy").oncancel = ev => { ev.preventDefault(); if (abort) abort.abort(); };
  const save = async gz => { try { const part = sel.count !== L.count, b = await busy("Writing the table…", (p, s) => OE.csv(L, sel, row.epoch || "", gz, p, s)), a = el("a", undefined, { href: URL.createObjectURL(b), download: `${row.id}${part ? "_selection" : ""}.csv${gz ? ".gz" : ""}` }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 60000); } catch (e) { note("Not saved", e.message); } }; $("csv").onclick = () => save(false); $("gz").onclick = () => save(true);
  const note = (title, ...body) => { $("infoTitle").textContent = title; $("infoBody").replaceChildren(...body.map(b => typeof b === "string" ? el("p", b) : b)); $("info2").showModal(); };
  $("open").onclick = () => $("file").click();
  $("file").onchange = async () => {
    const f = $("file").files[0]; $("file").value = ""; if (!f) return; let x, known = null;
    try { x = await busy(`Checking ${f.name}…`, (p, s) => OE.read(f, p, s)); } catch (e) { return note("Table not opened", e.message, "The scenario on screen has not changed."); }
    for (const c of x.count ? cases.filter(c => c.count === x.count && c.layout && (c.epoch || "") === x.epoch) : []) { try { if (OE.same(x, await fetchLayout(c.layout))) { known = c; if (f.name.startsWith(c.id + ".")) break; } } catch (e) { /* a missing layout only means no match */ } }
    if (known) show(known); else show({ id: f.name.replace(/\.csv(\.gz)?$/i, "") || "import", title: f.name, family: "import", status: "imported", count: x.count, clock: "none", sites: [], epoch: x.epoch, support: 86400, evidence: "Opened from a local file. The orbits are consistent, but this table matches no computed case, so no access rule has been checked." }, x);
  };

  /* Case list, details, help. */
  function list() { const q = $("query").value.trim().toLowerCase().replace(/,/g, ""), f = $("pick").value, hit = cases.filter(c => (!f || c.family === f) && q.split(/\s+/).every(w => `${c.id} ${c.count ?? ""} ${c.status} ${meta.families[c.family]} ${c.title.replace(/,/g, "")} ${c.rule ? meta.rules[c.rule] : ""}`.toLowerCase().includes(w)));
    $("found").textContent = `${N(hit.length)} ${hit.length === 1 ? "case" : "cases"}`; $("items").replaceChildren(...hit.map(c => { const b = el("button", undefined, { onclick: () => { $("list").close(); show(c); } }); if (c === row) b.setAttribute("aria-current", "true"); b.append(el("span", c.title), el("span", c.count == null ? "—" : N(c.count)), el("small", `${meta.families[c.family]} · ${c.id}`), el("small", STATUS[c.status] || c.status)); return b; })); }
  $("browse").onclick = () => { $("query").value = $("pick").value = ""; list(); $("list").showModal(); $("query").focus(); const c = $("items").querySelector("[aria-current]"); if (c) c.scrollIntoView({ block: "center" }); }; $("query").oninput = $("pick").onchange = list;
  $("details").onclick = () => { const r = row, f = [["Case", r.id], ["Status", STATUS[r.status] || r.status], ["Additional satellites", r.count == null ? "None recorded" : N(r.count)]], add = (k, v) => { if (v != null && v !== "") f.push([k, v]); };
    add("Ceiling", r.upper != null && N(r.upper) || null); add("Spacing capacity", r.spacing != null ? N(r.spacing) : null); add("Removed satellites", r.spacing != null && r.count != null ? N(r.spacing - r.count) : null); add("Launch sites", r.sites && r.sites.length || null); add("Longest wait", r.wait != null ? r.wait + " s" : null); add("Longest wait without additions", r.wait_floor != null ? r.wait_floor + " s" : null); add("Center closures that break the rule", r.failures != null && r.centers != null ? `${r.failures} of ${r.centers}` : null); add("Time covered", r.support ? N(r.support) + " s" : null); add("Start", r.epoch || "Not defined"); add("Full table", r.file && r.count != null ? "Table view, Save CSV.gz" : null); note(r.title, r.evidence || "", facts(f)); };
  $("help").onclick = () => note("About this viewer", $("helpText").content.cloneNode(true), `Globe drawn with ${S.renderer()}${S.maps ? "" : ", simplified surface without map images"}.`);

  /* Scene buttons and switches. */
  $("in").onclick = () => S.scale(1.3); $("out").onclick = () => S.scale(1 / 1.3); $("home").onclick = () => S.home(); $("full").onclick = () => document.fullscreenElement ? document.exitFullscreen() : $("stage").requestFullscreen().catch(() => note("Full screen is not available", "This browser does not allow it here."));
  $("sSites").onchange = ev => { S.show.sites = ev.target.checked; S.draw(); }; $("sPaths").onchange = ev => { S.show.paths = ev.target.checked; S.draw(); }; $("sAdd").onchange = ev => { S.show.additions = ev.target.checked; S.draw(); };
  $("sTraffic").onchange = async ev => { const box = ev.target; if (box.checked && !OE.objects) { try { await script("traffic.js"); S.setTraffic(OE.objects); } catch (e) { box.checked = false; return note("Traffic not loaded", e.message); } } S.show.traffic = box.checked; S.draw(); };
  addEventListener("keydown", ev => { if (ev.key === "Escape" && !document.querySelector("dialog[open]") && !document.fullscreenElement) clear(); }); addEventListener("resize", () => row && filtersChart()); const filtersChart = () => { const m = new Map(); for (const g of L.groups) { const x = m.get(g.level); if (x) x.n += g.n; else m.set(g.level, { h: g.h, n: g.n }); } chart(m); };
  const linked = () => byId.get(new URLSearchParams(location.hash.slice(1)).get("case")); addEventListener("hashchange", () => { const c = linked(); if (c && c !== row) show(c); });
  S.home(); OE.ready = show(linked() || byId.get(START)).then(() => script("maps.js")).then(() => S.setMaps(OE.images)).catch(() => S.draw()); OE.app = { S, state: () => ({ row, L, sel, chosen, playing, crossing, page }) };
})();
