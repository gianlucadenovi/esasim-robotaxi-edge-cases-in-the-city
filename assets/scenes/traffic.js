// The other cars round the robotaxi: the drive sends them on "traffic" five times a second, the driving ones
// (c: [id, model, x, y, heading, speed, braking, steer, wheel turn]) and the parked ones (p: [id, model, x, y, heading]).
// Each is a copy of one of the four car models of the scene (VW Golf GTI, VW Jetta GLI, Kia Carnival, BMW X7), which share
// their meshes and textures, placed between the two messages around the view's moment so they move smoothly; the wheels
// turn and the front ones steer. Cars far from the camera are not drawn.
var THREE = S.THREE;
var SRC = ["npc_golf", "npc_jetta", "npc_carnival", "npc_x7"];
// each model's own axes, read from the files themselves (the wheels' places in each model): the robotaxi and the X7 have
// their nose along glTF +z, the Golf and the Jetta along -z, the Carnival along -x. YAW turns each one's nose along the
// heading; SPIN is the axis of the wheels' own nodes the wheels roll on (and its sign for rolling forward), STEER the axis
// they steer on (the Carnival's wheel nodes are turned: its axle is their y, its vertical their -z).
var YAW = [-Math.PI / 2, -Math.PI / 2, Math.PI, Math.PI / 2];
var SPIN = [["x", 1], ["x", 1], ["y", -1], ["x", -1]], STEER = [["y", 1], ["y", 1], ["z", -1], ["y", 1]];
var live = {}, spare = [[], [], [], []], ready = false, zAxis = new THREE.Vector3(0, 0, 1), camL = new THREE.Vector3();
function srcReady() {
  for (var i = 0; i < SRC.length; i++) {
    var o = S.root.getObjectByName(SRC[i]); if (!o) return false;
    var n = 0; o.traverse(function (q) { if (q.isMesh) n++; }); if (n < 3) return false;
  }
  SRC.forEach(function (nm) { var o = S.root.getObjectByName(nm); o.visible = false; shrink(o); });
  return true;
}
// The four models carry big textures (many of 2048-4096 pixels): on the graphics card, with the city, that was too much and
// the page lost its 3D view. Before any copy is drawn (the originals stay far out of sight, so their textures were never
// sent to the card), every texture is redrawn at most 512 pixels across: a car on the street needs no more.
var MAXT = 512, done = new WeakSet();
function shrink(root) {
  root.traverse(function (o) {
    if (!o.isMesh || !o.material) return;
    [].concat(o.material).forEach(function (m) {
      ["map", "normalMap", "roughnessMap", "metalnessMap", "emissiveMap", "aoMap", "alphaMap", "bumpMap", "specularMap", "clearcoatNormalMap", "sheenColorMap", "transmissionMap"].forEach(function (k) {
        var tx = m[k]; if (!tx || !tx.image || done.has(tx)) return; done.add(tx);
        var im = tx.image, w = im.width || 0, h = im.height || 0;
        if (Math.max(w, h) <= MAXT) return;
        var s = MAXT / Math.max(w, h), c = document.createElement("canvas");
        c.width = Math.max(1, Math.round(w * s)); c.height = Math.max(1, Math.round(h * s));
        try { c.getContext("2d").drawImage(im, 0, 0, c.width, c.height); } catch (e) { return; }
        if (im.close) try { im.close(); } catch (e) { }
        tx.image = c; tx.needsUpdate = true;
      });
    });
  });
}
function make(m) {
  var k = spare[m].pop();
  if (!k) {
    var src = S.root.getObjectByName(SRC[m]);
    k = src.clone(true); k.name = "npc_copy"; k.userData.mine = true;
    k.traverse(function (o) { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
    k.userData.parts = {};
    ["fl", "fr", "rl", "rr"].forEach(function (c) { k.userData.parts["w" + c] = k.getObjectByName("wheel_" + c); k.userData.parts["s" + c] = k.getObjectByName("steer_" + c); });
    S.root.add(k);
  }
  k.visible = true; k.userData.m = m;
  return k;
}
function drop(id) { var k = live[id]; if (!k) return; k.visible = false; spare[k.userData.m].push(k); delete live[id]; }
function bracket(now) {            // the traffic messages just before and just after the view's moment
  var it = S.stream ? S.stream() : [], a = null, b = null;
  for (var i = it.length - 1; i >= 0 && i >= it.length - 3000; i--) {
    var x = it[i]; if (x.channel !== "traffic") continue;
    var t = +x.t;
    if (t > now) { b = x; continue; }
    a = x; break;
  }
  return [a, b];
}
function lerpAng(a, b, f) { var d = ((b - a + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI; return a + d * f; }
S.on("data", function () {});
S.on("step", function () {
  if (!ready) { ready = srcReady(); if (!ready) return; }
  var now = S.time(); if (now == null) return;
  var ab = bracket(now), A = ab[0], B = ab[1];
  if (!A) return;
  var f = B ? Math.max(0, Math.min(1, (now - A.t) / Math.max(1e-3, B.t - A.t))) : 0;
  var nextB = {};
  if (B && B.data) (B.data.c || []).forEach(function (c) { nextB[c[0]] = c; });
  S.camera.getWorldPosition(camL); S.root.worldToLocal(camL);
  var seen = {};
  function place(id, m, x, y, yaw, steer, wheel) {
    var far = Math.hypot(x - camL.x, y - camL.y) > 170;
    if (far) { drop(id); return; }
    var k = live[id];
    if (!k && Object.keys(live).length >= 28) return;            // at most 28 cars drawn at once
    if (!k || k.userData.m !== m) { if (k) drop(id); k = live[id] = make(m); }
    k.position.set(x, y, 0.0);
    var near = Math.hypot(x - camL.x, y - camL.y) < 45;     // shadows only from the cars near the camera (each shadow is one more drawing of the car)
    if (k.userData.sh !== near) { k.userData.sh = near; k.traverse(function (o) { if (o.isMesh) o.castShadow = near; }); }
    k.quaternion.setFromAxisAngle(zAxis, yaw + YAW[m]);
    var P = k.userData.parts;
    var sp = SPIN[m], se = STEER[m];
    ["fl", "fr", "rl", "rr"].forEach(function (c) { var w = P["w" + c]; if (w) { w.rotation.set(0, 0, 0); w.rotation[sp[0]] = sp[1] * wheel; } });
    ["sfl", "sfr"].forEach(function (c) { var q = P[c]; if (q) { q.rotation.set(0, 0, 0); q.rotation[se[0]] = se[1] * steer; } });
    seen[id] = true;
  }
  (A.data.c || []).forEach(function (c) {
    var n = nextB[c[0]], x = c[2], y = c[3], yaw = c[4], st = c[7], wh = c[8] || 0;
    if (n) { x += (n[2] - x) * f; y += (n[3] - y) * f; yaw = lerpAng(yaw, n[4], f); st += (n[7] - st) * f; wh = lerpAng(wh, n[8] || 0, f); }
    place(c[0], c[1], x, y, yaw, st, wh);
  });
  (A.data.p || []).forEach(function (p) { place(p[0], p[1], p[2], p[3], p[4], 0, 0); });
  Object.keys(live).forEach(function (id) { if (!seen[id]) drop(id); });
});
S.on("stop", function () {
  Object.keys(live).forEach(drop);
  spare.forEach(function (l) { l.forEach(function (k) { if (k.parent) k.parent.remove(k); }); });
});
