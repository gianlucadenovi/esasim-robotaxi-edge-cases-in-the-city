// The robotaxi's flank badges show the EsaSim logo. The car model's own badge texture (material "motional_logo") is
// replaced, as soon as the car is in the scene, by esasim_badge.png from the project's assets: same size and layout,
// so the model's UV mapping is unchanged. Every copy of the car (the 3D view clones it) gets the same texture.
var THREE = S.THREE;
var tex = null, asked = false, done = new WeakSet();

function loadBadge() {
  asked = true;
  var a = S.ctx.assets.find("esasim_badge.png");
  if (!a) { S.status("The EsaSim badge (esasim_badge.png) is not in the project's assets."); return; }
  S.ctx.assets.url(a).then(function (u) {
    new THREE.TextureLoader().load(u, function (t) {
      t.flipY = false;                                   // glTF textures are not flipped
      if ("colorSpace" in t && THREE.SRGBColorSpace) t.colorSpace = THREE.SRGBColorSpace; else if (THREE.sRGBEncoding) t.encoding = THREE.sRGBEncoding;
      t.anisotropy = 8;
      tex = t;
    });
  });
}

function isBadge(m) { return m && /motional|logo_left|logo_right/i.test(m.name || "") && !!m.map; }

function swap() {
  if (!tex) return;
  S.root.traverse(function (o) {
    if (!o.isMesh || !o.material) return;
    var ms = Array.isArray(o.material) ? o.material : [o.material];
    ms.forEach(function (m) {
      if (done.has(m) || !isBadge(m)) return;
      var old = m.map;
      tex.wrapS = old.wrapS; tex.wrapT = old.wrapT;
      m.map = tex; m.needsUpdate = true; done.add(m);
    });
  });
}

var acc = 0;
S.on("step", function (dt) {
  if (!asked) loadBadge();
  acc += dt || 0;
  if (acc < 0.5) return;                                 // the car may be added or cloned later: look twice a second
  acc = 0;
  swap();
});
