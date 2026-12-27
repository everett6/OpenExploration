/* Globe, satellites, sites and paths. WebGL 2 draws the globe and points; a plain canvas does the same work when it is missing. */
(function () {
  "use strict";
  const OE = globalThis.OE, R = OE.R, D = 5.5, K = Math.sqrt(D * D - 1), TAU = 2 * Math.PI, RAD = Math.PI / 180, SKY = [5 / 255, 15 / 255, 32 / 255];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2], clamp = (x, a, b) => Math.min(b, Math.max(a, x));
  const ball = (L, b) => [Math.cos(b) * Math.cos(L), Math.cos(b) * Math.sin(L), Math.sin(b)];
  const QUAD = `#version 300 es
in vec2 p; void main(){ gl_Position=vec4(p,0.,1.); }`;
  const GLOBE = `#version 300 es
precision highp float; out vec4 o; uniform vec2 mid; uniform float rho,theta,around,maps; uniform vec3 e,a,v,sun; uniform sampler2D day,night;
const float D=5.5,K=sqrt(29.25); const vec3 SKY=vec3(5.,15.,32.)/255.; const float PI=3.14159265;
void main(){ vec2 d=gl_FragCoord.xy-mid; float r=length(d)/rho; vec3 blue=vec3(.32,.66,1.);
  if(r>=1.){ o=vec4(SKY+blue*.55*exp(-(r-1.)*42.),1.); return; }
  vec2 u=d/(K*rho); float q=1.+dot(u,u), s=(D-sqrt(max(0.,D*D-q*(D*D-1.))))/q; vec3 n=D*e+s*(-e+u.x*a+u.y*v);
  float lat=asin(clamp(n.z,-1.,1.)), lon=atan(n.y,n.x)-theta; vec2 t=vec2(lon/(2.*PI)+.5,.5-lat/PI); vec3 c,l;
  if(maps>.5){ c=textureLod(day,t,log2(float(textureSize(day,0).x)/around)).rgb; l=textureLod(night,t,log2(float(textureSize(night,0).x)/around)).rgb; }
  else { vec2 g=abs(fract(vec2(lon,lat)*6./PI+.5)-.5); c=mix(vec3(.10,.27,.42),vec3(.35,.60,.72),step(min(g.x,g.y),.03)); l=vec3(0.); }
  float w=smoothstep(-.12,.22,dot(n,sun)); vec3 x=mix(c*.20+l*1.1,c*1.12,w); float rim=pow(r,14.); o=vec4(mix(x,blue*(.25+.6*w),rim*.6),1.); }`;
  const POINT = `#version 300 es
in vec2 p; uniform vec2 size; uniform float px; void main(){ gl_Position=vec4(p.x/size.x*2.-1.,1.-p.y/size.y*2.,0.,1.); gl_PointSize=px; }`;
  const DOT = `#version 300 es
precision mediump float; uniform vec4 color; out vec4 o; void main(){ float r=length(gl_PointCoord-.5)*2.; float k=color.a*(1.-smoothstep(.65,1.,r)); o=vec4(color.rgb*k,k); }`;

  OE.Scene = function (host, under, over, changed) {
    const S = this, ctx = over.getContext("2d"); let gl = null, plain = null, prog, buf, tex = null, W = 0, H = 0, dpr = 1, asked = false, rgb = null;
    Object.assign(S, { t: 0, theta0: 0, L: 0, b: 24 * RAD, zoom: 1, hmax: 2000, sun: [1, 0, 0], show: { additions: true, traffic: false, sites: true, paths: true }, sites: [], active: [], track: null, age: 0, chosen: null, traces: [], maps: false });
    let pts = { n: 0 }, sky = { n: 0 }; const siteXY = [];

    const compile = (vs, fs) => { const p = gl.createProgram(); for (const [k, s] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) { const h = gl.createShader(k); gl.shaderSource(h, s); gl.compileShader(h); if (!gl.getShaderParameter(h, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(h)); gl.attachShader(p, h); }
      gl.bindAttribLocation(p, 0, "p"); gl.linkProgram(p); if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p)); const u = {}; for (let i = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i--;) { const n = gl.getActiveUniform(p, i).name; u[n] = gl.getUniformLocation(p, n); } return { p, u }; };
    const flat = () => { gl = null; const c = under.cloneNode(); under.replaceWith(c); under = c; plain = c.getContext("2d"); };
    try {
      gl = under.getContext("webgl2", { alpha: false, antialias: false, powerPreference: "low-power" }); if (!gl) throw new Error("no WebGL 2");
      prog = { globe: compile(QUAD, GLOBE), dot: compile(POINT, DOT) }; buf = { quad: gl.createBuffer(), dots: gl.createBuffer() };
      gl.bindBuffer(gl.ARRAY_BUFFER, buf.quad); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); gl.enableVertexAttribArray(0);
      under.addEventListener("webglcontextlost", ev => { ev.preventDefault(); flat(); S.resize(); });
    } catch (e) { flat(); }
    S.renderer = () => gl ? "WebGL 2" : "Canvas 2D";

    S.setMaps = async images => {
      const load = src => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = src; }), im = await Promise.all([load(images.day), load(images.night)]);
      if (gl) { const most = gl.getParameter(gl.MAX_TEXTURE_SIZE), fit = i => { if (i.width <= most) return i; const c = document.createElement("canvas"); c.width = most; c.height = most / 2; c.getContext("2d").drawImage(i, 0, 0, c.width, c.height); return c; };
        tex = im.map(fit).map(i => { const x = gl.createTexture(); gl.bindTexture(gl.TEXTURE_2D, x); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, i); gl.generateMipmap(gl.TEXTURE_2D);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE); return x; }); }
      rgb = im.map(i => { const c = document.createElement("canvas"); c.width = 1024; c.height = 512; const x = c.getContext("2d", { willReadFrequently: true }); x.drawImage(i, 0, 0, 1024, 512); return x.getImageData(0, 0, 1024, 512).data; }); S.maps = true; S.draw();
    };

    /* Camera: inertial, so it stays still while the Earth turns. */
    const frame = () => {
      const e = ball(S.L, S.b), a = [-Math.sin(S.L), Math.cos(S.L), 0], v = [e[1] * a[2] - e[2] * a[1], e[2] * a[0] - e[0] * a[2], e[0] * a[1] - e[1] * a[0]], s = 1 + Math.max(2005, S.hmax) / R;
      return { e, a, v, rho: S.zoom * Math.min(.47 * W, .47 * H, .52 * H - Math.min(42, .115 * H)) / (K * s / Math.sqrt(D * D - s * s)) };
    };
    S.rho = () => frame().rho;
    /** Screen place of a point in Earth radii, or null when it is hidden. */
    S.project = (X, f = frame()) => { const z = dot(X, f.e); if (z >= D) return null; const k = K * f.rho / (D - z), x = k * dot(X, f.a), y = k * dot(X, f.v); return D * z < 1 && x * x + y * y < f.rho * f.rho ? null : [W / 2 + x, .48 * H - y]; };
    S.theta = (t = S.t) => S.theta0 + TAU * t / OE.SIDEREAL;
    const siteAt = s => ball(s.lon * RAD + S.theta(), s.lat * RAD);
    S.home = () => { S.L = S.theta0 + 22 * RAD; S.b = 24 * RAD; S.zoom = 1; S.draw(); };
    S.turn = (dx, dy) => { const k = 1 / Math.max(80, frame().rho); S.L -= dx * k; S.b = clamp(S.b + dy * k, -89 * RAD, 89 * RAD); S.draw(); };
    S.scale = k => { S.zoom = clamp(S.zoom * k, .55, 16); S.draw(); };
    S.face = X => { S.L = Math.atan2(X[1], X[0]); S.b = clamp(Math.atan2(X[2], Math.hypot(X[0], X[1])), -89 * RAD, 89 * RAD); S.draw(); };

    /* Additions: cached bases, one sine and cosine per group. */
    S.setPoints = (L, list) => {
      const n = list.length, B = new Float32Array(6 * n), G = new Uint32Array(n), used = [], seen = new Map();
      for (let i = 0; i < n; i++) { const { gi, g, m } = OE.locate(L, list[i]), b = OE.basis(g, m), r = g.r / R; for (let k = 0; k < 6; k++) B[6 * i + k] = r * b[k]; if (!seen.has(gi)) { seen.set(gi, used.length); used.push(g); } G[i] = seen.get(gi); }
      pts = { n, list, B, G, used, c: new Float32Array(used.length), s: new Float32Array(used.length), xy: new Float32Array(2 * n), at: new Uint32Array(n), shown: 0 };
    };
    S.setTraffic = o => { sky = { n: o.n, el: o.el, X: new Float32Array(3 * o.n), xy: new Float32Array(2 * o.n), t: NaN, shown: 0 }; };
    const moveTraffic = () => {           // two-body motion with the slow drift of node and perigee: for display only
      if (sky.t === S.t) return; sky.t = S.t; const { el, X, n } = sky, t = S.t;
      for (let i = 0; i < n; i++) { const o = 9 * i, a = el[o], e = el[o + 1], M = (el[o + 5] + el[o + 6] * t) % TAU, w = el[o + 4] + el[o + 8] * t, N = el[o + 3] + el[o + 7] * t; let E = M + e * Math.sin(M); for (let k = 0; k < 3; k++) E -= (E - e * Math.sin(E) - M) / (1 - e * Math.cos(E));
        const p = a * (Math.cos(E) - e), q = a * Math.sqrt(1 - e * e) * Math.sin(E), cw = Math.cos(w), sw = Math.sin(w), u = p * cw - q * sw, v = p * sw + q * cw, ci = Math.cos(el[o + 2]), cN = Math.cos(N), sN = Math.sin(N);
        X[3 * i] = u * cN - v * ci * sN; X[3 * i + 1] = u * sN + v * ci * cN; X[3 * i + 2] = v * Math.sin(el[o + 2]); }
    };
    const place = (P, f, get) => {       // project a whole set; keeps visible points only
      const { e, a, v, rho } = f, k = K * rho, r2 = rho * rho, X = [0, 0, 0], cx = W / 2, cy = .48 * H; let j = 0;
      for (let i = 0; i < P.n; i++) { get(i, X); const z = X[0] * e[0] + X[1] * e[1] + X[2] * e[2]; if (z >= D) continue; const h = k / (D - z), x = h * (X[0] * a[0] + X[1] * a[1]), y = h * (X[0] * v[0] + X[1] * v[1] + X[2] * v[2]); if (D * z < 1 && x * x + y * y < r2) continue; P.xy[2 * j] = cx + x; P.xy[2 * j + 1] = cy - y; if (P.at) P.at[j] = i; j++; }
      P.shown = j;
    };
    S.where = (L, n, t = S.t) => { const { g, m } = OE.locate(L, n), b = OE.basis(g, m), c = Math.cos(g.rate * t), s = Math.sin(g.rate * t); return [0, 1, 2].map(k => g.r / R * (b[k] * c + b[k + 3] * s)); };

    const dots = (P, rgba, px) => {
      if (!P.shown) return;
      if (gl) { const { p, u } = prog.dot; gl.useProgram(p); gl.bindBuffer(gl.ARRAY_BUFFER, buf.dots); gl.bufferData(gl.ARRAY_BUFFER, P.xy.subarray(0, 2 * P.shown), gl.STREAM_DRAW); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0); gl.uniform2f(u.size, W, H); gl.uniform1f(u.px, px * dpr); gl.uniform4f(u.color, ...rgba); gl.drawArrays(gl.POINTS, 0, P.shown); }
      else { plain.fillStyle = `rgba(${rgba.slice(0, 3).map(x => Math.round(255 * x))},${rgba[3]})`; const s = px * .8; for (let i = 0; i < P.shown; i++) plain.fillRect(P.xy[2 * i] - s / 2, P.xy[2 * i + 1] - s / 2, s, s); }
    };
    const globe = f => {
      if (gl) { const { p, u } = prog.globe; gl.viewport(0, 0, under.width, under.height); gl.disable(gl.BLEND); gl.useProgram(p); gl.bindBuffer(gl.ARRAY_BUFFER, buf.quad); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
        gl.uniform2f(u.mid, W / 2 * dpr, .52 * H * dpr); gl.uniform1f(u.rho, f.rho * dpr); gl.uniform1f(u.theta, S.theta() % TAU); gl.uniform1f(u.around, TAU * K / (D - 1) * f.rho * dpr); /* screen pixels once around the Earth, at the middle of the globe */ gl.uniform1f(u.maps, tex ? 1 : 0); gl.uniform3f(u.e, ...f.e); gl.uniform3f(u.a, ...f.a); gl.uniform3f(u.v, ...f.v); gl.uniform3f(u.sun, ...S.sun);
        if (tex) { tex.forEach((x, i) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, x); }); gl.uniform1i(u.day, 0); gl.uniform1i(u.night, 1); } gl.drawArrays(gl.TRIANGLES, 0, 3); gl.enable(gl.BLEND); gl.blendFunc(gl.ONE, gl.ONE_MINUS_SRC_ALPHA); return; }
      plain.setTransform(dpr, 0, 0, dpr, 0, 0); plain.fillStyle = "#050F20"; plain.fillRect(0, 0, W, H);
      const x0 = Math.max(0, W / 2 - f.rho), x1 = Math.min(W, W / 2 + f.rho), y0 = Math.max(0, .48 * H - f.rho), y1 = Math.min(H, .48 * H + f.rho), q = Math.max(1, Math.sqrt((x1 - x0) * (y1 - y0) / 90000)), w = Math.max(1, Math.ceil((x1 - x0) / q)), h = Math.max(1, Math.ceil((y1 - y0) / q)), im = new ImageData(w, h), o = im.data, th = S.theta();
      for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) { const dx = x0 + (i + .5) * (x1 - x0) / w - W / 2, dy = .48 * H - y0 - (j + .5) * (y1 - y0) / h, r = Math.hypot(dx, dy) / f.rho; if (r >= 1) continue; const x = dx / (K * f.rho), y = dy / (K * f.rho), Q = 1 + x * x + y * y, s = (D - Math.sqrt(Math.max(0, D * D - Q * (D * D - 1)))) / Q;
        const n = [0, 1, 2].map(k => D * f.e[k] + s * (-f.e[k] + x * f.a[k] + y * f.v[k])), la = Math.asin(clamp(n[2], -1, 1)), lo = Math.atan2(n[1], n[0]) - th, day = clamp((dot(n, S.sun) + .12) / .34, 0, 1), k = 4 * (j * w + i), at = 4 * (clamp(Math.floor((.5 - la / Math.PI) * 512), 0, 511) * 1024 + (Math.floor((lo / TAU + .5) * 1024) % 1024 + 1024) % 1024);
        const grid = Math.min(...[lo, la].map(z => { const g = z * 6 / Math.PI + .5; return Math.abs(g - Math.floor(g) - .5); })) < .03;
        for (let c = 0; c < 3; c++) { const a = rgb ? rgb[0][at + c] : grid ? [89, 153, 184][c] : [26, 69, 107][c]; o[k + c] = (a * .2 + (rgb ? rgb[1][at + c] : 0) * 1.1) * (1 - day) + a * 1.12 * day; } o[k + 3] = 255; }
      const t = document.createElement("canvas"); t.width = w; t.height = h; t.getContext("2d").putImageData(im, 0, 0); plain.save(); plain.beginPath(); plain.arc(W / 2, .48 * H, f.rho, 0, TAU); plain.clip(); plain.drawImage(t, x0, y0, x1 - x0, y1 - y0); plain.restore();
      plain.strokeStyle = "rgba(82,168,255,.7)"; plain.lineWidth = 1.5; plain.beginPath(); plain.arc(W / 2, .48 * H, f.rho, 0, TAU); plain.stroke();
    };
    const curve = (f, at, n) => { ctx.beginPath(); let on = false; for (let i = 0; i <= n; i++) { const p = S.project(at(i / n), f); if (p) on ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1]); on = !!p; } ctx.stroke(); };
    const orbit = (f, L, n, color, width) => { const { g, m } = OE.locate(L, n), b = OE.basis(g, m), r = g.r / R; ctx.strokeStyle = color; ctx.lineWidth = width; curve(f, u => { const c = Math.cos(TAU * u), s = Math.sin(TAU * u); return [0, 1, 2].map(k => r * (b[k] * c + b[k + 3] * s)); }, 240); };
    const spot = (p, r, fill, ring) => { ctx.beginPath(); ctx.arc(p[0], p[1], r, 0, TAU); ctx.fillStyle = fill; ctx.fill(); if (ring) { ctx.lineWidth = 1.5; ctx.strokeStyle = ring; ctx.stroke(); } };

    const paint = () => {
      asked = false; if (!W || !H) return; const f = frame(); globe(f); siteXY.length = 0;
      if (S.show.traffic && sky.n) { moveTraffic(); const X = sky.X; place(sky, f, (i, o) => { o[0] = X[3 * i]; o[1] = X[3 * i + 1]; o[2] = X[3 * i + 2]; }); dots(sky, [.72, .74, .86, .55], 1.7); }
      if (S.show.additions && pts.n) { pts.used.forEach((g, k) => { pts.c[k] = Math.cos(g.rate * S.t); pts.s[k] = Math.sin(g.rate * S.t); }); const { B, G, c, s } = pts; place(pts, f, (i, o) => { const j = 6 * i, x = c[G[i]], y = s[G[i]]; o[0] = B[j] * x + B[j + 3] * y; o[1] = B[j + 1] * x + B[j + 4] * y; o[2] = B[j + 2] * x + B[j + 5] * y; }); dots(pts, [.40, .90, .95, pts.n > 600000 ? .12 : pts.n > 60000 ? .4 : pts.n > 20000 ? .6 : .92], pts.n > 60000 ? 1.3 : pts.n > 20000 ? 2 : 2.7); }
      else pts.shown = 0;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0); ctx.clearRect(0, 0, W, H); ctx.lineJoin = ctx.lineCap = "round";
      if (S.show.paths && S.layout) for (const n of S.traces) orbit(f, S.layout, n, "rgba(160,215,235,.38)", 1);
      if (S.show.sites) S.sites.forEach((s, i) => { const p = S.project(siteAt(s), f), used = S.active.includes(i); if (p) { siteXY.push([i, p]); spot(p, i === S.site ? 6 : 4, used ? "#FF5AB7" : "#050F20", i === S.site ? "#fff" : used ? "rgba(255,255,255,.75)" : "#FF5AB7"); } });
      if (S.chosen !== null && S.layout) { orbit(f, S.layout, S.chosen, "#FFC463", 1.6); const p = S.project(S.where(S.layout, S.chosen), f); if (p) spot(p, 5, "#FFC463", "#fff"); }
      if (S.track) { const { at, time, out } = S.track, u = clamp(S.age / time, 0, 1), X = a => at(a).map(x => x / R), color = out ? "#76EAD6" : "#FFE066"; ctx.strokeStyle = color; ctx.lineWidth = 2; ctx.setLineDash([1, 6]); curve(f, k => X(time * (u + (1 - u) * k)), 80); ctx.setLineDash([]); ctx.lineWidth = 3; if (u > 0) curve(f, k => X(time * u * k), 80);
        for (const a of [0, time]) { const p = S.project(X(a), f); if (p) spot(p, 3.5, "#050F20", color); }
        const h = time / 400, p = S.project(X(S.age), f), a = S.project(X(Math.max(0, S.age - h)), f), b = S.project(X(Math.min(time, S.age + h)), f); if (p && a && b) { ctx.save(); ctx.translate(p[0], p[1]); ctx.rotate(Math.atan2(b[1] - a[1], b[0] - a[0])); ctx.beginPath(); ctx.moveTo(12, 0); ctx.lineTo(-8, 7); ctx.lineTo(-4, 0); ctx.lineTo(-8, -7); ctx.closePath(); ctx.fillStyle = color; ctx.fill(); ctx.strokeStyle = "#050F20"; ctx.lineWidth = 1.2; ctx.stroke(); ctx.restore(); } S.vehicle = p; }
      changed();
    };
    S.draw = () => { if (!asked) { asked = true; requestAnimationFrame(paint); } };
    S.paint = paint;
    S.resize = () => { W = host.clientWidth; H = host.clientHeight; dpr = Math.min(2, devicePixelRatio || 1); for (const c of [under, over]) { c.width = Math.round(W * dpr); c.height = Math.round(H * dpr); } S.draw(); };
    new ResizeObserver(S.resize).observe(host);

    /** Nearest visible site or satellite. */
    S.pick = (x, y, reach) => {
      let best = reach * reach, hit = null; for (const [i, p] of siteXY) { const d = (p[0] - x) ** 2 + (p[1] - y) ** 2; if (d < best) { best = d; hit = { site: i }; } } if (hit) return hit;
      for (let j = 0; j < pts.shown; j++) { const d = (pts.xy[2 * j] - x) ** 2 + (pts.xy[2 * j + 1] - y) ** 2; if (d < best) { best = d; hit = { n: pts.list[pts.at[j]] }; } } return hit;
    };
    const fingers = new Map(); let moved = 0, spread = 0; const gap = () => { const [a, b] = [...fingers.values()]; return Math.hypot(a[0] - b[0], a[1] - b[1]); };
    over.addEventListener("pointerdown", ev => { over.setPointerCapture(ev.pointerId); if (!fingers.size) moved = 0; fingers.set(ev.pointerId, [ev.clientX, ev.clientY]); if (fingers.size === 2) { spread = gap(); moved = 99; } });
    over.addEventListener("pointermove", ev => { const q = fingers.get(ev.pointerId); if (!q) return; const dx = ev.clientX - q[0], dy = ev.clientY - q[1]; q[0] = ev.clientX; q[1] = ev.clientY; moved += Math.abs(dx) + Math.abs(dy); if (fingers.size === 1 && moved > 4) S.turn(dx, dy); else if (fingers.size === 2) { const g = gap(); if (spread > 0 && g > 0) S.scale(g / spread); spread = g; } });
    const up = ev => { if (!fingers.delete(ev.pointerId) || ev.type !== "pointerup" || moved > 4) return; const b = over.getBoundingClientRect(); S.onpick(S.pick(ev.clientX - b.left, ev.clientY - b.top, ev.pointerType === "touch" ? 18 : 9)); };
    over.addEventListener("pointerup", up); over.addEventListener("pointercancel", up);
    over.addEventListener("wheel", ev => { ev.preventDefault(); S.scale(Math.exp(-clamp(ev.deltaY * (ev.deltaMode ? 30 : 1), -200, 200) * .0015)); }, { passive: false });
    over.addEventListener("keydown", ev => { const k = { ArrowLeft: () => S.turn(24, 0), ArrowRight: () => S.turn(-24, 0), ArrowUp: () => S.turn(0, 24), ArrowDown: () => S.turn(0, -24), "+": () => S.scale(1.2), "=": () => S.scale(1.2), "-": () => S.scale(1 / 1.2), Home: S.home }[ev.key]; if (k) { ev.preventDefault(); k(); } });
  };
})();
