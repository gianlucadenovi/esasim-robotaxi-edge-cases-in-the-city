// The traffic lights and the route, from the drive's data.
// "site" (sent at the start, then every 20 s): the intersections with lights [[x, y], …] and the route (x, y every 4 m).
// "lights" (twice a second): two letters per intersection, in the same order: the north-south and the east-west lights,
// each g, y or r. Each intersection has four mast-arm signals, one per way in, on the far right corner, over the right
// lane, facing the traffic that comes in (the usual US arrangement).
var THREE = S.THREE;
var groups = [], heads = [], built = 0, routeLine = null, stopMarks = null;
var poleMat = new THREE.MeshStandardMaterial({ color: 0x3a3d42, metalness: 0.6, roughness: 0.45 });
var boxMat = new THREE.MeshStandardMaterial({ color: 0x1b1d20, metalness: 0.2, roughness: 0.6 });
var COLORS = { r: 0xff2a1a, y: 0xffb300, g: 0x19ff6a };
function lampMat() { return new THREE.MeshStandardMaterial({ color: 0x222222, emissive: 0x000000, emissiveIntensity: 7, roughness: 0.3 }); }
// the glow round a lit lamp: a soft disc of its colour, drawn additively, always facing the camera (the bloom of the
// view adds the halo of the bright lamp itself on top)
var GLOW = (function () {
  var c = document.createElement("canvas"); c.width = c.height = 128;
  var g = c.getContext("2d"), r = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(0.18, "rgba(255,255,255,0.75)"); r.addColorStop(0.45, "rgba(255,255,255,0.22)"); r.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = r; g.fillRect(0, 0, 128, 128);
  var t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
})();
function glow(hex) {
  var sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: GLOW, color: hex, transparent: true, opacity: 0.9, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }));
  sp.scale.set(1.3, 1.3, 1); sp.visible = false; sp.renderOrder = 5; return sp;
}
// the four signals of an intersection: [corner x, y; head x, y; which way it faces (rad); its way: ns or ew]
var WAYS = [
  [8.6, 8.6, 1.85, 8.9, -Math.PI / 2, "ns"],     // northbound traffic: NE corner, facing south
  [-8.6, -8.6, -1.85, -8.9, Math.PI / 2, "ns"],   // southbound: SW corner, facing north
  [8.6, -8.6, 8.9, -1.85, Math.PI, "ew"],         // eastbound: SE corner, facing west
  [-8.6, 8.6, -8.9, 1.85, 0, "ew"]                // westbound: NW corner, facing east
];
function signal(n) {
  var g = new THREE.Group();
  WAYS.forEach(function (w) {
    var pole = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.14, 6.2, 10), poleMat);
    pole.rotation.x = Math.PI / 2; pole.position.set(w[0], w[1], 3.1); g.add(pole);
    var dx = w[2] - w[0], dy = w[3] - w[1], L = Math.hypot(dx, dy);
    var arm = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.09, L, 8), poleMat);
    arm.position.set((w[0] + w[2]) / 2, (w[1] + w[3]) / 2, 5.9);
    arm.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), new THREE.Vector3(dx, dy, 0).normalize()); g.add(arm);
    var head = new THREE.Group(); head.position.set(w[2], w[3], 5.25); head.rotation.z = w[4];
    var box = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.36, 1.08), boxMat); head.add(box);
    var lamps = {};
    [["r", 0.34], ["y", 0], ["g", -0.34]].forEach(function (c) {
      var m = new THREE.Mesh(new THREE.SphereGeometry(0.12, 14, 10), lampMat());
      m.position.set(0.17, 0, c[1]); head.add(m); lamps[c[0]] = m;
      var gl = glow(COLORS[c[0]]); gl.position.set(0.32, 0, c[1]); head.add(gl); m.userData.glow = gl;
      var visor = new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.15, 0.14, 12, 1, true, -Math.PI / 2, Math.PI), boxMat);
      visor.rotation.z = Math.PI / 2; visor.position.set(0.24, 0, c[1] + 0.05); head.add(visor);
    });
    g.add(head);
    heads.push({ node: n, way: w[5], lamps: lamps, on: "", head: head, glow: null, pos: null, dir: null });
  });
  return g;
}
function latest(ch, nowArg) {        // the item of the latest time at or before the view's moment (not just the last received)
  var now = nowArg === undefined ? S.time() : nowArg, it = S.stream(), best = null, bt = -1e18, early = null, et = 1e18;
  for (var i = it.length - 1; i >= 0 && i >= it.length - 4000; i--) {
    var x = it[i]; if (x.channel !== ch) continue; var t = +x.t;
    if ((now == null || t <= now) && t > bt) { bt = t; best = x.data; }
    if (t < et) { et = t; early = x.data; }
  }
  return best || early;
}
function build(site) {
  groups.forEach(function (g) { S.root.remove(g); }); groups = []; heads = [];
  (site.lights || []).forEach(function (p, n) { var g = signal(n); g.position.set(p[0], p[1], 0.15); S.root.add(g); groups.push(g); });
  if (routeLine) S.root.remove(routeLine);
  var r = site.route || [], pts = [];
  for (var i = 0; r.length > i + 1; i += 2) pts.push(new THREE.Vector3(r[i], r[i + 1], 0.06));
  if (pts.length > 1) {
    routeLine = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: 0x35e0ff, transparent: true, opacity: 0.75, depthWrite: false }));
    routeLine.renderOrder = 3; routeLine.visible = S.scene.userData.showRoute === true; S.root.add(routeLine);   // (off unless the Route toggle is on)
  }
  built = (site.lights || []).length;
}
S.on("control", function (name, value) {
  if (name === "route") { S.scene.userData.showRoute = !!value; if (routeLine) routeLine.visible = !!value; }
});
S.on("step", function () {
  var now = S.time();
  if (!built) { var site = latest("site", null); if (site && site.lights) build(site); if (!built) return; }
  var L = latest("lights", now); if (!L || !L.s) return;
  heads.forEach(function (h) {
    var c = L.s.charAt(2 * h.node + (h.way === "ns" ? 0 : 1));
    if (c === h.on) return; h.on = c;
    ["r", "y", "g"].forEach(function (k) { var m = h.lamps[k].material; var lit = k === c; m.emissive.setHex(lit ? COLORS[k] : 0x000000); m.color.setHex(lit ? COLORS[k] : 0x262626); h.lamps[k].userData.glow.visible = lit; if (lit) h.glow = h.lamps[k].userData.glow; });
    if (!"ryg".includes(c) || !c) h.glow = null;
  });
  // the glow is seen fully from in front of a signal and fades to almost nothing from behind it (the lamps are hooded
  // and point one way): its opacity follows the angle between the way the signal faces and the way to the camera
  S.camera.getWorldPosition(camW);
  heads.forEach(function (h) {
    if (!h.glow) return;
    if (!h.dir) {
      h.head.updateWorldMatrix(true, false);
      h.pos = new THREE.Vector3(0.32, 0, 0).applyMatrix4(h.head.matrixWorld);
      h.dir = new THREE.Vector3(1, 0, 0).transformDirection(h.head.matrixWorld);
    }
    toCam.subVectors(camW, h.pos).normalize();
    var f = h.dir.dot(toCam);                                         // 1 straight in front, 0 side on, -1 behind
    var t = Math.max(0, Math.min(1, (f + 0.25) / 0.95)); t = t * t * (3 - 2 * t);
    h.glow.material.opacity = 0.9 * (0.03 + 0.97 * t);
    var sc = 1.3 * (0.55 + 0.45 * t); h.glow.scale.set(sc, sc, 1);
  });
});
var camW = new THREE.Vector3(), toCam = new THREE.Vector3();
S.on("stop", function () { groups.forEach(function (g) { S.root.remove(g); }); if (routeLine) S.root.remove(routeLine); });

// No cyan line on the street but the planned route, and that only with the Route toggle on: any other line of that
// colour (the car's trail, should a scene file ask for one again) is hidden, checked every couple of seconds
var cyanT = 0;
S.on("step", function (dt) {
  cyanT -= dt || 0.016; if (cyanT > 0) return; cyanT = 2;
  S.root.traverse(function (o) {
    if (!o.isLine || o === routeLine || !o.material || !o.material.color) return;
    var c = o.material.color;
    if (c.b > 0.6 && c.g > 0.6 && c.r < 0.45) o.visible = false;
  });
  if (routeLine) routeLine.visible = S.scene.userData.showRoute === true;
});
