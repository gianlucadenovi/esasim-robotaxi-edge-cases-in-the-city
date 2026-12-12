// The robotaxi's direction lights: amber lamps at the four corners and the repeaters on the front fenders, flashing about
// 1.5 times a second on the side the car is turning to ("car.blink": l, r, or h for both: the hazard lights while the
// passenger gets out). Each lamp is a small amber lens and a glow round it (the view's bloom adds the halo).
// Places in the car's own frame (x to its left, y to its back, z up; the nose is at y = -2.3).
var THREE = S.THREE;
var LAMPS = [   // [side, x, y, z, glow size]
  ["l", 0.80, -2.22, 0.78, 0.7], ["r", -0.80, -2.22, 0.78, 0.7],      // front, in the headlamps' outer corners
  ["l", 0.96, -1.55, 0.86, 0.35], ["r", -0.96, -1.55, 0.86, 0.35]     // side repeaters on the front fenders (the rear ones: taillights.js)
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
  OTHER.forEach(function (L) { lamp(L[0], L); });
  // the headlights: two spot lights from the headlamps, a little down, lit from dusk to dawn
  [0.70, -0.70].forEach(function (x) {
    var sp = new THREE.SpotLight(0xfff2dc, 0, 80, 0.42, 0.55, 1.3);
    sp.position.set(x, -2.2, 0.78); sp.target.position.set(x * 1.6, -22, -0.6);
    host.add(sp); host.add(sp.target); heads.push(sp);
  });
  return true;
}
// The other lamps: the position lights always on (white at the front, in the headlamps; red at the back, in the tail
// lamps), the stop lamps (the tail lamps bright, and the high stop lamp at the top of the tailgate) while the car brakes
// ("car.brake"), and the white reversing lamps while it backs up ("car.gear" R). Each a lens and a soft glow round it.
var OTHER = [   // [kind, x, y, z, glow size]
  ["pos_f", 0.70, -2.24, 0.80, 0.55], ["pos_f", -0.70, -2.24, 0.80, 0.55],
  ["rev", 0.45, 2.26, 0.55, 0.45], ["rev", -0.45, 2.26, 0.55, 0.45]
];
var COL = { pos_f: 0xfff4e0, tail: 0xff1a12, chmsl: 0xff1a12, rev: 0xffffff };
var others = [], heads = [];
function lamp(kind, L) {
  var col = COL[kind];
  var lens = new THREE.Mesh(new THREE.SphereGeometry(kind === "chmsl" ? 0.035 : 0.05, 10, 8), new THREE.MeshStandardMaterial({ color: 0x222222, emissive: col, emissiveIntensity: 0, roughness: 0.3 }));
  if (kind === "chmsl") lens.scale.set(5, 0.6, 0.7);
  lens.position.set(L[1], L[2], L[3]);
  var gl = new THREE.Sprite(new THREE.SpriteMaterial({ map: GLOW, color: col, transparent: true, opacity: 0, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }));
  gl.scale.set(L[4], L[4], 1); gl.position.copy(lens.position); gl.renderOrder = 5;
  if (kind === "chmsl") gl.scale.set(L[4] * 1.8, L[4] * 0.5, 1);
  host.add(lens); host.add(gl); others.push({ kind: kind, lens: lens, glow: gl });
}
function shine(l, level, glow) { l.lens.material.emissiveIntensity = level; l.glow.material.opacity = glow; l.glow.visible = glow > 0; }
var tries = 0;
S.on("step", function () {
  if (!lamps.length) { if (tries++ % 30 === 0) build(); if (!lamps.length) return; }
  var b = String(S.value("car.blink") || ""), on = ((S.time() || 0) * 1.5) % 1 < 0.5;
  lamps.forEach(function (l) {
    var lit = on && (b === l.side || b === "h");
    l.lens.material.emissiveIntensity = lit ? 9 : 0; l.glow.visible = lit;
  });
  var night = 1 - (S.scene.userData.dayF === undefined ? 1 : S.scene.userData.dayF);
  heads.forEach(function (h) { h.intensity = 260 * Math.max(0, Math.min(1, (night - 0.2) / 0.5)); });
  var brake = +S.value("car.brake") > 0.5, rev = String(S.value("car.gear") || "") === "R";
  others.forEach(function (l) {
    if (l.kind === "pos_f") shine(l, 3.5, 0.45);                       // position lights: always on, soft
    else if (l.kind === "tail") shine(l, brake ? 10 : 2.2, brake ? 0.95 : 0.35);   // tail lamps, bright when braking
    else if (l.kind === "chmsl") shine(l, brake ? 10 : 0, brake ? 0.9 : 0);
    else if (l.kind === "rev") shine(l, rev ? 7 : 0, rev ? 0.7 : 0);
  });
});
S.on("stop", function () { others.forEach(function (l) { if (l.lens.parent) l.lens.parent.remove(l.lens); if (l.glow.parent) l.glow.parent.remove(l.glow); }); lamps.forEach(function (l) { if (l.lens.parent) l.lens.parent.remove(l.lens); if (l.glow.parent) l.glow.parent.remove(l.glow); }); });
