// The city's repeated pieces. The procedural block is used five times: loading it five times kept five copies of its
// meshes and textures on the graphics card (and two views doubled that), enough to lose the view. The scene file loads
// it once ("tile_n"); here the other four are clones of it, which share its geometry and textures.
var COPIES = [   // [x, y, z, turn about the vertical, degrees]
  [-259.8, 0, 0, 180], [-239.9, -240, 0.002, 0], [0, -240, 0.006, 180], [259.8, -240, 0.010, 0]
];
var SRC = "tile_n", done = false, made = [];
S.on("step", function () {
  if (done) return;
  var src = S.root.getObjectByName(SRC); if (!src) return;
  var meshes = 0; src.traverse(function (o) { if (o.isMesh) meshes++; });
  if (meshes < 20) return;                         // not loaded yet
  done = true;
  var THREE = S.THREE, z = new THREE.Vector3(0, 0, 1);
  COPIES.forEach(function (c) {
    var k = src.clone(true);                       // a clone shares geometry and materials
    k.name = SRC + "_copy";
    k.position.set(c[0], c[1], c[2]);
    k.quaternion.copy(new THREE.Quaternion().setFromAxisAngle(z, c[3] * Math.PI / 180).multiply(src.quaternion));
    k.traverse(function (o) { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
    src.parent.add(k); made.push(k);
  });
  src.traverse(function (o) { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
});
S.on("stop", function () { made.forEach(function (k) { if (k.parent) k.parent.remove(k); }); });
// The trees' leaves: their textures are cut out by transparency, and drawn blended the edge of every leaf card shows the
// texture's light colour where it fades out (a white rim round each polygon). Leaves are drawn cut out instead: a pixel
// is either leaf or nothing (alpha test at 0.5), with no blending, so there is no rim, and they sort and cast shadows
// properly. Done once for each city piece when it has loaded.
var fixed = {};
function fixFoliage(root) {
  var n = 0;
  root.traverse(function (o) {
    if (!o.isMesh || !o.material) return;
    [].concat(o.material).forEach(function (m) {
      if (fixed[m.uuid]) return;
      var leafy = /leaf|leaves|foliage|tree|plant|bush|hedge|grass|ivy|branch/i.test((m.name || "") + " " + (o.name || ""));
      var glass = /glass|window|water/i.test((m.name || "") + " " + (o.name || ""));
      var cut = m.map && !glass && (leafy || m.alphaTest > 0 || (m.transparent && m.opacity >= 0.99));
      if (!cut) return;
      fixed[m.uuid] = 1;
      m.alphaTest = 0.5; m.transparent = false; m.depthWrite = true; m.opacity = 1;
      m.side = S.THREE.DoubleSide; if (m.map) m.map.premultiplyAlpha = false;
      m.needsUpdate = true; n++;
    });
  });
  return n;
}
var foliageDone = {}, fAcc = 0;
S.on("step", function (dt) {
  fAcc += dt || 0.016; if (fAcc < 1) return; fAcc = 0;
  ["tile_n", "tile_ne"].forEach(function (id) {
    if (foliageDone[id]) return;
    var t = S.root.getObjectByName(id); if (!t) return;
    var meshes = 0; t.traverse(function (o) { if (o.isMesh) meshes++; }); if (meshes < 20) return;
    foliageDone[id] = true; fixFoliage(t);
  });
});
