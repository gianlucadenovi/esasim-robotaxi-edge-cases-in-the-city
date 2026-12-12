// The city's light: a day of 24 minutes (one hour a minute of the drive), starting at noon when the drive starts.
//  - the sun: where it is over Manhattan (40.7 degrees north, late April) at that hour, its colour and strength from its
//    height, the sky drawn for it, and the light the sky gives (its environment) redone every few seconds
//  - shadows: the sun's shadow is fitted every frame to what the camera sees (out to 230 m; 80 m from inside the car), in the
//    sun's own frame, so everything in view casts and gets shadows, the inside of the car included; the fit is snapped to
//    the shadow map's texels so the shadows do not shimmer as the camera moves
//  - bloom: the bright parts of the picture spill a soft halo
//  - a lens flare when the sun itself is in view and not hidden behind a building
// The "Brightness" slider scales the exposure (1 = this setting).
var THREE = S.THREE, A = S.A;
var LAT = 40.7 * Math.PI / 180, DECL = 13 * Math.PI / 180;          // Manhattan, late April
var DAY_START = 12, MIN_PER_HOUR = 1;                              // noon at the start; 24 minutes a day
var k = 1, dist = 900, shadowFar = 230, mapDone = false;
var V3 = THREE.Vector3;
var SHIFT = 0;                                                       // hours added by the clock's buttons
try { SHIFT = +(localStorage.getItem("robotaxi.hourShift") || 0) || 0; } catch (e) { }
function hourNow() { var t = +S.time() || 0; return (((DAY_START + SHIFT + t / (60 * MIN_PER_HOUR)) % 24) + 24) % 24; }
S.scene.userData.hourNow = hourNow;
function sunDirRoot(h) {                 // the direction to the sun in the city's frame (x east, y north, z up)
  var H = (h - 12) * 15 * Math.PI / 180;
  var sinEl = Math.sin(LAT) * Math.sin(DECL) + Math.cos(LAT) * Math.cos(DECL) * Math.cos(H), el = Math.asin(sinEl);
  var az = Math.atan2(Math.sin(H), Math.cos(H) * Math.sin(LAT) - Math.tan(DECL) * Math.cos(LAT)) + Math.PI;   // from north, clockwise
  return { el: el, v: new V3(Math.sin(az) * Math.cos(el), Math.cos(az) * Math.cos(el), Math.sin(el)) };
}
// the sun's colour by its height (degrees): through more air near the horizon its blue is scattered away
var SUNC = [[-1, [1.00, 0.30, 0.12]], [1, [1.00, 0.42, 0.18]], [4, [1.00, 0.55, 0.28]], [9, [1.00, 0.70, 0.42]],
            [16, [1.00, 0.84, 0.62]], [28, [1.00, 0.94, 0.84]], [45, [1.00, 0.98, 0.95]]];
