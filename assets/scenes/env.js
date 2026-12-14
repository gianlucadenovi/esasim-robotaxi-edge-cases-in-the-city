// The test ground: the drive decides the hour and the weather (its settings, the Settings dialog, or this view's Weather
// control and clock buttons while it runs) and says so on "env" every 2 s; this view follows it, so what is drawn here
// is what the robotaxi's cameras see.
// It loads before look.js and weather.js and leaves them as they are: the clock of look.js is shown the drive's hour
// (its step is run with the scene's time moved to that hour), and weather.js is handed the drive's weather as if the
// Weather control had been set. The Drive the city view, without this script, keeps its own clock and weather.
// The Weather control and the clock's "1 h" buttons are sent to the drive (its cameras, lidars and the student follow);
// what was asked is shown here at once and kept until the drive reports it (or 20 s pass), so the view does not flick
// back while the drive's answer is on its way.
var ENV = null, envScan = 0, lastWx = null;
var WXS = ["clear", "cloudy", "drizzle", "rain", "fog"], pendWx = null, pendUntil = 0;
var pendHr = null, pendHrUntil = 0, hrSendT = null;
function shiftNow() { try { return +(localStorage.getItem("robotaxi.hourShift") || 0) || 0; } catch (e) { return 0; } }
var lastShift = shiftNow();
function hourShown() { return pendHr != null ? pendHr : (ENV && ENV.hour != null ? +ENV.hour : null); }
function sendDrive(name, value) {
  try { var p = S.send(name, value); if (p && p.catch) p.catch(function () { }); } catch (e) { }
}
var controlFns = [], on0 = S.on;
S.on = function (ev, fn) {
  if (ev === "control") controlFns.push(fn);
  if (ev === "step" && typeof fn === "function" && /light\(dt\)/.test(String(fn))) {   // look.js's light and clock
    var lightStep = fn;
    fn = function (dt) {
      var h = hourShown();
      if (h == null) return lightStep(dt);
      var t0 = S.time, want = ((h - 12 - shiftNow()) % 24 + 24) % 24 * 60;              // look.js: hour = 12 + shift + t / 60
      S.time = function () { return want; };
      try { return lightStep(dt); } finally { S.time = t0; }
    };
  }
  return on0.call(S, ev, fn);
};
on0.call(S, "control", function (name, value) {
  if (name !== "weather") return;
  var v = String(value || "").toLowerCase();
  if (WXS.indexOf(v) >= 0) { pendWx = v; pendUntil = Date.now() + 20000; lastWx = v; sendDrive("weather", v); }
  else { pendWx = null; lastWx = null; }        // "as it is": back to what the drive has
});
on0.call(S, "data", function () {});
on0.call(S, "step", function (dt) {
  // the clock's buttons (look.js keeps their shift in localStorage): an hour earlier or later for the drive itself
  var sh = shiftNow();
  if (sh !== lastShift) {
    var d = ((sh - lastShift) % 24 + 24) % 24; if (d > 12) d -= 24;
    lastShift = sh;
    var base = hourShown(); if (base == null) base = 10;
    pendHr = ((Math.round((base + d) * 2) / 2) % 24 + 24) % 24; pendHrUntil = Date.now() + 20000;
    clearTimeout(hrSendT);
    hrSendT = setTimeout(function () { if (pendHr != null) sendDrive("hour", pendHr); }, 350);   // a held button: once, at the end
  }
  envScan += dt || 0.016;
  if (envScan < 0.5) return;
  envScan = 0;
  var it = S.stream ? S.stream() : [], now = S.time();
  for (var i = it.length - 1; i >= 0 && i >= it.length - 4000; i--) {
    var x = it[i];
    if (x.channel !== "env" || !x.data) continue;
    if (now != null && +x.t > now + 0.01) continue;
    ENV = x.data; S.scene.userData.env = ENV;
    break;
  }
  if (pendHr != null && (Date.now() > pendHrUntil || (ENV && ENV.hour != null && Math.abs(+ENV.hour - pendHr) < 0.01))) pendHr = null;
  if (pendWx && (Date.now() > pendUntil || (ENV && ENV.weather === pendWx))) pendWx = null;
  var want = pendWx || (ENV && ENV.weather);
  if (want && want !== lastWx) {
    lastWx = want;
    controlFns.forEach(function (f) { try { f("weather", want); } catch (e) { } });
  }
});
