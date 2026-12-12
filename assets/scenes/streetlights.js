// The street lights: at dusk the lamps on the city's own light poles come on and stay on until dawn.
// The poles are found in the city models: parts named like a street lamp, or else the parts that repeat across the city
// with the shape of a light pole (4 to 12 m tall, under 3.5 m across). Each lamp head (the top of the pole, at the end of
// its arm) gets a warm glow; the 14 lamps nearest the camera also get a real light shining down on the street, moved from
// lamp to lamp as the camera goes (a city's hundreds of lights at once would be too much for the graphics card).
var THREE = S.THREE;
var heads = [], glows = null, pool = [], found = false, tries = 0, acc = 0, info = "";
var NEAR = 14, MATS = "";
function bboxRoot(o) { var b = new THREE.Box3().setFromObject(o); var inv = new THREE.Matrix4().copy(S.root.matrixWorld).invert(); return b.applyMatrix4(inv); }
function scan() {
  var tiles = []; S.root.traverse(function (o) { if (/^tile_/.test(o.name || "")) tiles.push(o); });
  if (tiles.length < 2) return false;
  var ok = true; tiles.forEach(function (t) { var n = 0; t.traverse(function (o) { if (o.isMesh) n++; }); if (n < 20) ok = false; });
  if (!ok) return false;
  S.root.updateMatrixWorld(true);
  var named = [], byGeo = {};
  tiles.forEach(function (t) {
    t.traverse(function (o) {
      if (!o.isMesh) return;
      var nm = (o.name || "") + " " + ((o.material && o.material.name) || "") + " " + ((o.parent && o.parent.name) || "");
      if (/street.?light|streetlamp|lamp.?post|lamppost|light.?pole|lantern|street_lamp/i.test(nm)) named.push(o);
      var k = o.geometry.uuid; (byGeo[k] = byGeo[k] || []).push(o);
    });
  });
  // what the models offer: materials that glow or are named like lamps (for the record)
  var mats = {};
  tiles.forEach(function (t) { t.traverse(function (o) { if (!o.isMesh) return; [].concat(o.material).forEach(function (m) { var e = m.emissive ? (m.emissive.r + m.emissive.g + m.emissive.b) * (m.emissiveIntensity || 1) : 0; var nm = m.name || "?"; if (e > 0.05 || /light|lamp|bulb|glow|emis|neon/i.test(nm)) { mats[nm] = (mats[nm] || 0) + 1; } }); }); });
  MATS = Object.keys(mats).map(function (k) { return k + "x" + mats[k]; }).join(", ");
  var poles = named;
  var how = "named";
  if (poles.length < 8) {                       // by shape: a part repeated 10+ times, tall and thin
    poles = []; how = "shape";
    Object.keys(byGeo).forEach(function (k) {
      var list = byGeo[k]; if (list.length < 10) return;
      var b = bboxRoot(list[0]), sz = b.getSize(new THREE.Vector3());
      if (sz.z > 4 && sz.z < 12 && Math.max(sz.x, sz.y) < 3.5 && Math.min(sz.x, sz.y) < 1.2 && b.min.z < 1.0) poles = poles.concat(list);
    });
  }
  poles.forEach(function (o) {
    var b = bboxRoot(o), sz = b.getSize(new THREE.Vector3());
    if (sz.z < 2.5) return;
    // the lamp head: at the top, at the end of the arm (the far side of the top from the pole's foot)
    var c = b.getCenter(new THREE.Vector3()), top = b.max.z - 0.25;
    var hx = c.x, hy = c.y;
    if (Math.max(sz.x, sz.y) > 1.0) {
      // the foot: the corner of the box nearer the bottom vertices is unknown; take the end farther from the box centre in the
      // long direction toward the street: approximate by the box end farther from the tile's sidewalk (unknown) = use the end
      // whose x or y is farther from the nearest street line is not known either, so put the head at the box's far end along
      // its long side, the end away from where the mesh has most vertices
      var pos = o.geometry.attributes.position, v = new THREE.Vector3(), M = new THREE.Matrix4().multiplyMatrices(new THREE.Matrix4().copy(S.root.matrixWorld).invert(), o.matrixWorld), sx = 0, sy = 0, n = 0;
      for (var i = 0; i < pos.count; i += Math.max(1, Math.floor(pos.count / 300))) { v.fromBufferAttribute(pos, i).applyMatrix4(M); if (v.z < b.min.z + 1.5) { sx += v.x; sy += v.y; n++; } }
      if (n) { var fx = sx / n, fy = sy / n; if (sz.x > sz.y) hx = fx < c.x ? b.max.x - 0.3 : b.min.x + 0.3; else hy = fy < c.y ? b.max.y - 0.3 : b.min.y + 0.3; }
    }
    heads.push(new THREE.Vector3(hx, hy, top));
  });
  // one lamp per pole even when a pole is made of several parts
  var uniq = [];
  heads.forEach(function (h) { if (!uniq.some(function (u) { return u.distanceTo(h) < 1.5; })) uniq.push(h); });
  heads = uniq;
  info = "street lights: " + heads.length + " (" + how + ")";
  // the glows, as one points cloud (cheap): warm sprites at every head
  var g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.Float32BufferAttribute([].concat.apply([], heads.map(function (h) { return [h.x, h.y, h.z]; })), 3));
  var c2 = document.createElement("canvas"); c2.width = c2.height = 64; var x = c2.getContext("2d"), r = x.createRadialGradient(32, 32, 0, 32, 32, 32);
  r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(0.2, "rgba(255,240,210,0.8)"); r.addColorStop(1, "rgba(255,220,170,0)"); x.fillStyle = r; x.fillRect(0, 0, 64, 64);
  var tex = new THREE.CanvasTexture(c2); tex.colorSpace = THREE.SRGBColorSpace;
  glows = new THREE.Points(g, new THREE.PointsMaterial({ size: 2.2, map: tex, color: 0xffd9a0, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false, sizeAttenuation: true, toneMapped: false }));
  glows.userData.mine = true; glows.renderOrder = 4; S.root.add(glows);
  for (var k2 = 0; k2 < Math.min(NEAR, heads.length); k2++) {
    var L = new THREE.SpotLight(0xffd9a8, 0, 28, 1.05, 0.7, 1.4); L.castShadow = false;
    S.root.add(L); S.root.add(L.target); pool.push(L);
  }
  return true;
}
var tmp = new THREE.Vector3();
S.on("step", function (dt) {
  if (!found) { if (tries++ % 60 === 0) found = scan(); if (!found) return; if (info) S.status(info + " | " + MATS.slice(0, 300)); }
  var night = 1 - (S.scene.userData.dayF === undefined ? 1 : S.scene.userData.dayF);
  var on = Math.max(0, Math.min(1, (night - 0.25) / 0.35));      // on from dusk, off at dawn
  glows.material.opacity = on;
  acc += dt || 0.016; if (acc < 0.5 && on > 0) { pool.forEach(function (L) { L.intensity = on * 90; }); return; }
  acc = 0;
  if (on <= 0) { pool.forEach(function (L) { L.intensity = 0; }); return; }
  // the lamps nearest the camera get the real lights
  var cp = S.root.worldToLocal(S.camera.getWorldPosition(tmp.set(0, 0, 0)));
  var near = heads.map(function (h, i) { return [h.distanceToSquared(cp), i]; }).sort(function (a, b) { return a[0] - b[0]; }).slice(0, pool.length);
  near.forEach(function (n, j) { var h = heads[n[1]], L = pool[j]; L.position.copy(h); L.target.position.set(h.x, h.y, 0); L.intensity = on * 90; });
});
S.on("stop", function () { if (glows && glows.parent) glows.parent.remove(glows); pool.forEach(function (L) { if (L.parent) L.parent.remove(L); }); });
