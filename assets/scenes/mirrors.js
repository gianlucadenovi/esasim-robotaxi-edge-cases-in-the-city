// The mirrors, live in the driver's view: the two door mirrors and the inside mirror show what is behind the car.
// Each is a small camera at the mirror looking back (the door mirrors turned a little outward, as a driver sets them),
// drawn into a texture about 15 times a second and laid, left-right flipped as a mirror shows it, on the mirror's glass.
// The glass is found on the model (its parts named "mirror"); where it is not, at the usual places of the IONIQ 5's.
// They are drawn only while the view is from the driver's seat (or another camera inside the car).
var THREE = S.THREE, KEEP = new WeakMap();
var host = null, mirrors = [], tries = 0, info = "";
// [name, centre x, y, z in the car's frame (x left, y back, z up), width, height, yaw outward (deg), pitch (deg)]
var DEFAULTS = [
  ["left", 0.99, -0.78, 1.08, 0.20, 0.12, 12, -2],
  ["right", -0.99, -0.78, 1.08, 0.20, 0.12, -20, -2],
  ["inside", 0.0, -0.42, 1.47, 0.26, 0.07, 0, -3]
];
function find() {
  host = S.root.getObjectByName("car"); if (!host) return false;
  var ms = []; host.traverse(function (o) { if (o.isMesh && !o.userData.mine) ms.push(o); });
  if (ms.length < 20) return false;
  host.updateMatrixWorld(true);
  // the model's mirror glass: its parts named "mirror", one on each side and the inside one; the picture is laid straight on
  // them, mapped across their width and height as the driver sees them (the glass faces back, toward the driver)
  var parts = { left: [], right: [], inside: [] }, names = [];
  var inv = new THREE.Matrix4().copy(host.matrixWorld).invert();
  ms.forEach(function (m) {
    var nm = (m.name + " " + ((m.material && m.material.name) || "")); if (!/mirror/i.test(nm)) return;
    names.push(m.name + (m.material && m.material.name ? " (" + m.material.name + ")" : ""));
    var bb = new THREE.Box3().setFromObject(m); bb.applyMatrix4(inv);
    var c = bb.getCenter(new THREE.Vector3()), k = c.x > 0.6 ? "left" : c.x < -0.6 ? "right" : "inside";
    parts[k].push(m);
  });
  DEFAULTS.forEach(function (d) {
    var k = d[0], rt = new THREE.WebGLRenderTarget(k === "inside" ? 384 : 256, k === "inside" ? 112 : 160);
    rt.texture.wrapS = THREE.RepeatWrapping; rt.texture.repeat.x = -1; rt.texture.offset.x = 1;    // a mirror flips left and right
    var mat = new THREE.MeshBasicMaterial({ map: rt.texture });
    var glass = [], box = new THREE.Box3(), src = "default";
    parts[k].forEach(function (m) {
      // planar texture co-ordinates from the part's own vertices, in the car's frame
      var g = m.geometry.clone(), P = g.attributes.position, uv = new Float32Array(P.count * 2), M = new THREE.Matrix4().multiplyMatrices(inv, m.matrixWorld), v = new THREE.Vector3();
      var bb = new THREE.Box3();
      for (var i = 0; i < P.count; i++) { v.fromBufferAttribute(P, i).applyMatrix4(M); bb.expandByPoint(v); }
      for (i = 0; i < P.count; i++) { v.fromBufferAttribute(P, i).applyMatrix4(M); uv[2 * i] = (bb.max.x - v.x) / Math.max(1e-4, bb.max.x - bb.min.x); uv[2 * i + 1] = (v.z - bb.min.z) / Math.max(1e-4, bb.max.z - bb.min.z); }
      g.setAttribute("uv", new THREE.BufferAttribute(uv, 2));
      KEEP.set(m, { mat: m.material, geo: m.geometry, mirGeo: g }); m.userData.mine = true;   // (kept outside userData: a clone of the car copies userData as JSON)
      glass.push(m); box.union(bb); src = "model";
    });
    var w = d[4], h = d[5], cx = d[1], cy = d[2], cz = d[3];
    if (glass.length) { var sz = box.getSize(new THREE.Vector3()), c = box.getCenter(new THREE.Vector3()); w = Math.max(0.05, sz.x); h = Math.max(0.03, sz.z); cx = c.x; cy = box.max.y; cz = c.z; }
    else {
      var pl = new THREE.Mesh(new THREE.PlaneGeometry(w, h), mat);
      pl.position.set(cx, cy, cz);
      pl.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(new THREE.Vector3(-1, 0, 0), new THREE.Vector3(0, 0, 1), new THREE.Vector3(0, 1, 0)));
      pl.userData.mine = true; host.add(pl); glass.push(pl);
    }
    var cam = new THREE.PerspectiveCamera(k === "inside" ? 22 : 24, w / h, 0.3, 160);
    var yaw = d[6] * Math.PI / 180, pitch = d[7] * Math.PI / 180;
    var look = new THREE.Vector3(Math.sin(yaw), Math.cos(yaw), Math.tan(pitch)).normalize();
    // the door mirrors see from where they are; the inside one through the rear window, so from just behind the tailgate
    var eye = k === "inside" ? new THREE.Vector3(0, 2.45, 1.45) : new THREE.Vector3(cx, cy + 0.05, cz);
    mirrors.push({ name: k, glass: glass, rt: rt, cam: cam, eye: eye, look: look, mat: mat });
    info += k + " " + src + "; ";
  });
  info += "model parts: " + (names.join(", ") || "none");
  return true;
}
var acc = 0, tmp = new THREE.Vector3(), tmp2 = new THREE.Vector3(), fr = new THREE.Frustum(), pm = new THREE.Matrix4();
function inside() {              // is the view's camera inside the car?
  if (!host) return false;
  var p = host.worldToLocal(S.camera.getWorldPosition(tmp.set(0, 0, 0)));
  return Math.abs(p.x) < 1.0 && Math.abs(p.y) < 2.4 && p.z > 0.4 && p.z < 1.9;
}
S.on("step", function (dt) {
  if (!mirrors.length) { if (tries++ % 30 === 0) find(); if (!mirrors.length) return; }
  var show = inside();
  // outside the car the model's own glass is shown (the live picture is for the driver); added planes are hidden
  mirrors.forEach(function (m) { m.glass.forEach(function (g) { var kp = KEEP.get(g); if (kp) { g.material = show ? m.mat : kp.mat; g.geometry = show ? kp.mirGeo : kp.geo; } else g.visible = show; }); });
  if (!show) return;
  // every mirror, every frame (drawing them in turns made their pictures stutter, plainly, for little gain)
  var r = S.renderer, prevT = r.getRenderTarget(), prevS = r.shadowMap.autoUpdate;
  r.shadowMap.autoUpdate = false;
  host.updateMatrixWorld(true);
  // a mirror out of the picture (looking sideways or back from the seat) is not drawn: nobody would see it
  S.camera.updateMatrixWorld(); fr.setFromProjectionMatrix(pm.multiplyMatrices(S.camera.projectionMatrix, S.camera.matrixWorldInverse));
  mirrors.forEach(function (m) {
    var bx = new THREE.Box3(); m.glass.forEach(function (g) { bx.expandByObject(g); });
    m.skip = !bx.isEmpty() && !fr.intersectsBox(bx);
  });
  mirrors.forEach(function (m, mi) {
    if (m.skip) return;
    m.glass.forEach(function (g) { g.visible = false; });
    m.cam.position.copy(host.localToWorld(tmp.copy(m.eye)));
    var tgt = host.localToWorld(tmp2.copy(m.eye).add(m.look));
    m.cam.up.copy(host.localToWorld(new THREE.Vector3(0, 0, 1)).sub(host.localToWorld(new THREE.Vector3(0, 0, 0))).normalize());
    m.cam.lookAt(tgt); m.cam.updateMatrixWorld();
    r.setRenderTarget(m.rt); r.render(S.scene, m.cam);
  });
  r.setRenderTarget(prevT); r.shadowMap.autoUpdate = prevS;
  mirrors.forEach(function (m) { m.glass.forEach(function (g) { g.visible = true; }); });
});
var told = false, turn = 0;
S.on("step", function () { if (!told && info) { told = true; console.log(info); } });
S.on("stop", function () { mirrors.forEach(function (m) { m.rt.dispose(); }); });
