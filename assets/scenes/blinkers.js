// The robotaxi's direction lights: amber lamps at the four corners and the repeaters on the front fenders, flashing about
// 1.5 times a second on the side the car is turning to ("car.blink": l, r, or h for both: the hazard lights while the
// passenger gets out). Each lamp is a small amber lens and a glow round it (the view's bloom adds the halo).
// Places in the car's own frame (x to its left, y to its back, z up; the nose is at y = -2.3).
var THREE = S.THREE;
var LAMPS = [   // [side, x, y, z, glow size]
  ["l", 0.80, -2.22, 0.78, 0.7], ["r", -0.80, -2.22, 0.78, 0.7],      // front, in the headlamps' outer corners
  ["l", 0.96, -1.55, 0.86, 0.35], ["r", -0.96, -1.55, 0.86, 0.35],    // side repeaters on the front fenders
  ["l", 0.78, 2.22, 0.92, 0.7], ["r", -0.78, 2.22, 0.92, 0.7]         // rear, in the tail-lamp bar's ends
];
var GLOW = (function () {
  var c = document.createElement("canvas"); c.width = c.height = 64;
  var g = c.getContext("2d"), r = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(0.25, "rgba(255,255,255,0.7)"); r.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = r; g.fillRect(0, 0, 64, 64);
  var t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
})();
var AMBER = 0xff9a1a, lamps = [], host = null;
function build() {
  host = S.root.getObjectByName("car"); if (!host) return false;
  LAMPS.forEach(function (L) {
    var lens = new THREE.Mesh(new THREE.SphereGeometry(0.05, 10, 8), new THREE.MeshStandardMaterial({ color: 0x3a2a10, emissive: AMBER, emissiveIntensity: 0, roughness: 0.3 }));
    lens.position.set(L[1], L[2], L[3]);
    var gl = new THREE.Sprite(new THREE.SpriteMaterial({ map: GLOW, color: AMBER, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }));
    gl.scale.set(L[4], L[4], 1); gl.position.copy(lens.position); gl.visible = false; gl.renderOrder = 5;
    host.add(lens); host.add(gl); lamps.push({ side: L[0], lens: lens, glow: gl });
  });
  return true;
}
var tries = 0;
S.on("step", function () {
  if (!lamps.length) { if (tries++ % 30 === 0) build(); if (!lamps.length) return; }
  var b = String(S.value("car.blink") || ""), on = ((S.time() || 0) * 1.5) % 1 < 0.5;
  lamps.forEach(function (l) {
    var lit = on && (b === l.side || b === "h");
    l.lens.material.emissiveIntensity = lit ? 9 : 0; l.glow.visible = lit;
  });
});
S.on("stop", function () { lamps.forEach(function (l) { if (l.lens.parent) l.lens.parent.remove(l.lens); if (l.glow.parent) l.glow.parent.remove(l.glow); }); });
