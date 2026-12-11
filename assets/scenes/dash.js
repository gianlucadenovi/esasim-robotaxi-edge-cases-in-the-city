// The dashboard's two 12.3-inch screens, drawn live (8 times a second) as textures on the car's dash.
// Left, behind the wheel: the instrument cluster, laid out like the IONIQ 5 N's (motor and battery temperatures on the
// left, the speedometer arc in the middle with the charge/power bar, the trip on the right, the status row below).
// Right, the centre screen: navigation (the streets round the car, heading up, the route, the next turn, the arrival).
// The screens sit 2 mm in front of the model's dark screen glass, where its two display panels are (in the model's frame:
// x left, y up, z forward; the cluster from x 0.22 to 0.51 m, the centre screen from -0.14 to 0.15 m, 0.99 to 1.11 m up).
var THREE = S.THREE;
var W = 1024, H = 424;
var SCREENS = { cluster: { x0: 0.222, x1: 0.508 }, nav: { x0: -0.138, x1: 0.148 } }, Y0 = 0.992, Y1 = 1.108, Z = 0.716;
var cv = {}, tex = {}, made = false, tries = 0, acc = 0, site = null, siteSeen = null;
function canvas(name) {
  var c = document.createElement("canvas"); c.width = W; c.height = H; cv[name] = c;
  var t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; tex[name] = t;
  return t;
}
function make() {
  var car = null; S.root.traverse(function (o) { if (!car && o.name === "car") car = o; });
  if (!car) return false;
  var frame = null; car.traverse(function (o) { if (!frame && o.children && o.children.some(function (c) { return c.name === "susp_fl"; })) frame = o; });
  if (!frame) return false;
  ["cluster", "nav"].forEach(function (k) {
    var s = SCREENS[k], w = s.x1 - s.x0, h = Y1 - Y0;
    var m = new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: canvas(k), toneMapped: false }));
    m.position.set((s.x0 + s.x1) / 2, (Y0 + Y1) / 2, Z);
    m.rotation.y = Math.PI;                      // facing the driver (-z); the picture's right toward the car's right (-x)
    m.name = "screen_" + k; frame.add(m);
  });
  return true;
}
function v(path, d) { var x = S.value(path); return x == null || x === "" ? d : x; }
function latest(ch) {
  var now = S.time(), it = S.stream(), best = null;
  for (var i = it.length - 1; i >= 0; i--) { var x = it[i]; if (x.channel !== ch) continue; if (!(+x.t > now)) return x.data; if (!best) best = x.data; }
  return best;
}
function fmtTime(s) { s = Math.max(0, Math.round(+s || 0)); var h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60; return h + ":" + (m < 10 ? "0" : "") + m; }
var FONT = "Inter, Segoe UI, Arial, sans-serif";
// ---- the cluster
var TICKS = [0, 20, 40, 60, 80, 100, 120, 150, 180, 210, 240, 270, 300];
function spdAngle(k) {                            // the arc from 215 deg (0 km/h) to -35 deg (300), ticks evenly spaced
  var i = 0; while (i < TICKS.length - 2 && k > TICKS[i + 1]) i++;
  var f = Math.max(0, Math.min(1, (k - TICKS[i]) / (TICKS[i + 1] - TICKS[i]))), u = (i + f) / (TICKS.length - 1);
  return (215 - 250 * u) * Math.PI / 180;
}
function cluster(g) {
  g.fillStyle = "#05070a"; g.fillRect(0, 0, W, H);
  var grd = g.createRadialGradient(W / 2, H * 0.55, 30, W / 2, H * 0.55, 420); grd.addColorStop(0, "rgba(40,50,70,0.35)"); grd.addColorStop(1, "rgba(0,0,0,0)");
  g.fillStyle = grd; g.fillRect(0, 0, W, H);
  var kmh = Math.abs(+v("car.kmh", 0)), cx = W / 2, cy = 250, R = 165;
  // the arc and ticks
  g.lineWidth = 3; g.strokeStyle = "rgba(200,210,230,0.55)"; g.beginPath(); g.arc(cx, cy, R, -spdAngle(0), -spdAngle(300)); g.stroke();
  g.lineWidth = 7; g.strokeStyle = "#e23b2e"; g.beginPath(); g.arc(cx, cy, R - 3, -spdAngle(0), -spdAngle(Math.min(300, kmh)), false); g.stroke();
  g.textAlign = "center"; g.textBaseline = "middle";
  for (var k = 0; k <= 300; k += 10) {
    var a = spdAngle(k), major = TICKS.indexOf(k) >= 0, r0 = major ? R - 16 : R - 9;
    g.strokeStyle = major ? "#f2f4f8" : "rgba(210,215,225,0.6)"; g.lineWidth = major ? 3 : 1.5;
    g.beginPath(); g.moveTo(cx + Math.cos(a) * R, cy - Math.sin(a) * R); g.lineTo(cx + Math.cos(a) * r0, cy - Math.sin(a) * r0); g.stroke();
    if (major) { g.fillStyle = "#f2f4f8"; g.font = "bold 23px " + FONT; g.fillText(String(k), cx + Math.cos(a) * (R - 38), cy - Math.sin(a) * (R - 38)); }
  }
  // the needle
  var an = spdAngle(Math.min(300, kmh)); g.strokeStyle = "#ff3b2a"; g.lineWidth = 5;
  g.beginPath(); g.moveTo(cx + Math.cos(an) * (R - 60), cy - Math.sin(an) * (R - 60)); g.lineTo(cx + Math.cos(an) * (R + 6), cy - Math.sin(an) * (R + 6)); g.stroke();
  // the digital speed, the autonomy level, the charge / power bar
  g.fillStyle = "#ffffff"; g.font = "bold 76px " + FONT; g.fillText(String(Math.round(kmh)), cx, cy - 8);
  g.font = "20px " + FONT; g.fillStyle = "#c9d1de"; g.fillText("km/h", cx, cy + 34);
  g.font = "bold 20px " + FONT; g.fillStyle = "#9ec9ff"; g.fillText("L4 AUTO", cx, cy - 68);
  var pp = +v("car.pp", 0), bx = cx - 70, bw = 140, by = cy + 64;
  g.fillStyle = "rgba(255,255,255,0.15)"; g.fillRect(bx, by, bw, 6);
  g.fillStyle = pp < 0 ? "#38d39f" : "#e23b2e"; var bz = bx + bw * 0.25; g.fillRect(pp < 0 ? bz + pp * bw * 0.25 : bz, by - 2, Math.abs(pp) * (pp < 0 ? bw * 0.25 : bw * 0.75), 10);
  g.fillStyle = "#ffffff"; g.fillRect(bz - 1, by - 6, 2, 18);
  g.font = "bold 15px " + FONT; g.fillStyle = "#58a6ff"; g.fillText("CHG", bx - 6, by + 22); g.fillStyle = "#e6e9ef"; g.fillText("PWR", bx + bw + 4, by + 22);
  // the speed limit sign
  var lim = +v("car.limit", 40), lim_mph = Math.round(lim / 1.609 / 5) * 5;
  g.fillStyle = "#ffffff"; g.fillRect(246, 168, 56, 70); g.strokeStyle = "#111"; g.lineWidth = 3; g.strokeRect(249, 171, 50, 64);
  g.fillStyle = "#111"; g.font = "bold 11px " + FONT; g.fillText("SPEED", 274, 184); g.fillText("LIMIT", 274, 197); g.font = "bold 27px " + FONT; g.fillText(String(lim_mph), 274, 220);
  // left: temperatures
  g.textAlign = "left"; g.fillStyle = "#e6e9ef"; g.font = "22px " + FONT; g.fillText("Motor Temp.", 70, 70);
  function tline(lbl, val, y) {
    g.font = "16px " + FONT; g.fillStyle = "#c9d1de"; g.fillText(lbl, 74, y - 14);
    g.fillStyle = "rgba(255,255,255,0.25)"; g.fillRect(74, y + 4, 30, 6); g.fillStyle = "#9ec9ff"; g.fillRect(74, y + 4, 30 * Math.max(0.05, Math.min(1, (val - 0) / 120)), 6);
    g.fillStyle = "#ffffff"; g.font = "bold 46px " + FONT; g.textAlign = "right"; g.fillText(String(Math.round(val)), 188, y); g.textAlign = "left";
    g.font = "22px " + FONT; g.fillText("°C", 194, y + 6);
  }
  tline("Front", +v("car.tf", 21), 122); tline("Rear", +v("car.tr", 24), 186);
  g.font = "22px " + FONT; g.fillStyle = "#e6e9ef"; g.fillText("Battery Temp.", 70, 246); tline("", +v("car.tb", 15), 296);
  // right: the trip
  g.font = "22px " + FONT; g.fillStyle = "#e6e9ef"; g.fillText("Since Last Reset", 760, 110);
  function rline(l, val, unit, y) { g.font = "20px " + FONT; g.fillStyle = "#c9d1de"; g.fillText(l, 760, y); g.textAlign = "right"; g.fillStyle = "#ffffff"; g.font = "bold 25px " + FONT; g.fillText(val, 930, y); g.font = "16px " + FONT; g.fillStyle = "#c9d1de"; g.fillText(unit, 985, y); g.textAlign = "left"; }
  rline("Trip", (+v("car.trip_km", 0)).toFixed(1), "km", 152); rline("Timer", fmtTime(v("car.trip_s", 0)), "h:m", 190);
  var kk = v("car.kmkwh", null); rline("Avg.", kk == null ? "--.-" : (+kk).toFixed(1), "km/kWh", 228);
  // the top status icons: lane keeping (green when driving), the autonomy symbol
  g.fillStyle = "#38d39f"; g.font = "bold 16px " + FONT; g.textAlign = "center"; g.fillText("LKA", 360, 40);
  g.fillStyle = "#ffb000"; g.fillText("ADS ON", 470, 40);
  var light = String(v("car.light", "") || "");
  if (light) { g.fillStyle = light === "red" ? "#ff3b2a" : light === "yellow" ? "#ffb000" : "#38d39f"; g.beginPath(); g.arc(860, 40, 10, 0, 7); g.fill(); g.fillStyle = "#c9d1de"; g.textAlign = "left"; g.font = "15px " + FONT; g.fillText("signal ahead", 876, 41); g.textAlign = "center"; }
  // the bottom row
  g.textAlign = "left"; g.font = "bold 16px " + FONT; g.fillStyle = "#e6e9ef"; g.fillText("AUTO", 230, 372); g.fillText("HOLD", 230, 390);
  g.fillStyle = "#38d39f"; g.font = "bold 19px " + FONT; g.fillText("READY", 290, 382);
  g.fillStyle = "rgba(255,255,255,0.08)"; g.fillRect(360, 356, 300, 50);
  g.fillStyle = "#ffffff"; g.font = "21px " + FONT; g.fillText(Math.round(+v("car.out_c", 9)) + "°C", 380, 382);
  g.font = "bold 30px " + FONT; g.textAlign = "center"; g.fillText(String(v("car.gear", "D")), 620, 382);
  g.textAlign = "left"; g.font = "21px " + FONT; g.fillText("⚡ " + Math.round(+v("car.range_km", 0)) + "km", 690, 382);
  var soc = +v("car.soc", 80); g.fillStyle = "#3fa9f5"; g.fillRect(810, 372, 34 * soc / 100, 16); g.strokeStyle = "#cfd6e2"; g.lineWidth = 1.5; g.strokeRect(810, 372, 34, 16);
  g.fillStyle = "#ffffff"; g.fillText(Math.round(soc) + "%", 852, 382);
  g.textAlign = "right"; g.fillText(Math.round(+v("car.odo_total_km", 3315)) + "km", 1000, 382);
  // the driving state, small, under the speed
  g.textAlign = "center"; g.font = "15px " + FONT; g.fillStyle = "#8fa0b8"; g.fillText(String(v("car.mode", "")), cx, cy + 108);
}
// the direction lights on the cluster: green arrows at the top corners, flashing as the lamps do (about 1.5 times a second)
function blinkOn() { return ((S.time() || 0) * 1.5) % 1 < 0.5; }
function arrows(g) {
  var b = String(v("car.blink", "") || ""), on = blinkOn();
  [["l", 70, -1], ["r", W - 70, 1]].forEach(function (a) {
    var lit = on && (b === a[0] || b === "h");
    g.fillStyle = lit ? "#2bff7a" : "#1c2a22"; g.beginPath();
    var x = a[1], y = 52, d = a[2];
    g.moveTo(x + d * 30, y); g.lineTo(x, y - 24); g.lineTo(x, y - 11); g.lineTo(x - d * 28, y - 11); g.lineTo(x - d * 28, y + 11); g.lineTo(x, y + 11); g.lineTo(x, y + 24); g.closePath(); g.fill();
  });
}
// ---- the navigation screen
function nav(g) {
  g.fillStyle = "#0c1118"; g.fillRect(0, 0, W, H);
  // heading up: the car's heading from its own orientation (the quaternion the 3D car is drawn with), so the arrow points up
  // whatever the car does; the model's nose is its -y axis. (The heading angle in the data jumps from 180 to -180 degrees,
  // and the view's smoothing between those two swung the map round.)
  var p = v("car.pos", null), n = latest("nav") || {}, qq = v("car.quat", null), yaw = 0;
  if (qq && qq.length === 4) {
    var qx = qq[0], qy = qq[1], qz = qq[2], qw = qq[3];
    yaw = Math.atan2(-(1 - 2 * (qx * qx + qz * qz)), -2 * (qx * qy - qw * qz));
  }
  if (!site || !p) { g.fillStyle = "#c9d1de"; g.font = "26px " + FONT; g.textAlign = "center"; g.fillText("Navigation", W / 2, H / 2); return; }
  var mx = 620, my = 300, sc = 1.55;                // the car's place on the screen, pixels per metre
  function P(x, y) { var dx = x - p[0], dy = y - p[1]; var c = Math.cos(-yaw + Math.PI / 2), s = Math.sin(-yaw + Math.PI / 2); return [mx + (c * dx - s * dy) * sc, my - (s * dx + c * dy) * sc]; }
  g.save(); g.beginPath(); g.rect(0, 0, W, H); g.clip();
  // the blocks (dark) and the streets (lighter, 15 m wide with the sidewalks)
  var r = site.roads || [];
  g.lineCap = "round"; g.strokeStyle = "#2b3442"; g.lineWidth = 15 * sc;
  for (var i = 0; i + 3 < r.length; i += 4) { var a = P(r[i], r[i + 1]), b = P(r[i + 2], r[i + 3]); g.beginPath(); g.moveTo(a[0], a[1]); g.lineTo(b[0], b[1]); g.stroke(); }
  g.strokeStyle = "#465163"; g.lineWidth = 7.4 * sc;
  for (i = 0; i + 3 < r.length; i += 4) { a = P(r[i], r[i + 1]); b = P(r[i + 2], r[i + 3]); g.beginPath(); g.moveTo(a[0], a[1]); g.lineTo(b[0], b[1]); g.stroke(); }
  // the route
  var rt = site.route || []; g.strokeStyle = "#2f8cff"; g.lineWidth = 6; g.beginPath();
  for (i = 0; i + 1 < rt.length; i += 2) { var q = P(rt[i], rt[i + 1]); if (i) g.lineTo(q[0], q[1]); else g.moveTo(q[0], q[1]); } g.stroke();
  if (site.dest) { var dd = P(site.dest[0], site.dest[1]); g.fillStyle = "#ff4d5a"; g.beginPath(); g.arc(dd[0], dd[1] - 14, 10, 0, 7); g.fill(); g.beginPath(); g.moveTo(dd[0] - 7, dd[1] - 9); g.lineTo(dd[0], dd[1]); g.lineTo(dd[0] + 7, dd[1] - 9); g.fill(); }
  // the traffic lights near
  var L = latest("lights"), ls = site.lights || [];
  // each intersection: the north-south signals' colour on its north and south sides, the east-west signals' on its east
  // and west sides (as on the city map), so the light the car faces is the one on the car's side of the crossing
  function lc(c) { return c === "g" ? "#38d39f" : c === "y" ? "#ffb000" : "#ff3b2a"; }
  if (L && L.s) ls.forEach(function (xy, k) {
    var a2 = P(xy[0], xy[1]); if (a2[0] < 0 || a2[0] > W || a2[1] < 0 || a2[1] > H) return;
    [[0, 9, 0], [0, -9, 0], [9, 0, 1], [-9, 0, 1]].forEach(function (o) {
      var q = P(xy[0] + o[0], xy[1] + o[1]); g.fillStyle = lc(L.s.charAt(2 * k + o[2])); g.beginPath(); g.arc(q[0], q[1], 5, 0, 7); g.fill();
    });
  });
  // street names
  g.font = "16px " + FONT; g.fillStyle = "#aeb8c8"; g.textAlign = "center";
  (site.names || []).forEach(function (nm) { var a3 = P(nm[0], nm[1]); if (a3[0] > 380 && a3[0] < W - 20 && a3[1] > 20 && a3[1] < H - 20) g.fillText(nm[2], a3[0], a3[1]); });
  // the car
  g.fillStyle = "#ffffff"; g.beginPath(); g.moveTo(mx, my - 16); g.lineTo(mx + 11, my + 12); g.lineTo(mx, my + 6); g.lineTo(mx - 11, my + 12); g.closePath(); g.fill();
  g.restore();
  // the next turn panel
  g.fillStyle = "rgba(8,12,18,0.92)"; g.fillRect(0, 0, 360, H);
  var turn = n.turn || "straight", arrow = turn === "left" ? "⬑" : turn === "right" ? "⬏" : turn === "arrive" ? "⚑" : turn === "u-turn" ? "↶" : "⬆";
  g.textAlign = "left"; g.fillStyle = "#ffffff"; g.font = "bold 64px " + FONT; g.fillText(arrow, 26, 80);
  var dist = +n.dist || 0, dtxt = dist >= 1000 ? (dist / 1000).toFixed(1) + " km" : Math.round(dist / 10) * 10 + " m";
  g.font = "bold 44px " + FONT; g.fillText(n.arrived ? "Arrived" : dtxt, 110, 78);
  g.font = "22px " + FONT; g.fillStyle = "#c9d1de";
  g.fillText(n.arrived ? "Passenger drop-off" : turn === "arrive" ? "Destination on " + (n.onto || "") : (turn === "left" ? "Turn left onto " : turn === "right" ? "Turn right onto " : "Continue on ") + (n.onto || ""), 28, 130);
  g.fillStyle = "#7d8ba0"; g.font = "18px " + FONT; g.fillText("Now on " + (n.street || "-"), 28, 166);
  g.fillStyle = "#1d2633"; g.fillRect(20, H - 120, 320, 96);
  var eta = +n.eta_s || 0, left = +n.left_m || 0;
  g.fillStyle = "#ffffff"; g.font = "bold 30px " + FONT; g.fillText(Math.max(1, Math.round(eta / 60)) + " min", 36, H - 74);
  g.font = "22px " + FONT; g.fillStyle = "#c9d1de"; g.fillText((left / 1000).toFixed(1) + " km", 180, H - 74);
  g.fillStyle = "#8fa0b8"; g.font = "18px " + FONT; g.fillText("to " + (n.dest || site.dest_name || ""), 36, H - 40);
  g.textAlign = "right"; g.fillStyle = "#8fa0b8"; g.font = "16px " + FONT; g.fillText("GPS " + (+v("car.lat", 0)).toFixed(5) + ", " + (+v("car.lon", 0)).toFixed(5), W - 16, H - 16);
}
S.on("step", function (dt) {
  if (!made) { if (tries++ % 30 === 0) made = make(); if (!made) return; }
  acc += dt || 0.016; if (acc < 0.125) return; acc = 0;
  var s = latest("site"); if (s && s !== siteSeen) { site = s; siteSeen = s; }
  var gc = cv.cluster.getContext("2d"); cluster(gc); arrows(gc); tex.cluster.needsUpdate = true;
  nav(cv.nav.getContext("2d")); tex.nav.needsUpdate = true;
});
