// The robotaxi's rear right door: it opens at each stop, while the passenger gets in or out, and closes again.
// The car's model is one body with no separate doors, so the door is cut out of it here: the triangles of the body that
// lie in the rear right door's place (in the car's own frame: x to the left, y to the back, z up) move into a door of
// their own, hinged at its front edge. The drive says how far it is open (car.door: 0 shut .. 1 open); the sounds of the
// door (the handle and latch, the door swinging, the closing thump and the lock) are made here with Web Audio, and
// follow the view's Sound switch.
var THREE = S.THREE;
var HINGE = { x: -0.93, y: 0.06 }, OPEN_RAD = 1.05;              // the hinge line (front edge of the door), the widest angle
var door = null, tried = 0, nextTry = 0, frac = 0, lastFrac = 0, opening = false;
function inDoor(p) {
  if (p.x > -0.70 || p.y < 0.06 || p.y > 1.08 || p.z < 0.30 || p.z > 1.47) return false;
  var ay = p.y - 1.495, az = p.z - 0.372;                         // not the rear wheel arch
  return ay * ay + az * az > 0.46 * 0.46;
}
function build() {
  var car = S.root.getObjectByName("car"); if (!car) return false;
  car.updateMatrixWorld(true);
  var inv = new THREE.Matrix4().copy(car.matrixWorld).invert(), meshes = [];
  car.traverse(function (o) {
    if (!o.isMesh || !o.geometry || !o.geometry.attributes || !o.geometry.attributes.position || o.userData.isDoor || o.userData.mine) return;
    if (Array.isArray(o.material) || (o.geometry.groups && o.geometry.groups.length > 1)) return;
    for (var p = o; p && p !== car; p = p.parent) if (/wheel|susp|steer|tyre|tire|caliper|brake/i.test(p.name || "")) return;
    meshes.push(o);
  });
  if (!meshes.length) return false;
  var pivot = new THREE.Group(); pivot.name = "door_rear_right"; pivot.position.set(HINGE.x, HINGE.y, 0);
  var n = 0, a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), m3 = new THREE.Vector3();
  meshes.forEach(function (m) {
    var g = m.geometry, pos = g.attributes.position, nor = g.attributes.normal, uv = g.attributes.uv;
    var M = new THREE.Matrix4().multiplyMatrices(inv, m.matrixWorld), NM = new THREE.Matrix3().getNormalMatrix(M);
    var ix = g.index ? g.index.array : null, tris = ix ? ix.length / 3 : pos.count / 3, keep = [], take = [];
    for (var t = 0; t < tris; t++) {
      var i0 = ix ? ix[3 * t] : 3 * t, i1 = ix ? ix[3 * t + 1] : 3 * t + 1, i2 = ix ? ix[3 * t + 2] : 3 * t + 2;
      a.fromBufferAttribute(pos, i0).applyMatrix4(M); b.fromBufferAttribute(pos, i1).applyMatrix4(M); c.fromBufferAttribute(pos, i2).applyMatrix4(M);
      m3.copy(a).add(b).add(c).multiplyScalar(1 / 3);
      (inDoor(m3) ? take : keep).push(i0, i1, i2);
    }
    if (!take.length) return;
    var P = new Float32Array(take.length * 3), N = nor ? new Float32Array(take.length * 3) : null, U = uv ? new Float32Array(take.length * 2) : null;
    for (var k = 0; k < take.length; k++) {
      a.fromBufferAttribute(pos, take[k]).applyMatrix4(M);
      P[3 * k] = a.x - HINGE.x; P[3 * k + 1] = a.y - HINGE.y; P[3 * k + 2] = a.z;
      if (N) { b.fromBufferAttribute(nor, take[k]).applyMatrix3(NM).normalize(); N[3 * k] = b.x; N[3 * k + 1] = b.y; N[3 * k + 2] = b.z; }
      if (U) { U[2 * k] = uv.getX(take[k]); U[2 * k + 1] = uv.getY(take[k]); }
    }
    var dg = new THREE.BufferGeometry();
    dg.setAttribute("position", new THREE.BufferAttribute(P, 3));
    if (N) dg.setAttribute("normal", new THREE.BufferAttribute(N, 3)); else dg.computeVertexNormals();
    if (U) dg.setAttribute("uv", new THREE.BufferAttribute(U, 2));
    var dm = new THREE.Mesh(dg, m.material); dm.castShadow = m.castShadow; dm.receiveShadow = m.receiveShadow; dm.userData.isDoor = true; dm.userData.mine = true;
    pivot.add(dm);
    g.setIndex(keep); n += take.length / 3;
  });
  if (!n) return false;
  car.add(pivot); door = pivot;
  console.log("door.js: rear right door cut out of the body, " + n + " triangles");
  return true;
}
// ---- the sounds
var AC = null, OUT = null, on = true, NOISE = null;
function audio() {
  if (AC) { if (AC.state === "suspended") AC.resume(); return; }
  try { AC = new (window.AudioContext || window.webkitAudioContext)(); } catch (e) { return; }
  OUT = AC.createGain(); OUT.gain.value = on ? 1 : 0; OUT.connect(AC.destination);
  NOISE = AC.createBuffer(1, AC.sampleRate, AC.sampleRate); var d = NOISE.getChannelData(0);
  for (var i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
}
if (S.el) S.el.addEventListener("pointerdown", function () { audio(); }, true);
S.on("control", function (name, value) { if (name === "sound") { on = !!value; if (on) audio(); if (OUT) OUT.gain.value = on ? 1 : 0; } });
function noise(dst, t, type, f, q, peak, dur) {
  var s = AC.createBufferSource(); s.buffer = NOISE; var fl = AC.createBiquadFilter(); fl.type = type; fl.frequency.value = f; fl.Q.value = q;
  var g = AC.createGain(); g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(peak, t + 0.004); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  s.connect(fl); fl.connect(g); g.connect(dst); s.start(t, Math.random() * 0.5); s.stop(t + dur + 0.02);
}
function tone(dst, t, f0, f1, peak, dur, type) {
  var o = AC.createOscillator(); o.type = type || "sine"; o.frequency.setValueAtTime(f0, t); o.frequency.exponentialRampToValueAtTime(f1, t + dur * 0.8);
  var g = AC.createGain(); g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(peak, t + 0.005); g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  o.connect(g); g.connect(dst); o.start(t); o.stop(t + dur + 0.02);
}
function level() {                                                 // nearer the door, louder; from inside, muffled
  var car = S.root.getObjectByName("car"); if (!car || !S.camera) return { v: 0.6, lp: 6000 };
  var p = car.worldToLocal(S.camera.getWorldPosition(new THREE.Vector3()));
  var inside = Math.abs(p.x) < 1.0 && Math.abs(p.y) < 2.0 && p.z > 0.4 && p.z < 1.55;
  var d = Math.hypot(p.x - HINGE.x, p.y - 0.6, p.z - 0.9);
  return { v: Math.max(0.12, Math.min(1, 4.5 / Math.max(d, 1))), lp: inside ? 1800 : 7000 };
}
function bus() {
  var L = level(), g = AC.createGain(); g.gain.value = L.v; var lp = AC.createBiquadFilter(); lp.type = "lowpass"; lp.frequency.value = L.lp;
  g.connect(lp); lp.connect(OUT); return g;
}
function soundOpen() {                       // the handle, the latch letting go, the seal, the door swinging out
  if (!AC || !on) return;
  var t = AC.currentTime + 0.01, o = bus();
  noise(o, t, "bandpass", 3200, 5, 0.35, 0.03);                    // the handle's click
  tone(o, t + 0.05, 190, 110, 0.5, 0.09, "triangle");             // the latch: a short metallic clunk
  noise(o, t + 0.05, "bandpass", 1400, 3, 0.25, 0.06);
  noise(o, t + 0.12, "lowpass", 900, 0.7, 0.18, 0.12);            // the seal letting go
  noise(o, t + 0.2, "bandpass", 500, 0.8, 0.06, 0.9);             // the swing: a soft rush of air
}
function soundClose() {                      // the door meeting the body: a deep, damped thump, the latch, the lock
  if (!AC || !on) return;
  var t = AC.currentTime + 0.01, o = bus();
  tone(o, t, 88, 42, 0.95, 0.32);
  tone(o, t, 160, 70, 0.35, 0.12, "triangle");
  noise(o, t, "lowpass", 300, 0.8, 0.6, 0.22);
  noise(o, t + 0.015, "bandpass", 1900, 4, 0.22, 0.05);           // the latch catching
  tone(o, t + 0.55, 900, 700, 0.12, 0.05, "square");               // the central lock, a moment later
  noise(o, t + 0.55, "bandpass", 2600, 6, 0.12, 0.04);
}
S.on("data", function () {});
S.on("step", function (dt) {
  if (!door) {
    var now = Date.now();
    if (now < nextTry || tried > 40) return;
    tried++; nextTry = now + 1000;
    try { build(); } catch (e) { console.error(e); tried = 99; }
    return;
  }
  var want = Math.max(0, Math.min(1, +S.value("car.door") || 0));
  frac += (want - frac) * Math.min(1, (dt || 0.016) * 12);       // smooth between the drive's 0.2 s updates
  door.rotation.z = OPEN_RAD * frac;
  if (want > 0.02 && lastFrac <= 0.02) { opening = true; soundOpen(); }
  if (opening && want < lastFrac && want < 0.04) { opening = false; soundClose(); }
  lastFrac = want;
});
