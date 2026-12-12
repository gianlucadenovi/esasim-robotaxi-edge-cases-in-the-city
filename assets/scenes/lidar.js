// The three lidars' points (the roof VLS-128 and the two fender QT128s), as the drive sends them once a second ("lidar":
// {p: [x, y, z, x, y, z, …]} in the city's frame), coloured by height above the street: blue at the road, through green
// and yellow, to red at 12 m and above. Shown until the next scan comes; the "Lidar" toggle hides them.
var THREE = S.THREE;
var MAX = 8000;
var geo = new THREE.BufferGeometry();
var pos = new Float32Array(MAX * 3), col = new Float32Array(MAX * 3);
geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
geo.setAttribute("color", new THREE.BufferAttribute(col, 3));
geo.setDrawRange(0, 0);
var mat = new THREE.PointsMaterial({ size: 0.16, vertexColors: true, sizeAttenuation: true, transparent: true, opacity: 0.95, depthWrite: false, toneMapped: false });
var cloud = new THREE.Points(geo, mat);
cloud.frustumCulled = false; cloud.renderOrder = 4;
S.root.add(cloud);
var shown = null, on = true;
var c = new THREE.Color();
function paint(p) {
  var n = Math.min(MAX, Math.floor(p.length / 3));
  for (var i = 0; i < n; i++) {
    var z = p[3 * i + 2];
    pos[3 * i] = p[3 * i]; pos[3 * i + 1] = p[3 * i + 1]; pos[3 * i + 2] = z + 0.02;
    var h = Math.max(0, Math.min(1, z / 12));
    c.setHSL(0.66 * (1 - h), 1.0, 0.55);
    col[3 * i] = c.r; col[3 * i + 1] = c.g; col[3 * i + 2] = c.b;
  }
  geo.setDrawRange(0, n);
  geo.attributes.position.needsUpdate = true; geo.attributes.color.needsUpdate = true;
  geo.computeBoundingSphere();
}
S.on("control", function (name, value) { if (name === "lidar") { on = !!value; cloud.visible = on; } });
S.on("step", function () {
  var want = S.scene.userData.lidarPoints !== false;          // the sensors panel's "Live point cloud"
  if (want !== on) { on = want; cloud.visible = on; }
  if (!on) return;
  var now = S.time(), it = S.stream(), best = null;
  for (var i = it.length - 1; i >= 0; i--) { var x = it[i]; if (x.channel === "lidar" && +x.t <= now) { best = x; break; } }
  if (!best || best === shown) return;
  shown = best; paint(best.data.p || []);
});
S.on("stop", function () { S.root.remove(cloud); });
