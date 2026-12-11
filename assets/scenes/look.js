// The city's light. The engine's "day" sky is set for open scenes (exposure 0.62, the sky's own light at 0.9 and a strong
// sun): the city kit's pale concrete, glass and white paint blow out under it. Here: a camera exposure about two thirds of
// it, half the sky's fill light (the street canyons are in shade), a warmer sun, and less flat hemisphere light.
// The "Brightness" slider scales the exposure (1 = this setting).
// The sun's shadows: the engine keeps three.js's default shadow box (10 m across, the sun 60 m away), so buildings shaded
// the street only in a square round the car, a dark rectangle that followed it. Here the box is 260 m across and the sun
// 700 m away, so every building near the car casts its shadow, and the edge of the box is far out of the picture.
var EXPOSURE = 0.4, ENV = 0.45, SUN = 2.1, HEMI = 0.12, BOX = 130, DIST = 700;
var k = 1, t = 0;
function shadows() {
  var sun = S.sun; if (!sun || !sun.shadow) return;
  var cam = sun.shadow.camera;
  if (cam.right !== BOX) {
    cam.left = -BOX; cam.right = BOX; cam.top = BOX; cam.bottom = -BOX; cam.near = 10; cam.far = DIST + 400;
    cam.updateProjectionMatrix();
    sun.shadow.normalBias = 0.06; sun.shadow.bias = -0.0004;
  }
  var d = sun.position.clone().sub(sun.target.position), L = d.length();
  if (L > 1e-6 && Math.abs(L - DIST) > 1) sun.position.copy(sun.target.position).add(d.multiplyScalar(DIST / L));
}
function apply() {
  S.renderer.toneMappingExposure = EXPOSURE * k;
  S.scene.environmentIntensity = ENV;
  if (S.sun) { S.sun.intensity = SUN; S.sun.color.setHex(0xffe6c8); }
  if (S.hemi) S.hemi.intensity = HEMI;
}
// the engine hands its data list to the scripts only when one of them listens for data: the dashboard, the lights and
// the lidar read it (S.stream()), so listen here
S.on("data", function () {});
S.on("control", function (name, value) { if (name === "brightness") { k = Math.max(0.3, Math.min(2.5, +value || 1)); apply(); } });
// the engine sets its sky after the scripts start: hold this look for the first seconds, then once a second
S.on("step", function (dt) {
  var t0 = t; t += dt || 0.016;
  if (t < 6 || Math.floor(t) !== Math.floor(t0)) apply();
  shadows();
});

// Bloom: the bright parts of the picture (lit signal lamps, headlights, the sun on glass) spill a soft halo. The view is
// drawn through a composer: the scene, then the bloom of what is brighter than THRESHOLD, then the tone mapping and colour.
var THRESHOLD = 1.0, STRENGTH = 0.55, RADIUS = 0.4;
var A = S.A, comp = null, bloom = null;
function composer() {
  if (comp || !A || !A.EffectComposer || !A.UnrealBloomPass) return comp;
  var r = S.renderer, sz = r.getSize(new S.THREE.Vector2());
  comp = new A.EffectComposer(r);
  comp.addPass(new A.RenderPass(S.scene, S.camera));
  bloom = new A.UnrealBloomPass(new S.THREE.Vector2(Math.max(64, sz.x / 2), Math.max(64, sz.y / 2)), STRENGTH, RADIUS, THRESHOLD);
  comp.addPass(bloom);
  if (A.OutputPass) comp.addPass(new A.OutputPass());
  comp.setPixelRatio(r.getPixelRatio()); comp.setSize(sz.x, sz.y);
  return comp;
}
S.on("resize", function (w, h) { if (comp) { comp.setPixelRatio(S.renderer.getPixelRatio()); comp.setSize(w, h); bloom.resolution.set(Math.max(64, w / 2), Math.max(64, h / 2)); } });
S.on("draw", function () { var c = composer(); if (!c) return false; c.render(); return true; });
