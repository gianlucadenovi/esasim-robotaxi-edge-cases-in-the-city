// The car's sensors, drawn on the car when the "Sensors" toggle is on:
//  - the 13 cameras: their field of view as a pyramid (fisheyes drawn to 75 degrees each side), coloured by camera group
//  - the 3 lidars: the roof Velodyne VLS-128 (360 x 40 degrees, -25 to +15) and the two Hesai QT128 on the front fenders
//    (360 x 105 degrees, tilted down and out), as shells of their vertical field at a short range
//  - the 11 radars: the Aptiv FLR4+ long-range front radar (a narrow fan) and the corner and roof radars (wide fans)
//  - the GNSS antenna and the IMU, as markers
// Every mounting is the robotaxi's (its MuJoCo sites), in the car's frame.
var THREE = S.THREE;
var SEN = {"lidars":[{"name":"lidar_roof","pos":[0.0,-0.29,1.899],"x":[0.0,-1.0,0.0],"y":[1.0,-0.0,0.0],"z":[0.0,-0.0,1.0],"kind":"VLS-128","el":[-25,15],"range":12},{"name":"lidar_fender_left","pos":[1.01,-1.14,1.128],"x":[0.0,-1.0,-0.0],"y":[0.8173,0.0,-0.5763],"z":[0.5763,-0.0,0.8173],"kind":"QT128","el":[-52.6,52.6],"range":5},{"name":"lidar_fender_right","pos":[-1.01,-1.14,1.128],"x":[0.0,-1.0,0.0],"y":[0.8173,-0.0,0.5763],"z":[-0.5763,-0.0,0.8173],"kind":"QT128","el":[-52.6,52.6],"range":5}],"radars":[{"name":"radar_front","pos":[0.0,-2.36,0.6],"x":[0.0,-1.0,0.0],"y":[1.0,-0.0,0.0],"z":[0.0,-0.0,1.0],"fov":20,"range":45,"kind":"FLR4+"},{"name":"radar_front_left","pos":[0.74,-2.24,0.46],"x":[0.7071,-0.7071,0.0],"y":[0.7071,0.7071,0.0],"z":[0.0,-0.0,1.0],"fov":150,"range":18,"kind":"corner"},{"name":"radar_front_right","pos":[-0.74,-2.24,0.46],"x":[-0.7071,-0.7071,-0.0],"y":[0.7071,-0.7071,0.0],"z":[-0.0,-0.0,1.0],"fov":150,"range":18,"kind":"corner"},{"name":"radar_fender_left","pos":[1.006,-1.11,0.81],"x":[0.9536,-0.3011,0.0],"y":[0.3011,0.9536,0.0],"z":[0.0,-0.0,1.0],"fov":150,"range":18,"kind":"corner"},{"name":"radar_fender_right","pos":[-1.006,-1.11,0.81],"x":[-0.9536,-0.3011,-0.0],"y":[0.3011,-0.9536,0.0],"z":[-0.0,-0.0,1.0],"fov":150,"range":18,"kind":"corner"},{"name":"radar_roof_left","pos":[0.572,-0.26,1.692],"x":[1.0,0.0,0.0],"y":[-0.0,1.0,0.0],"z":[0.0,-0.0,1.0],"fov":150,"range":18,"kind":"corner"},{"name":"radar_roof_right","pos":[-0.572,-0.26,1.692],"x":[-1.0,0.0,-0.0],"y":[-0.0,-1.0,0.0],"z":[-0.0,-0.0,1.0],"fov":150,"range":18,"kind":"corner"},{"name":"radar_roof_rear","pos":[0.0,1.03,1.682],"x":[0.0,1.0,0.0],"y":[-1.0,-0.0,0.0],"z":[0.0,-0.0,1.0],"fov":150,"range":18,"kind":"corner"},{"name":"radar_rear","pos":[0.0,2.27,0.42],"x":[0.0,1.0,0.0],"y":[-1.0,-0.0,0.0],"z":[0.0,-0.0,1.0],"fov":150,"range":18,"kind":"corner"},{"name":"radar_rear_left","pos":[0.79,2.17,0.47],"x":[0.7071,0.7071,0.0],"y":[-0.7071,0.7071,0.0],"z":[0.0,-0.0,1.0],"fov":150,"range":18,"kind":"corner"},{"name":"radar_rear_right","pos":[-0.79,2.17,0.47],"x":[-0.7071,0.7071,-0.0],"y":[-0.7071,-0.7071,0.0],"z":[-0.0,-0.0,1.0],"fov":150,"range":18,"kind":"corner"}],"markers":[{"name":"gnss","pos":[0.0,0.55,1.707],"x":[0.0,-1.0,0.0],"y":[1.0,-0.0,0.0],"z":[0.0,-0.0,1.0]},{"name":"imu","pos":[0.0,-0.0,0.45],"x":[0.0,-1.0,0.0],"y":[1.0,-0.0,0.0],"z":[0.0,-0.0,1.0]}],"cams":[{"name":"cam_front_narrow","pos":[0.0,-0.51,1.697],"look":[-0.0,-0.9998,-0.02],"up":[0.0,-0.02,0.9998],"right":[-1.0,-0.0,0.0],"hfov":29.9,"vfov":17.1},{"name":"cam_front_mid","pos":[0.24,-0.51,1.697],"look":[-0.0,-0.9996,-0.03],"up":[0.0,-0.03,0.9996],"right":[-1.0,-0.0,0.0],"hfov":60.0,"vfov":36.0},{"name":"cam_front_wide","pos":[-0.24,-0.51,1.697],"look":[-0.0,-0.9996,-0.03],"up":[0.0,-0.03,0.9996],"right":[-1.0,-0.0,0.0],"hfov":120.0,"vfov":88.5},{"name":"cam_left_front","pos":[0.565,-0.47,1.697],"look":[0.7687,-0.6389,-0.0299],"up":[0.023,-0.0191,0.9996],"right":[-0.6392,-0.769,0.0],"hfov":100.0,"vfov":67.7},{"name":"cam_right_front","pos":[-0.565,-0.47,1.697],"look":[-0.7687,-0.6389,-0.0299],"up":[-0.023,-0.0191,0.9996],"right":[-0.6392,0.769,0.0],"hfov":100.0,"vfov":67.7},{"name":"cam_left_rear","pos":[0.541,0.135,1.597],"look":[0.796,0.597,-0.0995],"up":[0.0796,0.0597,0.995],"right":[0.6,-0.8,0.0],"hfov":100.0,"vfov":67.7},{"name":"cam_right_rear","pos":[-0.541,0.135,1.597],"look":[-0.796,0.597,-0.0995],"up":[-0.0796,0.0597,0.995],"right":[0.6,0.8,0.0],"hfov":100.0,"vfov":67.7},{"name":"cam_rear_left","pos":[0.22,1.025,1.682],"look":[0.0,0.995,-0.0995],"up":[0.0,0.0995,0.995],"right":[1.0,-0.0,0.0],"hfov":60.0,"vfov":36.0},{"name":"cam_rear_right","pos":[-0.22,1.025,1.682],"look":[0.0,0.995,-0.0995],"up":[0.0,0.0995,0.995],"right":[1.0,-0.0,0.0],"hfov":60.0,"vfov":36.0},{"name":"cam_fender_left","pos":[1.006,-1.11,0.95],"look":[0.866,-0.5,-0.0],"up":[0.0,-0.0,1.0],"right":[-0.5,-0.866,0.0],"hfov":120.0,"vfov":88.5},{"name":"cam_fender_right","pos":[-1.006,-1.11,0.95],"look":[-0.866,-0.5,-0.0],"up":[0.0,-0.0,1.0],"right":[-0.5,0.866,0.0],"hfov":120.0,"vfov":88.5},{"name":"cam_bumper_left","pos":[0.3,-2.345,0.6],"look":[0.1476,-0.9841,-0.0984],"up":[0.0146,-0.0973,0.9951],"right":[-0.9889,-0.1483,0.0],"hfov":170.0,"vfov":162.3},{"name":"cam_bumper_right","pos":[-0.3,-2.345,0.6],"look":[-0.1476,-0.9841,-0.0984],"up":[-0.0146,-0.0973,0.9951],"right":[-0.9889,0.1483,0.0],"hfov":170.0,"vfov":162.3}]};
var on = false, group = null, host = null;
function basis(e) {
  var m = new THREE.Matrix4().makeBasis(new THREE.Vector3().fromArray(e.x), new THREE.Vector3().fromArray(e.y), new THREE.Vector3().fromArray(e.z));
  m.setPosition(new THREE.Vector3().fromArray(e.pos)); return m;
}
function mat(hex, op) { return new THREE.MeshBasicMaterial({ color: hex, transparent: true, opacity: op, side: THREE.DoubleSide, depthWrite: false, toneMapped: false }); }
function lineMat(hex) { return new THREE.LineBasicMaterial({ color: hex, transparent: true, opacity: 0.9, depthWrite: false, toneMapped: false }); }
function label(text, hex) {
  var c = document.createElement("canvas"); c.width = 256; c.height = 48;
  var g = c.getContext("2d"); g.font = "600 26px Inter, system-ui, sans-serif"; g.textAlign = "center"; g.textBaseline = "middle";
  g.fillStyle = "rgba(10,14,22,0.75)"; g.fillRect(0, 0, 256, 48); g.fillStyle = hex; g.fillText(text, 128, 25);
  var t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
  var sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, depthTest: false, depthWrite: false, toneMapped: false }));
  sp.scale.set(0.8, 0.15, 1); sp.renderOrder = 9; return sp;
}
function camColor(n) { return /narrow|mid|wide/.test(n) ? 0x4fc3ff : /bumper/.test(n) ? 0xff7ad9 : /rear_/.test(n) ? 0xb48cff : 0x5cf2c4; }
function pyramid(c) {
  var col = camColor(c.name), g = new THREE.Group();
  var D = /narrow/.test(c.name) ? 9 : /mid/.test(c.name) ? 6 : 3.2;
  var th = Math.tan(Math.min(75, c.hfov / 2) * Math.PI / 180), tv = Math.tan(Math.min(60, c.vfov / 2) * Math.PI / 180);
  var o = new THREE.Vector3().fromArray(c.pos), L = new THREE.Vector3().fromArray(c.look).normalize(),
      U = new THREE.Vector3().fromArray(c.up).normalize(), R = new THREE.Vector3().fromArray(c.right).normalize();
  var k = [[1, 1], [1, -1], [-1, -1], [-1, 1]].map(function (s) {
    return o.clone().addScaledVector(L, D).addScaledVector(R, s[0] * th * D).addScaledVector(U, s[1] * tv * D);
  });
  var P = [o, k[0], o, k[1], o, k[2], o, k[3], k[0], k[1], k[1], k[2], k[2], k[3], k[3], k[0]];
  g.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(P), lineMat(col)));
  var F = [o, k[0], k[1], o, k[1], k[2], o, k[2], k[3], o, k[3], k[0]];
  g.add(new THREE.Mesh(new THREE.BufferGeometry().setFromPoints(F), mat(col, 0.07)));
  var lb = label(c.name.replace("cam_", "cam ").replace(/_/g, " ") + " " + Math.round(c.hfov) + "\u00b0", "#" + col.toString(16).padStart(6, "0"));
  lb.position.copy(o.clone().addScaledVector(L, Math.min(D, 2.2)).addScaledVector(U, 0.25)); g.add(lb);
  return g;
}
function lidar(l) {
  var col = l.kind === "VLS-128" ? 0xffd34d : 0xff9a3c, g = new THREE.Group();
  var e0 = l.el[0] * Math.PI / 180, e1 = l.el[1] * Math.PI / 180;
  // a sphere's theta runs from its +y pole: elevation e is theta = 90 - e. Turned so the pole is the lidar's z.
  var geo = new THREE.SphereGeometry(l.range, 48, 6, 0, Math.PI * 2, Math.PI / 2 - e1, e1 - e0); geo.rotateX(Math.PI / 2);
  var shell = new THREE.Mesh(geo, mat(col, 0.06)), wire = new THREE.LineSegments(new THREE.WireframeGeometry(geo), new THREE.LineBasicMaterial({ color: col, transparent: true, opacity: 0.22, depthWrite: false, toneMapped: false }));
  var frame = new THREE.Group(); frame.add(shell); frame.add(wire); frame.applyMatrix4(basis(l)); g.add(frame);
  var dot = new THREE.Mesh(new THREE.SphereGeometry(0.07, 12, 8), new THREE.MeshBasicMaterial({ color: col, toneMapped: false })); dot.position.fromArray(l.pos); g.add(dot);
  var lb = label(l.kind + (l.name === "lidar_roof" ? " roof" : l.name.indexOf("left") >= 0 ? " left" : " right"), "#" + col.toString(16));
  lb.position.fromArray(l.pos); lb.position.z += 0.35; g.add(lb);
  return g;
}
function radar(r) {
  var col = r.kind === "FLR4+" ? 0xff4d6d : 0xff6f91, g = new THREE.Group(), h = r.fov * Math.PI / 360;
  var fan = new THREE.Mesh(new THREE.CircleGeometry(r.range, 40, -h, 2 * h), mat(col, r.kind === "FLR4+" ? 0.12 : 0.07));
  var edge = new THREE.Line(new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(0, 0, 0), new THREE.Vector3(r.range * Math.cos(-h), r.range * Math.sin(-h), 0)]
    .concat(Array.from({ length: 41 }, function (_, i) { var a = -h + 2 * h * i / 40; return new THREE.Vector3(r.range * Math.cos(a), r.range * Math.sin(a), 0); }))
    .concat([new THREE.Vector3(0, 0, 0)])), lineMat(col));
  var frame = new THREE.Group(); frame.add(fan); frame.add(edge); frame.applyMatrix4(basis(r)); g.add(frame);
  if (r.kind === "FLR4+") { var lb = label("FLR4+ radar 20\u00b0", "#ff4d6d"); lb.position.fromArray(r.pos); lb.position.z += 0.3; g.add(lb); }
  return g;
}
function marker(m) {
  var col = m.name === "gnss" ? 0x9cff57 : 0xffffff, g = new THREE.Group();
  var dot = new THREE.Mesh(new THREE.SphereGeometry(0.06, 12, 8), new THREE.MeshBasicMaterial({ color: col, toneMapped: false, depthTest: false }));
  dot.position.fromArray(m.pos); dot.renderOrder = 9; g.add(dot);
  var lb = label(m.name === "gnss" ? "GNSS antenna" : "IMU", "#" + col.toString(16)); lb.position.fromArray(m.pos); lb.position.z += 0.25; g.add(lb);
  return g;
}
function build() {
  host = S.root.getObjectByName("car"); if (!host) return false;
  group = new THREE.Group(); group.name = "sensors";
  SEN.cams.forEach(function (c) { group.add(pyramid(c)); });
  SEN.lidars.forEach(function (l) { group.add(lidar(l)); });
  SEN.radars.forEach(function (r) { group.add(radar(r)); });
  SEN.markers.forEach(function (m) { group.add(marker(m)); });
  group.traverse(function (o) { o.castShadow = false; o.receiveShadow = false; if (o.isMesh || o.isLine) o.renderOrder = Math.max(o.renderOrder, 6); });
  host.add(group); group.visible = on; return true;
}
S.on("control", function (name, value) { if (name === "sensors") { on = !!value; if (group) group.visible = on; } });
S.on("step", function () { if (!group && on) build(); });
S.on("stop", function () { if (group && group.parent) group.parent.remove(group); });
