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
