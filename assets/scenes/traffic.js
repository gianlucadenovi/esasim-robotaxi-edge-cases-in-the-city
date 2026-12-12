// The other cars round the robotaxi: the drive sends them on "traffic" five times a second, the driving ones
// (c: [id, model, x, y, heading, speed, braking, steer, wheel turn]) and the parked ones (p: [id, model, x, y, heading]).
// Each is a copy of one of the four car models of the scene (VW Golf GTI, VW Jetta GLI, Kia Carnival, BMW X7), which share
// their meshes and textures, placed between the two messages around the view's moment so they move smoothly; the wheels
// turn and the front ones steer. Cars far from the camera are not drawn.
var THREE = S.THREE;
var SRC = ["npc_golf", "npc_jetta", "npc_carnival", "npc_x7"];
var live = {}, spare = [[], [], [], []], ready = false, zAxis = new THREE.Vector3(0, 0, 1), camL = new THREE.Vector3();
function srcReady() {
  for (var i = 0; i < SRC.length; i++) {
    var o = S.root.getObjectByName(SRC[i]); if (!o) return false;
    var n = 0; o.traverse(function (q) { if (q.isMesh) n++; }); if (n < 3) return false;
  }
  SRC.forEach(function (nm) { var o = S.root.getObjectByName(nm); o.visible = false; });
  return true;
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
    var far = Math.hypot(x - camL.x, y - camL.y) > 220;
    if (far) { drop(id); return; }
    var k = live[id];
    if (!k || k.userData.m !== m) { if (k) drop(id); k = live[id] = make(m); }
    k.position.set(x, y, 0.0);
    k.quaternion.setFromAxisAngle(zAxis, yaw + Math.PI / 2);
    var P = k.userData.parts;
    ["fl", "fr", "rl", "rr"].forEach(function (c) { if (P["w" + c]) P["w" + c].rotation.set(wheel, 0, 0); });
    if (P.sfl) P.sfl.rotation.set(0, steer, 0); if (P.sfr) P.sfr.rotation.set(0, steer, 0);
    seen[id] = true;
  }
  (A.data.c || []).forEach(function (c) {
    var n = nextB[c[0]], x = c[2], y = c[3], yaw = c[4], st = c[7], wh = c[8] || 0;
    if (n) { x += (n[2] - x) * f; y += (n[3] - y) * f; yaw = lerpAng(yaw, n[4], f); st += (n[7] - st) * f; wh = lerpAng(wh, n[8] || 0, f); }
    place(c[0], c[1], x, y, yaw, st, -wh);
  });
  (A.data.p || []).forEach(function (p) { place(p[0], p[1], p[2], p[3], p[4], 0, 0); });
  Object.keys(live).forEach(function (id) { if (!seen[id]) drop(id); });
});
S.on("stop", function () {
  Object.keys(live).forEach(drop);
  spare.forEach(function (l) { l.forEach(function (k) { if (k.parent) k.parent.remove(k); }); });
});
