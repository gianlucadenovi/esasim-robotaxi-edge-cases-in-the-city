// ── EsaSim block ──────────────────────────────────────────────────────
// City map · click to go (ws-city-map-click-to-go) · version 4 · view, JavaScript: function render(ctx)
// A live map of a driving simulation's city (streets, lights, route, car): click a street to send the vehicle there.
// Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
// Saved: 2026-12-12
//
// Inputs   ctx.input("id") gives { files, stream }; ctx.rows("id"), ctx.json("id"), ctx.text("id")
//   data        Stream                    Data · the drive's live channels: site, car, lights, nav
// Settings ctx.params.key
//   (none)
// EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
// ── end of EsaSim block header ────────────────────────────────────────

// City map: the drive's streets, traffic lights, route and car, from its live data (site, car, lights, nav).
// Click a street to send the car there: the drive plans the way (shortest, few turns), leaves at the next intersection
// it can turn at, and goes. "Anywhere" picks a destination at random. Wheel: zoom; drag: move; "Follow" keeps the car
// in the middle.
function render(ctx) {
  var el = ctx.el;
  el.innerHTML = "";
  el.style.cssText = "position:relative;width:100%;height:100%;background:#0b1017;overflow:hidden;font-family:Inter,system-ui,sans-serif";
  var cv = document.createElement("canvas"); cv.style.cssText = "position:absolute;inset:0;width:100%;height:100%;cursor:crosshair";
  el.appendChild(cv);
  var bar = document.createElement("div"); bar.style.cssText = "position:absolute;left:10px;top:10px;display:flex;gap:6px;z-index:2";
  el.appendChild(bar);
  function btn(label, fn) { var b = document.createElement("button"); b.textContent = label; b.style.cssText = "background:rgba(20,28,40,.9);color:#e6e9ef;border:1px solid #33405a;border-radius:6px;padding:4px 10px;font-size:12px;cursor:pointer"; b.onclick = fn; bar.appendChild(b); return b; }
  var info = document.createElement("div"); info.style.cssText = "position:absolute;left:10px;bottom:10px;color:#c9d1de;font-size:12px;background:rgba(10,14,22,.85);border:1px solid #26324a;border-radius:6px;padding:6px 10px;z-index:2;max-width:60%";
  el.appendChild(info);
  var note = document.createElement("div"); note.style.cssText = "position:absolute;right:10px;top:10px;color:#8fa0b8;font-size:12px;z-index:2";
  note.textContent = "Click a street to send the robotaxi there"; el.appendChild(note);
  var view = { cx: 0, cy: -120, scale: 1.2, follow: false };
  var bFollow = btn("Follow", function () { view.follow = !view.follow; bFollow.style.background = view.follow ? "rgba(47,140,255,.5)" : "rgba(20,28,40,.9)"; draw(); });
  btn("Whole city", function () { view.follow = false; fit(); draw(); });
  btn("Anywhere", function () { send({ control: "random", value: true }, "Asked for a destination anywhere in the city"); });
  var D = { site: null, car: null, lights: null, nav: null }, pending = null;
  // The 3D views show the drive 3.5 s behind its newest data (their "delay", so the motion stays smooth); the map shows
  // the same moment, so its car and its traffic lights agree with what the cameras show.
  var DELAY = 3.5;
  function read() {
    // for each channel, the item of the latest time at or before that moment (not merely the last one received: after a
    // reconnection the stream can bring older items again at its end)
    var st = (ctx.input("data") || {}).stream || [];
    var tmax = -1e9, j0 = Math.max(0, st.length - 3000);
    for (var j = st.length - 1; j >= j0; j--) if (+st[j].t > tmax) tmax = +st[j].t;
    var cut = tmax - DELAY, best = {}, first = null;
    for (var i = st.length - 1; i >= j0; i--) {
      var it = st[i], ch = it.channel, t = +it.t;
      if (ch !== "site" && ch !== "car" && ch !== "lights" && ch !== "nav") continue;
      if (ch === "site" && (!first || t < first.t)) first = { t: t, d: it.data };
      if (t > cut) continue;
      if (!best[ch] || t > best[ch].t) best[ch] = { t: t, d: it.data };
    }
    if (!best.site && first) best.site = first;
    ["site", "car", "lights", "nav"].forEach(function (k) { if (best[k]) D[k] = best[k].d; });
  }
  function fit() {
    var r = D.site && D.site.roads; if (!r || !r.length) return;
    var x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    for (var i = 0; i + 1 < r.length; i += 2) { x0 = Math.min(x0, r[i]); x1 = Math.max(x1, r[i]); y0 = Math.min(y0, r[i + 1]); y1 = Math.max(y1, r[i + 1]); }
    var w = cv.clientWidth || 800, h = cv.clientHeight || 500;
    view.cx = (x0 + x1) / 2; view.cy = (y0 + y1) / 2; view.scale = Math.min((w - 60) / (x1 - x0 + 40), (h - 60) / (y1 - y0 + 40));
  }
  function toScreen(x, y) { var w = cv.width, h = cv.height, dpr = window.devicePixelRatio || 1; return [w / 2 + (x - view.cx) * view.scale * dpr, h / 2 - (y - view.cy) * view.scale * dpr]; }
  function toWorld(px, py) { var dpr = window.devicePixelRatio || 1, w = cv.width / dpr, h = cv.height / dpr; return [view.cx + (px - w / 2) / view.scale, view.cy - (py - h / 2) / view.scale]; }
  var fitted = false;
  function draw() {
    var dpr = window.devicePixelRatio || 1, w = Math.max(10, el.clientWidth), h = Math.max(10, el.clientHeight);
    if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); }
    var g = cv.getContext("2d"); g.fillStyle = "#0b1017"; g.fillRect(0, 0, cv.width, cv.height);
    var s = D.site;
    if (!s) { g.fillStyle = "#8fa0b8"; g.font = 14 * dpr + "px Inter, sans-serif"; g.fillText("The map appears when the drive starts.", 20 * dpr, 60 * dpr); info.textContent = ""; return; }
    if (!fitted) { fit(); fitted = true; }
    if (view.follow && D.car && D.car.pos) { view.cx = D.car.pos[0]; view.cy = D.car.pos[1]; }
    var k = view.scale * dpr, r = s.roads || [], i, a, b;
    g.lineCap = "round";
    g.strokeStyle = "#1f2732"; g.lineWidth = Math.max(2, 17 * k);
    for (i = 0; i + 3 < r.length; i += 4) { a = toScreen(r[i], r[i + 1]); b = toScreen(r[i + 2], r[i + 3]); g.beginPath(); g.moveTo(a[0], a[1]); g.lineTo(b[0], b[1]); g.stroke(); }
    g.strokeStyle = "#3c4757"; g.lineWidth = Math.max(1.5, 7.4 * k);
    for (i = 0; i + 3 < r.length; i += 4) { a = toScreen(r[i], r[i + 1]); b = toScreen(r[i + 2], r[i + 3]); g.beginPath(); g.moveTo(a[0], a[1]); g.lineTo(b[0], b[1]); g.stroke(); }
    // names
    g.fillStyle = "#7f8ca1"; g.font = Math.max(9, Math.min(13, 4.5 * view.scale)) * dpr + "px Inter, sans-serif"; g.textAlign = "center"; g.textBaseline = "middle";
    (s.names || []).forEach(function (nm) { var p = toScreen(nm[0], nm[1]); g.save(); g.translate(p[0], p[1]); if (nm[3] === 90) g.rotate(-Math.PI / 2); g.fillText(nm[2], 0, -9 * k - 6 * dpr); g.restore(); });
    // the route
    var rt = s.route || []; g.strokeStyle = "#2f8cff"; g.lineWidth = Math.max(2.5, 2.2 * k); g.beginPath();
    for (i = 0; i + 1 < rt.length; i += 2) { a = toScreen(rt[i], rt[i + 1]); if (i) g.lineTo(a[0], a[1]); else g.moveTo(a[0], a[1]); } g.stroke();
    // lights
    var L = D.lights && D.lights.s; (s.lights || []).forEach(function (xy, n) {
      var p = toScreen(xy[0], xy[1]); var ns = L ? L.charAt(2 * n) : "", ew = L ? L.charAt(2 * n + 1) : "";
      function col(c) { return c === "g" ? "#38d39f" : c === "y" ? "#ffb000" : c === "r" ? "#ff3b2a" : "#56627a"; }
      var d = Math.max(2.5, 5 * k);
      g.fillStyle = col(ns); g.fillRect(p[0] - d / 2, p[1] - 2.2 * d, d, d); g.fillRect(p[0] - d / 2, p[1] + 1.2 * d, d, d);
      g.fillStyle = col(ew); g.fillRect(p[0] - 2.2 * d, p[1] - d / 2, d, d); g.fillRect(p[0] + 1.2 * d, p[1] - d / 2, d, d);
    });
    // the destination, and a destination asked for but not planned yet
    if (s.dest) { var dd = toScreen(s.dest[0], s.dest[1]); pin(g, dd, "#ff4d5a", dpr); }
    if (pending) { var pp = toScreen(pending[0], pending[1]); pin(g, pp, "#ffb000", dpr); }
    // the car
    if (D.car && D.car.pos) {
      var c = toScreen(D.car.pos[0], D.car.pos[1]), yaw = (+D.car.yaw || 0) * Math.PI / 180, z = 9 * dpr;
      g.save(); g.translate(c[0], c[1]); g.rotate(-yaw);
      g.fillStyle = "#ffffff"; g.strokeStyle = "#0b1017"; g.lineWidth = 2 * dpr;
      g.beginPath(); g.moveTo(z * 1.4, 0); g.lineTo(-z, z * 0.85); g.lineTo(-z * 0.5, 0); g.lineTo(-z, -z * 0.85); g.closePath(); g.fill(); g.stroke(); g.restore();
    }
    var n = D.nav || {}, car = D.car || {};
    info.innerHTML = "<b>Ride " + (n.trip || 1) + "</b> to <b>" + (n.dest || s.dest_name || "-") + "</b> · " + ((+n.left_m || 0) / 1000).toFixed(2) + " km to go" +
      (n.arrived ? " · <span style='color:#38d39f'>arrived</span>" : n.turn && n.turn !== "arrive" ? " · then " + n.turn + " onto " + (n.onto || "") + " in " + Math.round(+n.dist || 0) + " m" : "") +
      "<br>" + Math.round(+car.kmh || 0) + " km/h · " + (car.mode || "") + " · driven " + ((+car.odo || 0) / 1000).toFixed(2) + " km";
  }
  function pin(g, p, col, dpr) { g.fillStyle = col; g.beginPath(); g.arc(p[0], p[1] - 16 * dpr, 7 * dpr, 0, 7); g.fill(); g.beginPath(); g.moveTo(p[0] - 5 * dpr, p[1] - 12 * dpr); g.lineTo(p[0], p[1]); g.lineTo(p[0] + 5 * dpr, p[1] - 12 * dpr); g.fill(); }
  function send(data, msg) {
    if (!ctx.send) { note.textContent = "This view cannot send to the run here."; return; }
    Promise.resolve(ctx.send("control", data)).then(function () { note.textContent = msg; }, function (e) { note.textContent = "Not sent: " + ((e && e.message) || e) + " (is a run going?)"; });
  }
  // mouse: click = destination, drag = pan, wheel = zoom
  var drag = null, moved = false;
  cv.addEventListener("mousedown", function (e) { drag = [e.offsetX, e.offsetY, view.cx, view.cy]; moved = false; });
  window.addEventListener("mousemove", function (e) {
    if (!drag) return; var dx = e.offsetX - drag[0], dy = e.offsetY - drag[1];
    if (Math.abs(dx) + Math.abs(dy) > 4) { moved = true; view.follow = false; }
    if (moved && e.target === cv) { view.cx = drag[2] - dx / view.scale; view.cy = drag[3] + dy / view.scale; draw(); }
  });
  window.addEventListener("mouseup", function (e) {
    if (drag && !moved && e.target === cv) {
      var w = toWorld(e.offsetX, e.offsetY); pending = w; draw();
      send({ control: "goal", value: [Math.round(w[0] * 10) / 10, Math.round(w[1] * 10) / 10] }, "Destination sent: the route appears in a moment");
    }
    drag = null;
  });
  cv.addEventListener("wheel", function (e) {
    e.preventDefault(); var before = toWorld(e.offsetX, e.offsetY);
    view.scale = Math.max(0.3, Math.min(12, view.scale * (e.deltaY < 0 ? 1.15 : 1 / 1.15)));
    var after = toWorld(e.offsetX, e.offsetY); view.cx += before[0] - after[0]; view.cy += before[1] - after[1]; draw();
  }, { passive: false });
  ctx.on("update", function () { read(); if (pending && D.site && D.site.dest && Math.hypot(D.site.dest[0] - pending[0], D.site.dest[1] - pending[1]) < 60) pending = null; draw(); });
  ctx.on("resize", draw);
  read(); draw();
  setInterval(function () { if (view.follow) draw(); }, 250);
}
