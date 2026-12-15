// The city's edge: the city is closed all round by a sidewalk with its kerb and, beyond it, a concrete wall that no car
// can climb, just outside the city pieces. The drive builds the same boxes into its physics, its lidars and radars and
// its cameras, and sends them on its env stream (env.edge: [x0, y0, x1, y1, top, kind], kind 1 sidewalk, 2 wall); this
// draws them in the 3D view, once they arrive.
var THREE = S.THREE;
var built = false;
function build(list) {
  var g = new THREE.Group(); g.name = "city_edge";
  var mats = {
    1: new THREE.MeshStandardMaterial({ color: 0x9d9b94, roughness: 0.92, metalness: 0 }),
    2: new THREE.MeshStandardMaterial({ color: 0x7f7f7c, roughness: 0.85, metalness: 0 })
  };
  var cap = new THREE.MeshStandardMaterial({ color: 0xc9c7bf, roughness: 0.7, metalness: 0 });
  list.forEach(function (b) {
    var x0 = +b[0], y0 = +b[1], x1 = +b[2], y1 = +b[3], top = +b[4], kind = +b[5] || 1;
    var w = Math.abs(x1 - x0), d = Math.abs(y1 - y0);
    if (!(w > 0 && d > 0 && top > 0)) return;
    var m = new THREE.Mesh(new THREE.BoxGeometry(w, d, top), mats[kind] || mats[1]);
    m.position.set((x0 + x1) / 2, (y0 + y1) / 2, top / 2);
    m.castShadow = kind === 2; m.receiveShadow = true;
    m.userData.mine = true;
    g.add(m);
    if (kind === 2) {                                   // a lighter coping stone on top of the wall
      var c = new THREE.Mesh(new THREE.BoxGeometry(w + 0.08, d + 0.08, 0.08), cap);
      c.position.set((x0 + x1) / 2, (y0 + y1) / 2, top + 0.04); c.userData.mine = true; g.add(c);
    }
  });
  S.root.add(g);
  built = true;
}
S.on("step", function () {
  if (built) return;
  var e = S.value("env.edge");
  if (e && e.length) { try { build(e); } catch (err) { console.error(err); built = true; } }
});