function sunColor(el, out) {
  var a = SUNC[0], b = SUNC[SUNC.length - 1];
  for (var i = 0; i < SUNC.length - 1; i++) if (el >= SUNC[i][0] && el <= SUNC[i + 1][0]) { a = SUNC[i]; b = SUNC[i + 1]; break; }
  if (el > SUNC[SUNC.length - 1][0]) a = b; if (el < SUNC[0][0]) b = a;
  var f = b[0] > a[0] ? (el - a[0]) / (b[0] - a[0]) : 0;
  out.setRGB(a[1][0] + (b[1][0] - a[1][0]) * f, a[1][1] + (b[1][1] - a[1][1]) * f, a[1][2] + (b[1][2] - a[1][2]) * f);
}
var skyDay = new THREE.Color("#cfe2ff"), skyNight = new THREE.Color("#1a2650"), skyGold = new THREE.Color("#ffb07a");
var gndDay = new THREE.Color("#6b6256"), gndNight = new THREE.Color("#0b0d14"), gndGold = new THREE.Color("#7a4a3a");
var fogGold = new THREE.Color("#e8a070");
function smooth(a, b, x) { var t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); }
var rootQ = new THREE.Quaternion(), dirScene = new V3(0, 1, 0), lightDir = new V3(0, 1, 0), elev = 1, dayF = 1, moon = false;
var sky = null, envT = 0, envTex = null, fogDay = new THREE.Color("#b8c3cf"), fogNight = new THREE.Color("#0c1220");
function findSky() { if (sky) return sky; S.scene.traverse(function (o) { if (!sky && o.material && o.material.uniforms && o.material.uniforms.sunPosition) sky = o; }); return sky; }
function light(dt) {
  var s = sunDirRoot(hourNow());
  S.root.getWorldQuaternion(rootQ); dirScene.copy(s.v).applyQuaternion(rootQ).normalize();
  elev = s.el * 180 / Math.PI; dayF = smooth(-7, 8, elev); S.scene.userData.dayF = dayF;
  var sunUp = smooth(-1, 6, elev);
  moon = sunUp < 0.02;
  if (S.sun) {
    if (!moon) {
      S.sun.intensity = 2.1 * sunUp;
      sunColor(elev, S.sun.color);                                    // deep red-orange at the horizon, golden, then white
    } else {                                                          // at night the moon, high in the opposite sky: faint, blue
      S.sun.intensity = 0.45; S.sun.color.setRGB(0.62, 0.72, 1.0);
    }
    S.sun.castShadow = true;
  }
  if (moon) { lightDir.set(-dirScene.x, Math.max(0.5, -dirScene.y), -dirScene.z).normalize(); } else lightDir.copy(dirScene);
  if (S.hemi) {
    S.hemi.intensity = 0.12 + 0.05 * dayF;
    // the light of the sky itself: blue by day; at sunset and sunrise the side of the sky by the sun glows warm (peach and
    // pink) for a few degrees either side of the horizon; then the blue hour, then the night's dark blue
    var glow = Math.max(0, 1 - Math.abs(elev - 1) / 9);                // strongest with the sun just above the horizon
    if (S.hemi.color) S.hemi.color.copy(skyDay).lerp(skyNight, 1 - dayF).lerp(skyGold, 0.65 * glow);
    if (S.hemi.groundColor) S.hemi.groundColor.copy(gndDay).lerp(gndNight, 1 - dayF).lerp(gndGold, 0.5 * glow);
  }
  S.scene.environmentIntensity = 0.16 + 0.3 * dayF;
  S.renderer.toneMappingExposure = 0.4 * k * (1 + 0.9 * (1 - dayF));
  if (S.scene.fog) {                                                  // the haze takes the colour of the low sun too
    var glow2 = Math.max(0, 1 - Math.abs(elev - 1) / 9);
    S.scene.fog.color.copy(fogNight).lerp(fogDay, dayF).lerp(fogGold, 0.55 * glow2);
  }
  var sk = findSky();
  if (sk) sk.material.uniforms.sunPosition.value.copy(dirScene);
  // the light from the sky: redone every 6 s (the sun moves 1.5 degrees in that time)
  envT -= dt || 0.016;
  if (sk && A && A.Sky && S.pmrem && envT <= 0) {
    envT = 6;
    try {
      var es = new THREE.Scene(), s2 = new A.Sky(); s2.scale.setScalar(3000);
      var u = sk.material.uniforms; Object.keys(u).forEach(function (n) { var w = s2.material.uniforms[n]; if (!w) return; if (u[n].value && u[n].value.clone) w.value.copy(u[n].value); else w.value = u[n].value; });
      es.add(s2); var t = S.pmrem.fromScene(es).texture;
      if (envTex) envTex.dispose(); envTex = t; S.scene.environment = t;
      s2.geometry.dispose(); s2.material.dispose();
    } catch (e) { }
  }
}
// ---- shadows fitted to the view
var corners = [], tmp = new V3(), lm = new THREE.Matrix4(), lmi = new THREE.Matrix4(), sdir = new V3();
for (var i = 0; i < 8; i++) corners.push(new V3());
function fitShadow() {
  var sun = S.sun, cam = S.camera; if (!sun || !sun.shadow || !sun.castShadow) return;
  if (!mapDone) {           // a 4096 x 4096 shadow map (the engine's is 2048 at this quality)
    mapDone = true;
    try { var mx = S.renderer.capabilities.maxTextureSize || 4096; sun.shadow.mapSize.set(Math.min(4096, mx), Math.min(4096, mx)); if (sun.shadow.map) { sun.shadow.map.dispose(); sun.shadow.map = null; } } catch (e) { }
  }
  var sc = sun.shadow.camera, size = sun.shadow.mapSize.x || 2048;
  // the camera's view, cut at shadowFar (or less when the fog closes in), as 8 corners in the world
  cam.updateMatrixWorld();
  // from inside the car (the driver's seat, the car's own cameras) the shadows near matter most: a shorter reach, so the
  // shadow map's texels are smaller (a few centimetres) and the cabin's shadows sharp
  var carObj = S.root.getObjectByName("car"), inCar = false;
  if (carObj) { var lp = carObj.worldToLocal(cam.getWorldPosition(tmp.set(0, 0, 0))); inCar = Math.abs(lp.x) < 1.1 && Math.abs(lp.y) < 2.6 && lp.z > 0.3 && lp.z < 2.1; }
  // a box of fixed size (it does not grow and shrink as the camera turns, which made the shadows crawl), round a point
  // ahead of the camera, its centre snapped to whole shadow-map texels; the sun's direction for the shadows is moved on
  // only in small steps (a tenth of a degree, about every half second), so the shadows hold still between them
  var R = inCar ? 40 : 115;
  if (sdir.lengthSq() === 0 || sdir.angleTo(lightDir) > 0.0018) sdir.copy(lightDir);
  var vd = cam.getWorldDirection(new V3()); vd.y = 0; if (vd.lengthSq() < 1e-6) vd.set(0, 0, -1); vd.normalize();   // (the world is y-up)
  var ctrW = cam.getWorldPosition(new V3()).addScaledVector(vd, R * 0.55); ctrW.y = S.root.getWorldPosition(new V3()).y;
  lm.lookAt(new V3(0, 0, 0), sdir.clone().negate(), Math.abs(sdir.y) > 0.99 ? new V3(0, 0, 1) : new V3(0, 1, 0));
  lmi.copy(lm).invert();
  var side = 2 * R, texel = side / size, cl = ctrW.clone().applyMatrix4(lmi);
  cl.x = Math.round(cl.x / texel) * texel; cl.y = Math.round(cl.y / texel) * texel;
  var c = cl.applyMatrix4(lm), lo = { z: -R }, hi = { z: R };
  // (the sun and its target may hang under a rotated parent: their positions go in their parents' frames)
  var pw = c.clone().addScaledVector(sdir, dist);
  if (sun.target.parent) { sun.target.parent.updateMatrixWorld(); sun.target.position.copy(sun.target.parent.worldToLocal(c.clone())); } else sun.target.position.copy(c);
  sun.target.updateMatrixWorld();
  if (sun.parent) { sun.parent.updateMatrixWorld(); sun.position.copy(sun.parent.worldToLocal(pw)); } else sun.position.copy(pw);
  sun.updateMatrixWorld();
  sc.left = -side / 2; sc.right = side / 2; sc.top = side / 2; sc.bottom = -side / 2;
  sc.near = 1; sc.far = dist + (hi.z - lo.z) / 2 + 300;                   // tall buildings out of view still cast into it
  sc.updateProjectionMatrix();
  sun.shadow.normalBias = Math.max(0.015, texel * 0.5); sun.shadow.bias = -0.0002;
}
var shadowFrame = 0;
var DBG = "", DBG2 = "", HELP = null, TESTMODE = false;
// ---- bloom
var THRESHOLD = 1.0, STRENGTH = 0.55, RADIUS = 0.4, comp = null, bloom = null;
function composer() {
  if (comp || !A || !A.EffectComposer || !A.UnrealBloomPass) return comp;
  var r = S.renderer, sz = r.getSize(new THREE.Vector2());
  // antialiasing: drawing through the bloom passes skips the canvas's own multisampling, so the composer draws into a
  // 4x multisampled target instead (smooth edges on buildings, poles and the car, at little cost on a desktop GPU)
  var pr = r.getPixelRatio(), maxS = (r.capabilities && r.capabilities.maxSamples) || 4;
  var rt = new THREE.WebGLRenderTarget(Math.max(1, sz.x * pr), Math.max(1, sz.y * pr), { type: THREE.HalfFloatType, samples: Math.min(4, maxS) });
  try { comp = new A.EffectComposer(r, rt); } catch (e) { comp = new A.EffectComposer(r); }
  comp.addPass(new A.RenderPass(S.scene, S.camera));
  bloom = new A.UnrealBloomPass(new THREE.Vector2(Math.max(64, sz.x / 2), Math.max(64, sz.y / 2)), STRENGTH, RADIUS, THRESHOLD);
  comp.addPass(bloom);
  if (A.OutputPass) comp.addPass(new A.OutputPass());
  comp.setPixelRatio(r.getPixelRatio()); comp.setSize(sz.x, sz.y);
  return comp;
}
// ---- lens flare: a glow on the sun and a row of soft rings and discs along the line through the middle of the picture;
// shown only when the sun is in front of the camera and the picture at its place is bright sky (not a building)
var flare = new THREE.Scene(), ortho = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), pieces = [], fl = 0, seen = 0;
function flareTex(kind) {
  var c = document.createElement("canvas"); c.width = c.height = 128; var g = c.getContext("2d"), r = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  if (kind === "ring") { r.addColorStop(0, "rgba(255,255,255,0)"); r.addColorStop(0.72, "rgba(255,255,255,0)"); r.addColorStop(0.86, "rgba(255,255,255,0.55)"); r.addColorStop(1, "rgba(255,255,255,0)"); }
  else if (kind === "disc") { r.addColorStop(0, "rgba(255,255,255,0.5)"); r.addColorStop(0.8, "rgba(255,255,255,0.35)"); r.addColorStop(1, "rgba(255,255,255,0)"); }
  else { r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(0.12, "rgba(255,250,235,0.85)"); r.addColorStop(0.4, "rgba(255,230,190,0.18)"); r.addColorStop(1, "rgba(255,220,180,0)"); }
  g.fillStyle = r; g.fillRect(0, 0, 128, 128); var t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
var TEX = { glow: flareTex("glow"), ring: flareTex("ring"), disc: flareTex("disc") };
// [kind, place along the line (0 the sun, 1 the middle, 2 the mirror point), size (fraction of the picture's height), colour, strength]
[["glow", 0, 0.55, 0xfff3dd, 0.9], ["disc", 0.45, 0.05, 0x9fd0ff, 0.35], ["ring", 0.7, 0.16, 0xffc58a, 0.3], ["disc", 1.1, 0.03, 0xb3ff9e, 0.35],
 ["disc", 1.35, 0.09, 0x7fb4ff, 0.25], ["ring", 1.6, 0.3, 0xd2a8ff, 0.18], ["disc", 1.85, 0.06, 0xffd27f, 0.3]].forEach(function (p) {
  var m = new THREE.Sprite(new THREE.SpriteMaterial({ map: TEX[p[0]], color: p[3], transparent: true, blending: THREE.AdditiveBlending, depthTest: false, depthWrite: false, toneMapped: false }));
  m.userData = { at: p[1], size: p[2], k: p[4] }; flare.add(m); pieces.push(m);
});
var px = new Uint8Array(4 * 9), pbo = null, pend = null, sunSeen = 0;
function drawFlare() {
  var r = S.renderer, cam = S.camera, gl = r.getContext();
  var sp = cam.position.clone().addScaledVector(dirScene, 5000).project(cam);
  var front = dirScene.dot(cam.getWorldDirection(tmp)) > 0 && Math.abs(sp.x) < 1.15 && Math.abs(sp.y) < 1.15 && elev > -1;
  var want = 0;
  if (front && Math.abs(sp.x) < 0.99 && Math.abs(sp.y) < 0.99) {
    // the picture at the sun's place (3 x 3 pixels): bright sky means it is in view
    var w = r.domElement.width, h = r.domElement.height, x = Math.round((sp.x + 1) / 2 * w) - 1, y = Math.round((sp.y + 1) / 2 * h) - 1;
    want = sunSeen;
    // reading the picture back at once makes the processor wait for the graphics card every frame; instead the read is
    // queued (into a buffer on the card, with a fence) and its answer taken a frame or two later, when it is ready
    try {
      if (!pend && gl.fenceSync) {
        if (!pbo) { pbo = gl.createBuffer(); gl.bindBuffer(gl.PIXEL_PACK_BUFFER, pbo); gl.bufferData(gl.PIXEL_PACK_BUFFER, 36, gl.STREAM_READ); }
        gl.bindBuffer(gl.PIXEL_PACK_BUFFER, pbo);
        gl.readPixels(x, y, 3, 3, gl.RGBA, gl.UNSIGNED_BYTE, 0);
        gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null);
        pend = gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE, 0); gl.flush();
      }
    } catch (e) { pend = null; }
  } else sunSeen = 0;
  if (pend) {
    var stt = gl.getSyncParameter(pend, gl.SYNC_STATUS);
    if (stt === gl.SIGNALED) {
      gl.deleteSync(pend); pend = null;
      gl.bindBuffer(gl.PIXEL_PACK_BUFFER, pbo); gl.getBufferSubData(gl.PIXEL_PACK_BUFFER, 0, px); gl.bindBuffer(gl.PIXEL_PACK_BUFFER, null);
      var s = 0; for (var i = 0; i < 9; i++) s += px[4 * i] + px[4 * i + 1] + px[4 * i + 2];
      sunSeen = s / 27 > 225 ? 1 : 0;
    }
  }
  seen += (want - seen) * 0.15; fl = seen * smooth(-1, 4, elev);
  if (fl < 0.01) return;
  var asp = cam.aspect; ortho.left = -asp; ortho.right = asp; ortho.top = 1; ortho.bottom = -1; ortho.updateProjectionMatrix();
  var sx = sp.x * asp, sy = sp.y;
  pieces.forEach(function (m) {
    var a = m.userData.at; m.position.set(sx * (1 - a), sy * (1 - a), -0.5); m.scale.set(2 * m.userData.size, 2 * m.userData.size, 1);
    m.material.opacity = fl * m.userData.k * (a === 0 ? 1 : 0.6 + 0.4 * (1 - Math.min(1, Math.hypot(sx, sy))));
  });
  var ac = r.autoClear; r.autoClear = false; r.render(flare, ortho); r.autoClear = ac;
}
// ---- the clock, top middle of the view
// with a button each side: an hour earlier, an hour later (held: keeps going); the shift is kept for the next visit
var clockBox = document.createElement("div");
clockBox.style.cssText = "position:absolute;top:12px;left:50%;transform:translateX(-50%);z-index:4;display:flex;gap:6px;align-items:center;pointer-events:none";
var clock = document.createElement("div");
clock.style.cssText = "pointer-events:none;padding:4px 12px;border-radius:8px;" +
  "background:rgba(10,14,22,.7);color:#e6e9ef;font:600 13px Inter,system-ui,sans-serif;letter-spacing:.03em;min-width:96px;text-align:center";
