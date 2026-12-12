// The steering wheel turns with the front wheels.
// In the car's model the wheel is not one piece: its hub, spokes and logos are named nodes, but parts of its rim are
// inside larger interior meshes. So the wheel is found by its shape: the named rim's vertices give its centre and its
// plane (the plane of least spread), and every triangle of the cabin that lies inside the wheel's disc (within the rim's
// radius of the centre, and within a few centimetres of its plane) is moved, whole meshes or cut out of larger ones, onto
// one pivot at the hub that turns about the column. The column and the dashboard behind stay where they are.
// Steering-wheel angle: the IONIQ 5's own steering, rack-mounted electric power steering with an overall ratio of 14.26:1
// and 2.67 turns lock to lock (Hyundai's 2022 IONIQ 5 specifications): the steering wheel turns 14.26 times the road
// wheels' angle, up to 480 degrees each way. The road wheels' angle is the one of the equivalent single front wheel (the
// "bicycle" angle) from the two front wheels, which steer by Ackermann, the inner one more than the outer:
// cot(d) = (cot(d_left) + cot(d_right)) / 2. Positive: a left turn, the wheel anticlockwise as the driver sees it.
var THREE = S.THREE;
var RATIO = 14.26, LOCK = 480;
var pivot = null, axis = null, tries = 0, done = false;
function findCar() { var car = null; S.root.traverse(function (o) { if (!car && o.name === "car") car = o; }); return car; }
function setup() {
  var car = findCar(); if (!car) return false;
  var frame = null;
  car.traverse(function (o) { if (!frame && o.children && o.children.some(function (c) { return c.name === "susp_fl"; })) frame = o; });
  if (!frame) return false;
  car.updateMatrixWorld(true);
  var inv = new THREE.Matrix4().copy(frame.matrixWorld).invert();
  // 1. the rim: centre and plane from the named pieces' vertices (in the frame of the model: x left, y up, z forward)
  var pts = [];
  car.traverse(function (o) {
    if (!o.isMesh || !/steering|steerling/i.test((o.name || "") + " " + ((o.parent && o.parent.name) || ""))) return;
    var M = new THREE.Matrix4().multiplyMatrices(inv, o.matrixWorld), pos = o.geometry.attributes.position, v = new THREE.Vector3();
    for (var i = 0; i !== pos.count; i += Math.max(1, Math.floor(pos.count / 4000))) { v.fromBufferAttribute(pos, i).applyMatrix4(M); pts.push(v.clone()); }
  });
  if (pts.length < 20) return false;
  var C = new THREE.Vector3(); pts.forEach(function (p) { C.add(p); }); C.multiplyScalar(1 / pts.length);
  // covariance, then the axis of least spread by power iteration on (trace I - cov)
  var c = [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
  pts.forEach(function (p) { var d = [p.x - C.x, p.y - C.y, p.z - C.z]; for (var i = 0; i !== 3; i++) for (var j = 0; j !== 3; j++) c[i][j] += d[i] * d[j]; });
  var tr = c[0][0] + c[1][1] + c[2][2], m = [[tr - c[0][0], -c[0][1], -c[0][2]], [-c[1][0], tr - c[1][1], -c[1][2]], [-c[2][0], -c[2][1], tr - c[2][2]]];
  var n = new THREE.Vector3(0, 0.6, -0.8);
  for (var it = 0; it !== 60; it++) { n.set(m[0][0] * n.x + m[0][1] * n.y + m[0][2] * n.z, m[1][0] * n.x + m[1][1] * n.y + m[1][2] * n.z, m[2][0] * n.x + m[2][1] * n.y + m[2][2] * n.z).normalize(); }
  if (n.z > 0) n.negate();                                    // toward the driver (behind the wheel: -z)
  var rad = pts.map(function (p) { var d = p.clone().sub(C); return d.sub(n.clone().multiplyScalar(d.dot(n))).length(); }).sort(function (a, b) { return a - b; });
  var R = rad[rad.length - 1] + 0.025;                       // the rim's outermost point, and a little more
  // 1b. the true centre: the named pieces sit mostly low in the wheel (hub, lower spokes), so their mean is below the
  // column. The rim itself is a circle: take every cabin vertex in the wheel's slab out to R + 6 cm, keep the outermost one
  // in each of 48 sectors round the first guess, fit a circle to them in the wheel's plane, and move the centre there
  // (twice). The pivot then sits on the column, between the two spokes.
  var e1 = new THREE.Vector3(1, 0, 0).sub(n.clone().multiplyScalar(n.x)).normalize(), e2 = new THREE.Vector3().crossVectors(n, e1);
  var allV = [];
  car.traverse(function (o) {
    if (!o.isMesh || !o.geometry || !o.geometry.attributes.position) return;
    var M = new THREE.Matrix4().multiplyMatrices(inv, o.matrixWorld), g = o.geometry; if (!g.boundingSphere) g.computeBoundingSphere();
    var bs = g.boundingSphere.clone().applyMatrix4(M); if (bs.center.distanceTo(C) > bs.radius + R + 0.1) return;
    var pos = g.attributes.position, v = new THREE.Vector3();
    for (var i = 0; i !== pos.count; i++) { v.fromBufferAttribute(pos, i).applyMatrix4(M); var d = v.clone().sub(C), al = d.dot(n); if (al < 0.11 && al > -0.06) allV.push(v.clone()); }
  });
  for (var pass = 0; pass !== 2 && allV.length > 50; pass++) {
    var bins = [];
    allV.forEach(function (p) {
      var d = p.clone().sub(C), u = d.dot(e1), w = d.dot(e2), r = Math.hypot(u, w); if (r > R + 0.06 || r < 0.05) return;
      var b = Math.floor((Math.atan2(w, u) + Math.PI) / (2 * Math.PI) * 48) % 48;
      if (!bins[b] || r > bins[b][2]) bins[b] = [u, w, r];
    });
    var A = [], B = []; bins.forEach(function (q) { if (q) { A.push([q[0], q[1], 1]); B.push(q[0] * q[0] + q[1] * q[1]); } });
    if (A.length < 12) break;
    // least squares for u^2 + w^2 = a u + b w + c: centre (a/2, b/2)
    var N = [[0, 0, 0], [0, 0, 0], [0, 0, 0]], Y = [0, 0, 0];
    A.forEach(function (row, k) { for (var i = 0; i !== 3; i++) { Y[i] += row[i] * B[k]; for (var j = 0; j !== 3; j++) N[i][j] += row[i] * row[j]; } });
    var det = function (m) { return m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0]) + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]); };
    var D0 = det(N); if (Math.abs(D0) < 1e-12) break;
    var sol = [0, 1, 2].map(function (c) { var m = N.map(function (r, i) { return r.map(function (x, j) { return j === c ? Y[i] : x; }); }); return det(m) / D0; });
    var du = sol[0] / 2, dw = sol[1] / 2, rr = Math.sqrt(Math.max(0, sol[2] + du * du + dw * dw));
    if (Math.hypot(du, dw) > 0.12 || rr < 0.12 || rr > 0.25) break;          // not a believable wheel: keep the first guess
    C.add(e1.clone().multiplyScalar(du)).add(e2.clone().multiplyScalar(dw));
    R = rr + 0.03;
  }
  // 2. every cabin triangle inside the wheel's disc goes on the pivot
  pivot = new THREE.Group(); pivot.name = "steering_pivot"; pivot.position.copy(C); frame.add(pivot); pivot.updateMatrixWorld(true);
  axis = n.clone();
  var meshes = []; car.traverse(function (o) { if (o.isMesh && o.geometry && o.geometry.attributes.position) meshes.push(o); });
  var moved = 0, cut = 0;
  // inside the wheel: within R of the column's axis, and in a slab from 6 cm toward the dash to 11 cm toward the driver
  var inside = function (p) { var d = p.clone().sub(C), al = d.dot(n); if (al > 0.11 || al < -0.06) return false; return d.sub(n.clone().multiplyScalar(al)).length() < R; };
  meshes.forEach(function (o) {
    if (o.parent === pivot) return;
    var M = new THREE.Matrix4().multiplyMatrices(inv, o.matrixWorld);
    var g = o.geometry; if (!g.boundingSphere) g.computeBoundingSphere();
    var bs = g.boundingSphere.clone().applyMatrix4(M);
    if (bs.center.distanceTo(C) > bs.radius + R + 0.05) return;
    var pos = g.attributes.position, idx = g.index, ntri = idx ? idx.count / 3 : pos.count / 3;
    var va = new THREE.Vector3(), vb = new THREE.Vector3(), vc = new THREE.Vector3(), keep = [], take = [];
    for (var t = 0; t !== ntri; t++) {
      var i0 = idx ? idx.getX(3 * t) : 3 * t, i1 = idx ? idx.getX(3 * t + 1) : 3 * t + 1, i2 = idx ? idx.getX(3 * t + 2) : 3 * t + 2;
      va.fromBufferAttribute(pos, i0).applyMatrix4(M); vb.fromBufferAttribute(pos, i1).applyMatrix4(M); vc.fromBufferAttribute(pos, i2).applyMatrix4(M);
      var ctr = va.clone().add(vb).add(vc).multiplyScalar(1 / 3);    // a triangle goes with the wheel when its centre is in it
      if (inside(ctr)) take.push(i0, i1, i2); else keep.push(i0, i1, i2);
    }
    if (!take.length) return;
    if (!keep.length) { pivot.attach(o); moved++; return; }
    // a mesh that holds part of the wheel: the wheel's triangles become a mesh of their own on the pivot
    var gw = g.clone(); gw.setIndex(take); gw.computeBoundingSphere();
    var gk = g.clone(); gk.setIndex(keep); gk.computeBoundingSphere();
    o.geometry = gk;
    var w = new THREE.Mesh(gw, o.material); w.name = o.name + "_wheel"; w.castShadow = o.castShadow; w.receiveShadow = o.receiveShadow;
    o.parent.add(w); w.position.copy(o.position); w.quaternion.copy(o.quaternion); w.scale.copy(o.scale); w.updateMatrixWorld(true);
    pivot.attach(w); cut++;
  });
  S.status && console.log("steering wheel: centre", C.toArray().map(function (v) { return v.toFixed(3); }), "axis", n.toArray().map(function (v) { return v.toFixed(3); }), "radius", R.toFixed(3), "meshes moved", moved, "cut", cut);
  return true;
}
S.on("step", function () {
  if (!done) { if (tries++ % 30 === 0) done = setup(); if (!done) return; }
  var l = +S.value("car.steer_l") || 0, r = +S.value("car.steer_r") || 0;
  var d = 0;
  if (Math.abs(l) > 1e-3 && Math.abs(r) > 1e-3 && l * r > 0) {
    var cl = 1 / Math.tan(l * Math.PI / 180), cr = 1 / Math.tan(r * Math.PI / 180);
    d = Math.atan(2 / (cl + cr)) * 180 / Math.PI;
  } else d = (l + r) / 2;
  var sw = Math.max(-LOCK, Math.min(LOCK, d * RATIO));
  pivot.quaternion.setFromAxisAngle(axis, sw * Math.PI / 180);
});
