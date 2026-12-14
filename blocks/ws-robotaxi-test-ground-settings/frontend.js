// ── EsaSim block ──────────────────────────────────────────────────────
// Robotaxi test ground settings (ws-robotaxi-test-ground-settings) · version 2 · view, JavaScript: function render(ctx)
// The world the trained driver is tested in: weather, hour, cars driving and parked, route; starts a test drive and changes the world live while it goes on
// Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
// Saved: 2026-12-14
//
// Inputs   ctx.input("id") gives { files, stream }; ctx.rows("id"), ctx.json("id"), ctx.text("id")
//   data        Stream                    Data · optional · the drive's live stream (env channel: what it has now)
// Settings ctx.params.key
//   node        text      Drive node = "drive"
// EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
// ── end of EsaSim block header ────────────────────────────────────────

/* The test ground's settings: the world the trained driver is tested in. Set them, then Start a test drive; while a
   drive goes on, every change is sent to it at once (the weather, the hour, how many cars drive and park), and the
   3D view, the cameras and the lidars follow. */
function render(ctx) {
  var node = String(ctx.params.node || "drive");
  var D = { weather: "clear", hour: 10, traffic_cars: 14, parked_cars: 26, seed: 201, drive_min: 0, route_m: 3000 };
  var S = Object.assign({}, D, (ctx.state || {}).tg || {});
  var WX = [["clear", "Clear"], ["cloudy", "Cloudy"], ["drizzle", "Drizzle"], ["rain", "Rain"], ["fog", "Fog"]];
  var pill = "border:1px solid var(--line);border-radius:8px;background:var(--panel-2);color:var(--ink);font:inherit;padding:6px 10px";
  ctx.el.innerHTML = '<div class="viz-pad" style="display:flex;flex-direction:column;gap:12px;font-size:13px">'
    + '<div style="display:flex;align-items:center;gap:8px"><b style="font-size:14px">Test ground</b><span class="st viz-muted" style="flex:1;text-align:right"></span></div>'
    + '<div><div class="viz-muted" style="margin-bottom:6px">Weather</div><div class="wx" style="display:flex;gap:6px;flex-wrap:wrap"></div></div>'
    + row("hour", "Hour of the day", 0, 23.5, 0.5)
    + row("traffic_cars", "Cars driving around the robotaxi", 0, 60, 1)
    + row("parked_cars", "Parked cars near it", 0, 80, 1)
    + '<div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px">'
    + num("seed", "Route and lights (seed)") + num("drive_min", "Drive for (min, 0: until stopped)") + num("route_m", "Each ride (m)") + '</div>'
    + '<div style="display:flex;gap:8px;align-items:center"><button class="go" style="' + pill + ';background:#3b5bdb;border-color:#3b5bdb;color:#fff;font-weight:600;cursor:pointer">Start a test drive</button>'
    + '<span class="note viz-muted" style="font-size:12px"></span></div>'
    + '<div class="now viz-muted" style="font-size:12px"></div></div>';
  function row(k, label, lo, hi, step) {
    return '<label style="display:flex;flex-direction:column;gap:4px"><span style="display:flex"><span class="viz-muted" style="flex:1">' + label + '</span><b data-v="' + k + '"></b></span>'
      + '<input type="range" data-k="' + k + '" min="' + lo + '" max="' + hi + '" step="' + step + '" style="width:100%;accent-color:#5c7cfa"></label>';
  }
  function num(k, label) {
    return '<label style="display:flex;flex-direction:column;gap:4px"><span class="viz-muted" style="font-size:12px">' + label + '</span><input type="number" data-n="' + k + '" style="' + pill + ';width:100%;box-sizing:border-box"></label>';
  }
  var FMT = { hour: function (v) { var h = Math.floor(v), m = Math.round((v - h) * 60); return (h < 10 ? "0" : "") + h + ":" + (m < 10 ? "0" : "") + m; }, traffic_cars: String, parked_cars: String };
  var el = ctx.el, wx = el.querySelector(".wx"), note = el.querySelector(".note"), st = el.querySelector(".st");
  WX.forEach(function (w) {
    var b = document.createElement("button"); b.textContent = w[1]; b.dataset.w = w[0];
    b.style.cssText = pill + ";cursor:pointer"; b.onclick = function () { set("weather", w[0]); };
    wx.appendChild(b);
  });
  function paint() {
    wx.querySelectorAll("button").forEach(function (b) { var on = b.dataset.w === S.weather; b.style.background = on ? "#5c7cfa" : "var(--panel-2)"; b.style.color = on ? "#fff" : "var(--ink)"; b.style.borderColor = on ? "#5c7cfa" : "var(--line)"; });
    el.querySelectorAll("input[data-k]").forEach(function (r) { r.value = S[r.dataset.k]; el.querySelector('[data-v="' + r.dataset.k + '"]').textContent = FMT[r.dataset.k](+S[r.dataset.k]); });
    el.querySelectorAll("input[data-n]").forEach(function (r) { if (document.activeElement !== r) r.value = S[r.dataset.n]; });
    var on = running();
    el.querySelector(".go").textContent = on ? "A test drive is going on" : "Start a test drive";
    el.querySelector(".go").disabled = on; el.querySelector(".go").style.opacity = on ? 0.6 : 1;
    st.textContent = on ? "live: changes go to the drive at once" : "set the world, then start";
  }
  function keep() { var s = Object.assign({}, ctx.state || {}); s.tg = S; ctx.saveState(s); }
  function running() { return !!(ctx.run && ctx.run.active); }
  var LIVE = { weather: "weather", hour: "hour", traffic_cars: "traffic_cars", parked_cars: "parked_cars" }, tm = {}, touched = {};
  function set(k, v) {
    S[k] = v; touched[k] = Date.now(); keep(); paint();
    if (!running() && LIVE[k]) note.textContent = "No test drive is running: this is used when you press Start a test drive.";
    if (running() && LIVE[k] && typeof ctx.send === "function") {
      clearTimeout(tm[k]);
      tm[k] = setTimeout(function () {
        ctx.send("control", { control: LIVE[k], value: v }).then(function () { note.textContent = "Sent: " + k.replace("_", " ") + " " + (FMT[k] ? FMT[k](+v) : v); },
          function (e) { note.textContent = (e && e.message) || "Could not reach the drive."; });
      }, 250);
    }
  }
  el.querySelectorAll("input[data-k]").forEach(function (r) {
    r.addEventListener("input", function () { el.querySelector('[data-v="' + r.dataset.k + '"]').textContent = FMT[r.dataset.k](+r.value); });
    r.addEventListener("change", function () { set(r.dataset.k, +r.value); });
  });
  el.querySelectorAll("input[data-n]").forEach(function (r) { r.addEventListener("change", function () { S[r.dataset.n] = +r.value || 0; keep(); }); });
  el.querySelector(".go").onclick = function () {
    if (!ctx.run) { note.textContent = "This view cannot start runs here."; return; }
    var p = {}; p[node] = { weather: S.weather, cam_hour: +S.hour, traffic_cars: +S.traffic_cars, parked_cars: +S.parked_cars,
                             seed: +S.seed, drive_min: +S.drive_min, route_m: +S.route_m };
    keep(); note.textContent = "Starting…";
    ctx.run({ params: p }).then(function () { note.textContent = "Started: the student drives (the first picture comes in about a minute)."; paint(); },
      function (e) { note.textContent = (e && e.message) || "Could not start."; });
  };
  // what the drive says it has now (its "env" messages)
  function update() {
    var x = ctx.input("data"), s = (x && x.stream) || [], last = null;
    for (var i = s.length - 1; i >= 0; i--) if (s[i].channel === "env" && s[i].data) { last = s[i].data; break; }
    el.querySelector(".now").textContent = last ? ("The drive now: " + last.weather + " · " + FMT.hour(+last.hour) + " · " + last.traffic_cars + " cars driving · " + last.parked_cars + " parked") : "";
    // while a drive runs, the dialog shows what the drive has (a change of yours is kept 10 s while it travels there)
    if (last && running()) {
      var moved = false;
      ["weather", "hour", "traffic_cars", "parked_cars"].forEach(function (k) {
        if (last[k] == null || Date.now() - (touched[k] || 0) < 10000) return;
        var v = k === "weather" ? String(last[k]) : +last[k];
        if (S[k] !== v) { S[k] = v; moved = true; }
      });
      if (moved) keep();
    }
    paint();
  }
  if (ctx.keepAcrossRuns) ctx.keepAcrossRuns();
  ctx.on("update", update);
  if (ctx.on) ctx.on("run", paint);
  update();
}
