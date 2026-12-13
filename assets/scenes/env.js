// The test ground: the drive decides the hour and the weather (its settings, or the Settings dialog while it runs) and
// says so on "env" every 2 s; this view follows it, so what is drawn here is what the robotaxi's cameras see.
// It loads before look.js and weather.js and leaves them as they are: the clock of look.js is shown the drive's hour
// (its step is run with the scene's time moved to that hour), and weather.js is handed the drive's weather as if the
// Weather control had been set. The Drive the city view, without this script, keeps its own clock and weather.
var ENV = null, envScan = 0, lastWx = null;
function shiftNow() { try { return +(localStorage.getItem("robotaxi.hourShift") || 0) || 0; } catch (e) { return 0; } }
var controlFns = [], on0 = S.on;
S.on = function (ev, fn) {
  if (ev === "control") controlFns.push(fn);
  if (ev === "step" && typeof fn === "function" && /light\(dt\)/.test(String(fn))) {   // look.js's light and clock
    var lightStep = fn;
    fn = function (dt) {
      if (!ENV || ENV.hour == null) return lightStep(dt);
      var t0 = S.time, want = ((+ENV.hour - 12 - shiftNow()) % 24 + 24) % 24 * 60;      // look.js: hour = 12 + shift + t / 60
      S.time = function () { return want; };
      try { return lightStep(dt); } finally { S.time = t0; }
    };
  }
  return on0.call(S, ev, fn);
};
on0.call(S, "data", function () {});
on0.call(S, "step", function (dt) {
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
  if (ENV && ENV.weather && ENV.weather !== lastWx) {
    lastWx = ENV.weather;
    controlFns.forEach(function (f) { try { f("weather", ENV.weather); } catch (e) { } });
  }
});