function hourBtn(label, d, tip) {
  var b = document.createElement("button"); b.textContent = label; b.title = tip;
  b.style.cssText = "all:unset;cursor:pointer;pointer-events:auto;padding:4px 9px;border-radius:8px;background:rgba(10,14,22,.7);color:#e6e9ef;" +
    "font:600 13px Inter,system-ui,sans-serif;user-select:none";
  var rep = null;
  function step() { SHIFT = ((SHIFT + d) % 24 + 24) % 24; envT = 0; try { localStorage.setItem("robotaxi.hourShift", String(SHIFT)); } catch (e) { } }
  b.addEventListener("pointerdown", function (e) { e.stopPropagation(); step(); clearInterval(rep); var n = 0; rep = setInterval(function () { if (++n > 2) step(); }, 180); });
  ["pointerup", "pointerleave", "pointercancel"].forEach(function (ev) { b.addEventListener(ev, function () { clearInterval(rep); rep = null; }); });
  b.addEventListener("click", function (e) { e.stopPropagation(); });
  return b;
}
clockBox.appendChild(hourBtn("◀ 1h", -1, "An hour earlier (hold to keep going)"));
clockBox.appendChild(clock);
clockBox.appendChild(hourBtn("1h ▶", 1, "An hour later (hold to keep going)"));
if (S.el) S.el.appendChild(clockBox);
var lastClock = "";
function showClock() {
  var h = hourNow(), hh = Math.floor(h), mm = Math.floor((h - hh) * 60), txt = (hh < 10 ? "0" : "") + hh + ":" + (mm < 10 ? "0" : "") + mm + (elev > 0 ? "  ☀ " + Math.round(elev) + "°" : "  ☾");
   if (txt !== lastClock) { lastClock = txt; clock.textContent = txt; }
}
// the engine hands its data list to the scripts only when one of them listens for data: the dashboard, the lights and
// the lidar read it (S.stream()), so listen here
S.on("data", function () {});
S.on("control", function (name, value) { if (name === "brightness") { k = Math.max(0.3, Math.min(2.5, +value || 1)); } });
S.on("step", function (dt) { light(dt); showClock(); });
S.on("resize", function (w, h) { if (comp) { comp.setPixelRatio(S.renderer.getPixelRatio()); comp.setSize(w, h); bloom.resolution.set(Math.max(64, w / 2), Math.max(64, h / 2)); } });
S.on("draw", function () {
  // the shadow map (the whole city round the camera drawn once more, from the sun) redone every other frame: the sun
  // moves a tenth of a degree a minute and the shadow box is fixed on a grid, so only moving cars could show it, by
  // half a frame (invisible); about a sixth of the frame's work saved
  shadowFrame = (shadowFrame + 1) % 2;
  S.renderer.shadowMap.autoUpdate = false; S.renderer.shadowMap.needsUpdate = shadowFrame === 0;
  if (S.sun && S.sun.shadow) { S.sun.shadow.autoUpdate = false; S.sun.shadow.needsUpdate = shadowFrame === 0; }
  if (S.renderer.shadowMap.type !== THREE.PCFSoftShadowMap) {   // soft PCF shadows (the engine's VSM ones wash out at city scale)
    S.renderer.shadowMap.type = THREE.PCFSoftShadowMap; S.renderer.shadowMap.needsUpdate = true;
    if (S.sun && S.sun.shadow.map) { S.sun.shadow.map.dispose(); S.sun.shadow.map = null; }
    S.scene.traverse(function (o) { if (o.material) [].concat(o.material).forEach(function (m) { m.needsUpdate = true; }); });
  }
  fitShadow();
  var c = TESTMODE ? null : composer();
  if (bloom) { var Wb = S.scene.userData.weather, fb = Wb ? (Wb.fog || 0) : 0; bloom.strength = STRENGTH * (1 + 0.7 * fb); bloom.radius = RADIUS + 0.35 * fb; }
  if (c) { c.render(); S.scene.userData.sceneRT = c.readBuffer; } else S.renderer.render(S.scene, S.camera);
  drawFlare();
  return true;
});
S.on("stop", function () { if (clockBox.parentNode) clockBox.parentNode.removeChild(clockBox); if (envTex) envTex.dispose(); });
