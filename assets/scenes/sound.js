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
  // the other cars: what you hear of them is mostly their tyres on the asphalt, a soft broadband hiss with a low roar;
  // one layer for all of them, its level and side from the nearby ones (the motors are quiet)
  var ts = AC.createBufferSource(); ts.buffer = n; ts.loop = true; ts.playbackRate.value = 0.83;
  var tb = AC.createBiquadFilter(); tb.type = "bandpass"; tb.frequency.value = 650; tb.Q.value = 0.6;
  var tl = AC.createBiquadFilter(); tl.type = "lowpass"; tl.frequency.value = 2200;
  var tgn = AC.createGain(); tgn.gain.value = 0;
  var tp = AC.createStereoPanner ? AC.createStereoPanner() : null;
  ts.connect(tb); tb.connect(tl); tl.connect(tgn); if (tp) { tgn.connect(tp); tp.connect(M); } else tgn.connect(M); ts.start(AC.currentTime, 0.7);
  // rain: a soft hiss of drops all round (a second, lower layer for the heavier drops and the roof), and the swish of
  // tyres on a wet street
  var ns = AC.createBufferSource(); ns.buffer = n; ns.loop = true; ns.playbackRate.value = 1.13;
  var nh = AC.createBiquadFilter(); nh.type = "highpass"; nh.frequency.value = 1100;
  var nl = AC.createBiquadFilter(); nl.type = "lowpass"; nl.frequency.value = 7500;
  var rnG = AC.createGain(); rnG.gain.value = 0; ns.connect(nh); nh.connect(nl); nl.connect(rnG); rnG.connect(M); ns.start(AC.currentTime, 0.3);
  var nb = AC.createBufferSource(); nb.buffer = n; nb.loop = true; nb.playbackRate.value = 0.71;
  var nbf = AC.createBiquadFilter(); nbf.type = "bandpass"; nbf.frequency.value = 380; nbf.Q.value = 0.7;
  var rbG = AC.createGain(); rbG.gain.value = 0; nb.connect(nbf); nbf.connect(rbG); rbG.connect(M); nb.start(AC.currentTime, 1.1);
  var sw = AC.createBufferSource(); sw.buffer = n; sw.loop = true; sw.playbackRate.value = 0.93;
  var swf = AC.createBiquadFilter(); swf.type = "bandpass"; swf.frequency.value = 2600; swf.Q.value = 0.6;
  var swG = AC.createGain(); swG.gain.value = 0; sw.connect(swf); swf.connect(swG); swG.connect(M); sw.start(AC.currentTime, 0.5);
  AC.parts = { o1: o1, o2: o2, bp: bp, wg: wg, rl: rl, rg: rg, av: av, ag: ag, q1: q1, qg: qg, tgn: tgn, tp: tp, tb: tb, tl: tl,
               rnG: rnG, rbG: rbG, nl: nl, swG: swG };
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
// Two cars colliding, with no ringing tones (a struck car body is heavily damped):
//  - the impact: the mass of the cars meeting, a heavy low punch (a falling 72-26 Hz pulse) and a sub-bass boom
//  - the panels: big sheet-metal surfaces giving, low damped resonances (85-330 Hz)
//  - the crumple: plastic and metal folding, a dense shower of small cracks, muffled in the low mids
//  - harder strikes: a lamp breaking and bits falling, and a low grind of metal, small and soft under the rest
// all through a little saturation, a gentle top cut (2.6 kHz, 0.9 kHz from inside) and a dull echo off the street's walls
var CRUNCH_CURVE = (function () { var n = 1024, c = new Float32Array(n); for (var i = 0; i < n; i++) { var x = i / (n - 1) * 2 - 1; c[i] = Math.tanh(3 * x) / Math.tanh(3); } return c; })();
function burst(dst, t, f, q, gain, dur, rate) {          // a filtered noise burst
  var s = AC.createBufferSource(); s.buffer = AC.noise; s.playbackRate.value = rate || 1;
  var bf = AC.createBiquadFilter(); bf.type = "bandpass"; bf.frequency.value = f; bf.Q.value = q;
  var g = AC.createGain(); g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(gain, t + 0.003);
  g.gain.exponentialRampToValueAtTime(0.0002, t + dur);
  s.connect(bf); bf.connect(g); g.connect(dst); s.start(t, Math.random() * 1.5); s.stop(t + dur + 0.02);
}
function carHit(level, cabin) {
  // (deep, not sharp: what carries in a real collision is the weight of two cars meeting, a low, heavy boom felt as much
  // as heard; the plastic and metal crumple under it, muffled, low-mid; glass and scraping are small and soft)
  if (!ready) return;
  var t = AC.currentTime + 0.005, L = Math.max(0.25, Math.min(1, level));
  var out = AC.createGain(); out.gain.value = 1.15;
  var lp = AC.createBiquadFilter(); lp.type = "lowpass"; lp.frequency.value = cabin ? 900 : 2600; lp.Q.value = 0.4; lp.connect(out); out.connect(M);
  // a short, dull echo off the buildings
  var dl = AC.createDelay(0.3), dg = AC.createGain(), dlp = AC.createBiquadFilter(); dl.delayTime.value = 0.07 + Math.random() * 0.05; dg.gain.value = 0.2;
  dlp.type = "lowpass"; dlp.frequency.value = 700; out.connect(dl); dl.connect(dlp); dlp.connect(dg); dg.connect(M);
  var sat = AC.createWaveShaper(); sat.curve = CRUNCH_CURVE; sat.connect(lp);
  var bus = AC.createGain(); bus.gain.value = 1.1; bus.connect(sat);
  // the impact: a heavy, falling low punch (70 -> 26 Hz) with a slower body, and a sub-bass boom of rumbling noise
  var o = AC.createOscillator(); o.type = "sine"; o.frequency.setValueAtTime(72, t); o.frequency.exponentialRampToValueAtTime(26, t + 0.35);
  var og = AC.createGain(); og.gain.setValueAtTime(0.0001, t); og.gain.exponentialRampToValueAtTime(0.9 * L, t + 0.006); og.gain.exponentialRampToValueAtTime(0.0005, t + 0.55);
  o.connect(og); og.connect(lp); o.start(t); o.stop(t + 0.6);
  var o2 = AC.createOscillator(); o2.type = "triangle"; o2.frequency.setValueAtTime(130, t); o2.frequency.exponentialRampToValueAtTime(48, t + 0.12);
  var o2g = AC.createGain(); o2g.gain.setValueAtTime(0.0001, t); o2g.gain.exponentialRampToValueAtTime(0.7 * L, t + 0.004); o2g.gain.exponentialRampToValueAtTime(0.0005, t + 0.2);
  o2.connect(o2g); o2g.connect(lp); o2.start(t); o2.stop(t + 0.25);
  var bm = AC.createBufferSource(); bm.buffer = brown(); bm.playbackRate.value = 0.7;
  var bmf = AC.createBiquadFilter(); bmf.type = "lowpass"; bmf.frequency.value = 160; bmf.Q.value = 0.7;
  var bmg = AC.createGain(); bmg.gain.setValueAtTime(0.0001, t); bmg.gain.exponentialRampToValueAtTime(0.9 * L, t + 0.008); bmg.gain.exponentialRampToValueAtTime(0.0005, t + 0.5 + 0.3 * L);
  bm.connect(bmf); bmf.connect(bmg); bmg.connect(lp); bm.start(t, Math.random() * 4); bm.stop(t + 0.9);
  // the body panels giving: low, heavily damped resonances of big sheet-metal surfaces
  [85, 140, 220, 330].forEach(function (f, i) { burst(bus, t + 0.003 * i, f * (0.9 + 0.2 * Math.random()), 3.5, 0.55 * L / (1 + i * 0.35), 0.16 + 0.05 * i, 0.6); });
  // the crumple: plastic and metal folding, a dense shower of small cracks, muffled (low-mid bumper hollows)
  var cr1 = AC.createBiquadFilter(); cr1.type = "bandpass"; cr1.frequency.value = 320 + Math.random() * 120; cr1.Q.value = 1.1; cr1.connect(bus);
  var cr2 = AC.createBiquadFilter(); cr2.type = "bandpass"; cr2.frequency.value = 800 + Math.random() * 250; cr2.Q.value = 1.3; cr2.connect(bus);
  var n = Math.floor(70 + 110 * L), span = 0.1 + 0.16 * L;
  for (var k = 0; k < n; k++) {
    var u = Math.pow(Math.random(), 2.0), tk = t + 0.004 + u * span;
    var amp = (0.25 + 0.5 * Math.random()) * L * (1 - 0.8 * u);
    var c = AC.createBufferSource(); c.buffer = AC.noise; c.playbackRate.value = 0.6 + 0.5 * Math.random();
    var cg = AC.createGain(); cg.gain.setValueAtTime(0.0001, tk); cg.gain.exponentialRampToValueAtTime(amp, tk + 0.002);
    cg.gain.exponentialRampToValueAtTime(0.0001, tk + 0.012 + Math.random() * 0.02);
    c.connect(cg); cg.connect(Math.random() < 0.7 ? cr1 : cr2); c.start(tk, Math.random() * 1.8); c.stop(tk + 0.05);
  }
  burst(bus, t, 420, 0.8, 0.5 * L, 0.16 + 0.12 * L, 0.6);       // the crushing under the cracks, low
  if (L > 0.5) {
    // a lamp breaking and bits falling: small and soft under the impact
    for (var g2 = 0; g2 < 12; g2++) {
      var tg = t + 0.04 + Math.pow(Math.random(), 1.5) * 0.4;
      burst(lp, tg, 1800 + Math.random() * 1800, 6 + Math.random() * 6, (0.03 + 0.07 * Math.random()) * L, 0.03 + Math.random() * 0.04, 1);
    }
    for (var d2 = 0; d2 < 6; d2++) {
      var td = t + 0.3 + Math.random() * 0.6;
      burst(lp, td, 700 + Math.random() * 900, 3, 0.04 + 0.06 * Math.random(), 0.04, 0.9);
    }
    // a short, low grind of metal as the cars settle
    var sc = AC.createBufferSource(); sc.buffer = AC.noise; var scf = AC.createBiquadFilter(); scf.type = "bandpass"; scf.frequency.value = 900; scf.Q.value = 2;
    var scg = AC.createGain(); scg.gain.setValueAtTime(0.0001, t + 0.08); scg.gain.linearRampToValueAtTime(0.06 * L, t + 0.15); scg.gain.exponentialRampToValueAtTime(0.0002, t + 0.5);
    sc.connect(scf); scf.connect(scg); scg.connect(lp); sc.start(t + 0.08, Math.random()); sc.stop(t + 0.55);
  }
  setTimeout(function () { try { out.disconnect(); dg.disconnect(); } catch (e) { } }, 2000);
}
// Thunder in a storm: now and then (every 20-80 s in heavy rain) a lightning stroke somewhere 0.4-4 km away; the flash
// is seen at once (weather.js lights the sky), the thunder heard after the time sound takes to come (3 s a kilometre):
// a near stroke cracks sharply then rolls, a far one only rumbles, low and long, swelling and fading as the sound comes
// back from different parts of the stroke and the clouds
var BROWN = null;
function brown() {
  if (BROWN) return BROWN;
  var n = AC.sampleRate * 8, b = AC.createBuffer(1, n, AC.sampleRate), d = b.getChannelData(0), v = 0;
  for (var i = 0; i < n; i++) { v = (v + 0.02 * (Math.random() * 2 - 1)) / 1.02; d[i] = v * 3.5; }
  return (BROWN = b);
}
function thunder(km, cabin) {
  if (!ready) return;
  var t = AC.currentTime, near = km < 1.2, L = Math.min(1, 1.1 / Math.max(0.4, km));
  var out = AC.createGain(); out.gain.value = 0.9 * (cabin ? 0.6 : 1); out.connect(M);
  var lp = AC.createBiquadFilter(); lp.type = "lowpass"; lp.frequency.value = near ? 900 : 260 - 40 * Math.min(3, km); lp.Q.value = 0.5; lp.connect(out);
  // the rolling rumble: brown noise, its loudness swelling in a few rolls over 3-8 s
  var src = AC.createBufferSource(); src.buffer = brown(); src.playbackRate.value = 0.8 + Math.random() * 0.3;
  var g = AC.createGain(); g.gain.setValueAtTime(0.0001, t); src.connect(g); g.connect(lp);
  var dur = 3 + Math.random() * 3 + Math.min(3, km), tt = t, peak = 0.9 * L;
  g.gain.exponentialRampToValueAtTime(peak * (near ? 1 : 0.5), t + (near ? 0.08 : 0.6));
  var rolls = 2 + Math.floor(Math.random() * 4);
  for (var k = 0; k < rolls; k++) {
    tt = t + (k + 1) * dur / (rolls + 1) + (Math.random() - 0.5) * 0.4;
    g.gain.exponentialRampToValueAtTime(peak * (0.35 + 0.5 * Math.random()), tt - 0.25);
    g.gain.exponentialRampToValueAtTime(peak * (0.6 + 0.4 * Math.random()) * (1 - k / (rolls + 1) * 0.5), tt);
  }
  g.gain.exponentialRampToValueAtTime(0.0005, t + dur);
  src.start(t, Math.random() * 3); src.stop(t + dur + 0.1);
  if (near) {     // the crack of a near stroke: a tearing burst, bright, before the roll
    var c = AC.createBufferSource(); c.buffer = AC.noise; var cf = AC.createBiquadFilter(); cf.type = "highpass"; cf.frequency.value = 400;
    var cg = AC.createGain(); cg.gain.setValueAtTime(0.0001, t); cg.gain.exponentialRampToValueAtTime(0.7 * L, t + 0.01);
    cg.gain.exponentialRampToValueAtTime(0.15 * L, t + 0.25); cg.gain.exponentialRampToValueAtTime(0.0005, t + 0.9);
    c.connect(cf); cf.connect(cg); cg.connect(out); c.start(t, Math.random()); c.stop(t + 1.0);
  }
  setTimeout(function () { try { out.disconnect(); } catch (e) { } }, (dur + 2) * 1000);
}
var nextStrike = 0, pending = [];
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
var lastYaw = null, lastYawT = 0, latAcc = 0, _lp = null, _cr = null, nextHonk = 0;
// the other cars round the listener (the camera): each one's tyres by its speed and distance, louder in a turn; the sum
// panned toward the side they are on. And now and then (one every half minute or so, only with cars near) a horn.
function traffic(P) {
  var cars = S.scene.userData.traffic || [], T = S.THREE;
  _lp = _lp || new T.Vector3(); _cr = _cr || new T.Vector3();
  S.camera.getWorldPosition(_lp); S.root.worldToLocal(_lp);
  _cr.set(1, 0, 0).applyQuaternion(S.camera.getWorldQuaternion(new T.Quaternion()));
  var o = S.root.getWorldQuaternion(new T.Quaternion()).invert(); _cr.applyQuaternion(o);   // the camera's right, in the city frame
  var sum = 0, pan = 0, near = [];
  cars.forEach(function (c) {
    var dx = c.x - _lp.x, dy = c.y - _lp.y, d = Math.hypot(dx, dy);
    if (d > 80) return;
    var g = Math.min(1, c.v / 13) * (1 + 0.3 * Math.min(1, c.turn / 0.3)) / (1 + (d / 9) * (d / 9));
    sum += g; pan += g * Math.max(-1, Math.min(1, (dx * _cr.x + dy * _cr.y) / Math.max(d, 1)));
    if (d < 45) near.push({ c: c, d: d, side: (dx * _cr.x + dy * _cr.y) / Math.max(d, 1) });
  });
  var cab = inCabin() ? 0.45 : 1;                   // through the closed car, softer
  set(P.tgn.gain, 0.32 * Math.min(1.2, sum) * cab, 0.15);
  if (P.tp) set(P.tp.pan, sum > 0 ? Math.max(-0.8, Math.min(0.8, pan / sum)) : 0, 0.2);
  set(P.tb.frequency, cab < 1 ? 450 : 650, 0.3);
  var t = AC.currentTime;
  if (!nextHonk) nextHonk = t + 15 + Math.random() * 30;
  if (near.length && t > nextHonk) {
    nextHonk = t + 20 + Math.random() * 45;        // the next one in 20 to 65 s
    var w = near[Math.floor(Math.random() * near.length)];
    var vid = String(w.c.id), vh = 0; for (var q = 0; q < vid.length; q++) vh = (vh * 31 + vid.charCodeAt(q)) >>> 0;
    honk(Math.max(-0.8, Math.min(0.8, w.side)), cab * Math.min(1, 9 / Math.max(w.d, 4)), Math.random() < 0.35, vh % HORNS.length);   // each car keeps its own horn
  }
}
// A car horn as real ones are built: a pair of electromagnetic disc horns, a low and a high one (about 410 and 500 Hz,
// near a minor third), each a diaphragm buzzing against a contact, which gives a harsh pulse wave rich in harmonics,
// shaped by the horn's resonances (a nasal peak near 1 kHz and a bright one near 2.6 kHz). Each tone starts a little flat
// and settles as the diaphragm swings up, and wavers slightly. Heard from a car nearby in the street: farther ones duller,
// with a faint echo off the buildings. Drivers press it in a few ways: a quick tap, two taps, or a longer blast.
// Four kinds of horn, as cars have them (each car keeps its own):
//  0 the usual pair of disc horns (about 410 + 500 Hz)
//  1 a small car's single disc horn: one higher, thinner, nasal tone ("meep")
//  2 a big SUV's pair of trumpet horns: lower (about 315 + 400 Hz, a major third), fuller and brassier
//  3 a compact's high pair (about 520 + 600 Hz), bright and sharp
// lo: the low tone's range (Hz); ratio: the high tone's; duty: the buzz's pulse (narrower: thinner); r1, r2: the horn's two
// resonances (Hz) and their strength (dB); hp: how much low end it has; vib: its waver; lvl: its loudness
var HORNS = [
  { lo: [395, 435], ratio: [1.19, 1.22], two: true, duty: 0.30, r1: [950, 9], r2: [2500, 7], hp: 260, vib: 0.003, lvl: 1.0 },
  { lo: [470, 530], ratio: [1, 1], two: false, duty: 0.18, r1: [1350, 11], r2: [3100, 8], hp: 420, vib: 0.002, lvl: 0.95 },
  { lo: [305, 330], ratio: [1.25, 1.27], two: true, duty: 0.42, r1: [720, 10], r2: [1850, 8], hp: 180, vib: 0.0045, lvl: 1.15 },
  { lo: [510, 540], ratio: [1.15, 1.17], two: true, duty: 0.24, r1: [1550, 9], r2: [3400, 7], hp: 380, vib: 0.0025, lvl: 0.85 }
];
var HORNWAVE = {};
function hornWave(duty) {
  var key = duty.toFixed(2); if (HORNWAVE[key]) return HORNWAVE[key];
  var N = 40, re = new Float32Array(N + 1), im = new Float32Array(N + 1);
  for (var k = 1; k <= N; k++) {                        // a narrow pulse: strong, slowly falling harmonics
    var a = Math.sin(Math.PI * k * duty) / (Math.PI * k) * 2;
    im[k] = a * (1 / (1 + Math.pow(k / 18, 2)));        // the diaphragm cannot follow the very top ones
  }
  return (HORNWAVE[key] = AC.createPeriodicWave(re, im));
}
var CURVE = (function () { var n = 1024, c = new Float32Array(n); for (var i = 0; i < n; i++) { var x = i / (n - 1) * 2 - 1; c[i] = Math.tanh(2.2 * x) / Math.tanh(2.2); } return c; })();
function honk(pan, vol, twice, voice) {
  var V = HORNS[voice || 0] || HORNS[0], rr = function (r) { return r[0] + Math.random() * (r[1] - r[0]); };
  var t = AC.currentTime + 0.01, dist = Math.max(0, Math.min(1, 1 - vol));       // vol 1 close, toward 0 far
  // the pattern: [start, end] of each press
  var r = Math.random(), presses;
  if (twice) presses = [[0, 0.13 + Math.random() * 0.05], [0.24, 0.42 + Math.random() * 0.12]];
  else if (r < 0.45) presses = [[0, 0.16 + Math.random() * 0.1]];
  else if (r < 0.8) presses = [[0, 0.45 + Math.random() * 0.35]];
  else presses = [[0, 0.12], [0.2, 0.32], [0.42, 0.95]];
  var end = presses[presses.length - 1][1] + 0.1;
  var out = AC.createGain(), p = AC.createStereoPanner ? AC.createStereoPanner() : null;
  out.gain.value = 0.3 * vol * V.lvl;
  if (p) { p.pan.value = pan; out.connect(p); p.connect(M); } else out.connect(M);
  // distance: the far ones lose their top
  var lp = AC.createBiquadFilter(); lp.type = "lowpass"; lp.frequency.value = 5200 - 3400 * dist; lp.Q.value = 0.5; lp.connect(out);
  // a faint echo off the street's walls
  var dl = AC.createDelay(0.5), dg = AC.createGain(); dl.delayTime.value = 0.09 + Math.random() * 0.08; dg.gain.value = 0.18 + 0.12 * dist;
  lp.connect(dl); dl.connect(dg); dg.connect(out);
  // the horn's body: saturation, then its resonances, mixed with some of the plain buzz
  var sh = AC.createWaveShaper(); sh.curve = CURVE; sh.oversample = "2x";
  var r1 = AC.createBiquadFilter(); r1.type = "peaking"; r1.frequency.value = V.r1[0] * (0.93 + 0.14 * Math.random()); r1.Q.value = 2.2; r1.gain.value = V.r1[1];
  var r2 = AC.createBiquadFilter(); r2.type = "peaking"; r2.frequency.value = V.r2[0] * (0.94 + 0.12 * Math.random()); r2.Q.value = 3; r2.gain.value = V.r2[1];
  var hp = AC.createBiquadFilter(); hp.type = "highpass"; hp.frequency.value = V.hp;
  sh.connect(r1); r1.connect(r2); r2.connect(hp); hp.connect(lp);
  var env = AC.createGain(); env.gain.value = 0; env.connect(sh);
  var lo = rr(V.lo), pair = V.two ? [lo, lo * rr(V.ratio)] : [lo];
  pair.forEach(function (f, j) {
    var o = AC.createOscillator(), og = AC.createGain(); o.setPeriodicWave(hornWave(V.duty)); og.gain.value = V.two ? (j ? 0.42 : 0.5) : 0.8;
    o.connect(og); og.connect(env);
    var vib = AC.createOscillator(), vg = AC.createGain(); vib.frequency.value = 5 + Math.random() * 4; vg.gain.value = f * V.vib;
    vib.connect(vg); vg.connect(o.frequency); vib.start(t); vib.stop(t + end);
    presses.forEach(function (pr) {                      // each press: the diaphragm starts flat and settles in ~40 ms
      o.frequency.setValueAtTime(f * 0.93, t + pr[0]); o.frequency.exponentialRampToValueAtTime(f, t + pr[0] + 0.04);
    });
    o.start(t); o.stop(t + end);
  });
  var g = env.gain; g.setValueAtTime(0, t);
  presses.forEach(function (pr) {
    g.setValueAtTime(0, t + pr[0]); g.linearRampToValueAtTime(0.9, t + pr[0] + 0.012);
    g.setTargetAtTime(0.75, t + pr[0] + 0.012, 0.05);    // the first bark, then the steady tone
    g.setValueAtTime(0.75, t + pr[1]); g.linearRampToValueAtTime(0, t + pr[1] + 0.02);
  });
  setTimeout(function () { try { out.disconnect(); } catch (e) {} }, (end + 1) * 1000);
}
// browsers let a page play sound only after a click in it: until then, a small note says so
var hint = null;
if (S.el) {
  hint = document.createElement("div");
  hint.textContent = "🔈 Click the view for sound";
  hint.style.cssText = "position:absolute;right:12px;top:12px;z-index:5;padding:4px 10px;border-radius:8px;background:rgba(10,14,22,.75);color:#e6e9ef;font:12px Inter,system-ui,sans-serif;pointer-events:none";
  S.el.appendChild(hint);
  S.el.addEventListener("pointerdown", function () { if (on) start(); if (hint && hint.parentNode) { hint.parentNode.removeChild(hint); hint = null; } }, true);
}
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
  // no tyre squeal: the robotaxi's tyres sound like the other cars', their roll on the asphalt, a little louder and
  // brighter in a turn (the sideways load on the tread: speed times turning rate, from the car's heading)
  set(P.qg.gain, 0); if (P.rec) set(P.rec.g.gain, 0);
  // the weather: rain on and round the car (inside: the drumming on the roof is what you hear, duller), and the tyres
  // swishing through the water, louder the wetter the street and the faster the car; the other cars' tyres hiss too
  var Wx = S.scene.userData.weather || { rain: 0, wet: 0 }, inC = inCabin();
  // the storm: strokes only in proper rain (none in a drizzle), the flash now, the thunder later
  var tnow = AC.currentTime;
  if (Wx.rain > 0.55) {
    if (!nextStrike) nextStrike = tnow + 8 + Math.random() * 20;
    if (tnow > nextStrike) {
      nextStrike = tnow + 20 + Math.random() * 60 * (1.4 - Wx.rain);
      var km = 0.4 + Math.pow(Math.random(), 0.7) * 3.6;
      S.scene.userData.flash = { t: performance.now(), k: Math.min(1, 1.2 / km) };     // weather.js lights the sky
      pending.push({ at: tnow + km * 2.9, km: km });
    }
  } else nextStrike = 0;
  for (var pi = pending.length - 1; pi >= 0; pi--) if (tnow >= pending[pi].at) { thunder(pending[pi].km, inC); pending.splice(pi, 1); }
  set(P.rnG.gain, 0.16 * Wx.rain * (inC ? 0.5 : 1), 0.5); set(P.nl.frequency, inC ? 2600 : 7500, 0.5);
  set(P.rbG.gain, 0.10 * Wx.rain * (inC ? 1.4 : 0.6), 0.5);
  set(P.swG.gain, 0.12 * Wx.wet * Math.min(1, kmh / 40) * (inC ? 0.5 : 1), 0.2);
  if (P.tl) set(P.tl.frequency, 2200 + 2600 * Wx.wet, 0.5);
  var qq = S.value("car.quat"), yawNow = null, now_ = +S.time() || 0;
  if (qq && qq.length === 4) yawNow = Math.atan2(-(1 - 2 * (qq[0] * qq[0] + qq[2] * qq[2])), -2 * (qq[0] * qq[1] - qq[3] * qq[2]));
  if (yawNow !== null && lastYaw !== null && now_ > lastYawT) {
    var dy = ((yawNow - lastYaw + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI;
    var rate = dy / Math.max(0.005, now_ - lastYawT);
    latAcc += (Math.abs(v * rate) - latAcc) * 0.1;
  }
  if (yawNow !== null) { lastYaw = yawNow; lastYawT = now_; }
  var turn = Math.min(1, latAcc / 3.5);
  set(P.rg.gain, Math.min(0.4, 0.004 * kmh * (1 + 0.45 * turn))); set(P.rl.frequency, 250 + 8 * kmh + 300 * turn);
  traffic(P);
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
      else if (dd.kind === "car_hit") {
        // every strike between two cars, whoever moved: a car rolling into the robotaxi standing still is heard too
        if (t - lastCarHitT > 0.8) { lastCarHitT = t; carHit(0.3 + Math.min(0.7, (+dd.kn || 1) / 12 + vv / 10), inCabin()); }
      }
      else if (dd.kind === "kerb_up" || dd.kind === "kerb") kerb(Math.min(1, 0.45 + vv / 12));
      else if (dd.kind === "kerb_down") kerb(Math.min(0.85, 0.35 + vv / 15));
    }
  }
  for (i = it.length - 1; i >= 0; i--) { if (it[i].channel === "event" && +it[i].t <= now) { lastEv = Math.max(lastEv, +it[i].t); break; } }
});
var lastCarHitT = -1e9, lastCrashT = -1e9;
S.on("stop", function () { if (hint && hint.parentNode) hint.parentNode.removeChild(hint); if (AC) try { AC.close(); } catch (e) { } });
