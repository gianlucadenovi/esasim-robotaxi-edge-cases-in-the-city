// The robotaxi's sounds, made in the browser (Web Audio), from the drive's data:
//  - the electric motor: the inverter and gear whine, a tone that rises with the motor's speed (the IONIQ 5's rear motor
//    turns about 7,900 rpm at 100 km/h: 10.65:1 reduction, 0.36 m tyres), louder under power and under regenerative braking;
//    one tone, as loud as the car is fast (silent at a stop); plus the tyres on the road, a rumble growing with speed
//  - the kerb: a soft, low thump each time a tyre goes up or comes down a kerb; a crash when the body hits something
//  - the tyres squealing when they slide (hard braking, a skid)
//  - the direction lights: the tick and tock of the relay, in step with the lamps, heard from inside the car only
// The "Sound" button turns them all off and on. Browsers start sound only after a click in the page: the first click in the
// view (or on the button) starts it.
var AC = null, M = null, on = true, ready = false, lastEv = -1, lastBlink = false;
function start() {
  if (AC) { if (AC.state === "suspended") AC.resume(); return; }
  try { AC = new (window.AudioContext || window.webkitAudioContext)(); } catch (e) { return; }
  M = AC.createGain(); M.gain.value = on ? 0.9 : 0; M.connect(AC.destination);
  var n = AC.createBuffer(1, AC.sampleRate * 2, AC.sampleRate), d = n.getChannelData(0);
  for (var i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
  AC.noise = n;
  // motor whine: two tones (the electrical frequency and its double) through a band filter
  var wg = AC.createGain(); wg.gain.value = 0; wg.connect(M);
  var bp = AC.createBiquadFilter(); bp.type = "bandpass"; bp.Q.value = 2.5; bp.connect(wg);
  var o1 = AC.createOscillator(); o1.type = "sine"; o1.connect(bp); o1.start();
  var o2 = AC.createOscillator(); o2.type = "triangle"; var g2 = AC.createGain(); g2.gain.value = 0; o2.connect(g2); g2.connect(bp); o2.start();
  // tyre and road rumble: filtered noise
  var rs = AC.createBufferSource(); rs.buffer = n; rs.loop = true;
  var rl = AC.createBiquadFilter(); rl.type = "lowpass"; rl.frequency.value = 420;
  var rg = AC.createGain(); rg.gain.value = 0; rs.connect(rl); rl.connect(rg); rg.connect(M); rs.start();
  // the pedestrian warning hum (AVAS)
  var av = AC.createOscillator(); av.type = "sawtooth"; var al = AC.createBiquadFilter(); al.type = "lowpass"; al.frequency.value = 700;
  var ag = AC.createGain(); ag.gain.value = 0; av.connect(al); al.connect(ag); ag.connect(M); av.start();
  // tyre squeal: a narrow, wavering tone over a band of noise (rubber sliding on asphalt), its level from the tyres' slip
  var q1 = AC.createOscillator(); q1.type = "sawtooth"; q1.frequency.value = 1150;
  var lfo = AC.createOscillator(); lfo.frequency.value = 7; var lg = AC.createGain(); lg.gain.value = 45; lfo.connect(lg); lg.connect(q1.frequency); lfo.start();
  var qf = AC.createBiquadFilter(); qf.type = "bandpass"; qf.frequency.value = 1200; qf.Q.value = 12;
  var qs = AC.createBufferSource(); qs.buffer = n; qs.loop = true; var qn = AC.createBiquadFilter(); qn.type = "bandpass"; qn.frequency.value = 1500; qn.Q.value = 3;
  var qg = AC.createGain(); qg.gain.value = 0; q1.connect(qf); qf.connect(qg); qs.connect(qn); qn.connect(qg); qg.connect(M); q1.start(); qs.start();
  AC.parts = { o1: o1, o2: o2, bp: bp, wg: wg, rl: rl, rg: rg, av: av, ag: ag, q1: q1, qg: qg };
  // a recorded tyre squeal, when the project has one (an asset named tyre_squeal or tire_squeal, .wav .mp3 or .ogg, in
  // the project's files or its sounds folder): it replaces the synthesized one, looped, its level from the tyres' slip
  try {
    var A = S.ctx && S.ctx.assets, found = null;
    if (A && A.find) ["tyre_squeal", "tire_squeal"].forEach(function (b) { ["", "sounds/", "scenes/"].forEach(function (d) { [".wav", ".mp3", ".ogg"].forEach(function (e) { if (!found) { try { found = A.find(d + b + e) || null; } catch (x) { } } }); }); });
    if (found && A.buffer) A.buffer(found).then(function (b) { return AC.decodeAudioData(b.slice(0)); }).then(function (buf) {
      var src = AC.createBufferSource(); src.buffer = buf; src.loop = true;
      var g = AC.createGain(); g.gain.value = 0; src.connect(g); g.connect(M); src.start();
      AC.parts.rec = { src: src, g: g }; AC.parts.q1.disconnect(); 
    }).catch(function () { });
  } catch (e) { }
  ready = true;
}
function kerb(level) {           // a tyre going up or down a kerb: a soft, low, rubbery thump (no click, no hiss)
  if (!ready) return;
  var t = AC.currentTime, g = AC.createGain(); g.connect(M);
  g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.75 * level, t + 0.012); g.gain.exponentialRampToValueAtTime(0.001, t + 0.42);
  var o = AC.createOscillator(); o.type = "sine"; o.frequency.setValueAtTime(62, t); o.frequency.exponentialRampToValueAtTime(32, t + 0.3);
  o.connect(g); o.start(t); o.stop(t + 0.5);
  var o2 = AC.createOscillator(); o2.type = "triangle"; o2.frequency.setValueAtTime(110, t); o2.frequency.exponentialRampToValueAtTime(55, t + 0.12);
  var g2 = AC.createGain(); g2.gain.setValueAtTime(0.0001, t); g2.gain.exponentialRampToValueAtTime(0.22 * level, t + 0.01); g2.gain.exponentialRampToValueAtTime(0.001, t + 0.16);
  o2.connect(g2); g2.connect(M); o2.start(t); o2.stop(t + 0.2);
  var s = AC.createBufferSource(); s.buffer = AC.noise; var f = AC.createBiquadFilter(); f.type = "lowpass"; f.frequency.value = 180; f.Q.value = 0.5;
  var sg = AC.createGain(); sg.gain.setValueAtTime(0.0001, t); sg.gain.exponentialRampToValueAtTime(0.25 * level, t + 0.015); sg.gain.exponentialRampToValueAtTime(0.001, t + 0.25);
  s.connect(f); f.connect(sg); sg.connect(M); s.start(t, Math.random()); s.stop(t + 0.3);
}
function crash(level) {          // the body striking something: a deep, heavy thud, a low crunch of panels, little else
  if (!ready) return;
  var t = AC.currentTime, out = AC.createBiquadFilter(); out.type = "lowpass"; out.frequency.value = 1400; out.Q.value = 0.5; out.connect(M);
  var g = AC.createGain(); g.connect(out);
  g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(1.2 * level, t + 0.008); g.gain.exponentialRampToValueAtTime(0.001, t + 0.9);
  var o = AC.createOscillator(); o.type = "sine"; o.frequency.setValueAtTime(58, t); o.frequency.exponentialRampToValueAtTime(24, t + 0.55);
  o.connect(g); o.start(t); o.stop(t + 1.0);
  var o2 = AC.createOscillator(); o2.type = "triangle"; o2.frequency.setValueAtTime(110, t); o2.frequency.exponentialRampToValueAtTime(45, t + 0.25);
  var g2 = AC.createGain(); g2.gain.setValueAtTime(0.0001, t); g2.gain.exponentialRampToValueAtTime(0.45 * level, t + 0.006); g2.gain.exponentialRampToValueAtTime(0.001, t + 0.3);
  o2.connect(g2); g2.connect(out); o2.start(t); o2.stop(t + 0.35);
  var s = AC.createBufferSource(); s.buffer = AC.noise; var f = AC.createBiquadFilter(); f.type = "lowpass"; f.frequency.value = 320; f.Q.value = 0.8;
  var sg = AC.createGain(); sg.gain.setValueAtTime(0.9 * level, t); sg.gain.exponentialRampToValueAtTime(0.001, t + 0.5);
  s.connect(f); f.connect(sg); sg.connect(out); s.start(t, Math.random()); s.stop(t + 0.6);
  for (var k = 0; k < 3; k++) {   // panels crumpling: low and dull
    var m = AC.createOscillator(); m.type = "sawtooth"; m.frequency.value = 70 + Math.random() * 110;
    var mf = AC.createBiquadFilter(); mf.type = "bandpass"; mf.frequency.value = 280 + Math.random() * 380; mf.Q.value = 3;
    var mg = AC.createGain(), t0 = t + 0.02 + Math.random() * 0.15;
    mg.gain.setValueAtTime(0.0001, t); mg.gain.setValueAtTime(0.08 * level, t0); mg.gain.exponentialRampToValueAtTime(0.001, t0 + 0.3);
    m.connect(mf); mf.connect(mg); mg.connect(out); m.start(t); m.stop(t0 + 0.35);
  }
}
function tick(hi) {                 // the relay: a short click, "tick" when the lamps light, a lower "tock" when they go out
  if (!ready) return;
  var t = AC.currentTime, s = AC.createBufferSource(); s.buffer = AC.noise;
  var f = AC.createBiquadFilter(); f.type = "bandpass"; f.frequency.value = hi ? 3200 : 1900; f.Q.value = 6;
  var g = AC.createGain(); g.gain.setValueAtTime(0.9, t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.03);
  s.connect(f); f.connect(g); g.connect(M); s.start(t, Math.random()); s.stop(t + 0.05);
}
var _cv = null;
function inCabin() {
  var car = S.root.getObjectByName("car"); if (!car || !S.camera) return false;
  _cv = _cv || new S.THREE.Vector3();
  var p = car.worldToLocal(S.camera.getWorldPosition(_cv));
  return Math.abs(p.x) < 1.0 && Math.abs(p.y) < 2.0 && p.z > 0.4 && p.z < 1.55;
}
function set(p, v, tc) { p.setTargetAtTime(v, AC.currentTime, tc || 0.08); }
if (S.el) S.el.addEventListener("pointerdown", function () { if (on) start(); }, true);
S.on("control", function (name, value) {
  if (name !== "sound") return;
  on = !!value;
  if (on) start();
  if (M) set(M.gain, on ? 0.9 : 0, 0.05);
});
S.on("step", function () {
  if (!ready || !on) return;
  var P = AC.parts, kmh = Math.abs(+S.value("car.kmh") || 0), kw = +S.value("car.kw") || 0, v = kmh / 3.6;
  // the motor's electrical tone (4 pole pairs, x2), but never below 170 Hz: under 5 km/h the real tone is a few tens of
  // hertz, which speakers cannot play; what you hear of a creeping EV is the inverter's whine and its warning sound
  var rpm = v / 0.36 * 10.65 * 60 / (2 * Math.PI), f = Math.max(170 + 20 * kmh, rpm / 60 * 8);
  // one motor sound: a single tone, its loudness in proportion to the speed (silent when stopped, fading in as it rolls),
  // a little louder under load
  set(P.o1.frequency, f); set(P.bp.frequency, Math.max(200, f * 1.4));
  var load = Math.min(1, Math.abs(kw) / 60), sp = Math.min(1, kmh / 60);
  set(P.wg.gain, 0.11 * sp * (0.75 + 0.5 * load), 0.12);
  var sk = +S.value("car.skid") || 0;
  if (P.rec) { set(P.rec.g.gain, kmh > 4 ? 0.8 * Math.min(1, sk) : 0, 0.05); set(P.rec.src.playbackRate, 0.9 + 0.25 * sk); set(P.qg.gain, 0); }
  else { set(P.qg.gain, kmh > 4 ? 0.22 * Math.min(1, sk) : 0, 0.05); set(P.q1.frequency, 1050 + 300 * sk); }
  set(P.rg.gain, Math.min(0.35, 0.004 * kmh)); set(P.rl.frequency, 250 + 8 * kmh);
  // the pedestrian warning sound: clearly heard when creeping, fading out toward 30 km/h (as the rules ask)
  set(P.ag.gain, 0);           // no separate warning hum: the motor's one sound covers the low speeds
  // the direction lights' relay
  var b = String(S.value("car.blink") || ""), lit = b !== "" && ((S.time() || 0) * 1.5) % 1 < 0.5;
  // the relay's tick is heard inside the car only: from the driver's seat (or a camera in the cabin), not from outside
  if (b !== "" && lit !== lastBlink && inCabin()) tick(lit);
  lastBlink = lit;
  // kerb and impact events since the last frame
  var it = S.stream(), now = S.time();
  for (var i = it.length - 1; i >= 0; i--) {
    var x = it[i]; if (x.channel !== "event") continue;
    var t = +x.t; if (t <= lastEv) break;
    if (t > now) continue;
    if (now - t < 1.0) {
      var dd = x.data || {};
      var vv = dd.v != null ? +dd.v : 3;
      if (dd.kind === "hit") {
        // one crash per strike: a car stuck pressing against something (standing still) makes no new crash
        if (vv >= 0.5 || t - lastCrashT > 12) { lastCrashT = t; crash(Math.min(1, 0.35 + (+dd.kn || 1) / 15)); }
      }
      else if (dd.kind === "kerb_up" || dd.kind === "kerb") kerb(Math.min(1, 0.45 + vv / 12));
      else if (dd.kind === "kerb_down") kerb(Math.min(0.85, 0.35 + vv / 15));
    }
  }
  for (i = it.length - 1; i >= 0; i--) { if (it[i].channel === "event" && +it[i].t <= now) { lastEv = Math.max(lastEv, +it[i].t); break; } }
});
var lastCrashT = -1e9;
S.on("stop", function () { if (AC) try { AC.close(); } catch (e) { } });
