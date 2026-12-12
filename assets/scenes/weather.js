// The weather: clear spells, cloudy ones and now and then rain, changing by itself (or set from the Weather control).
// It runs after look.js, which sets the light for the hour; here the clouds and the rain take their share of it:
//  - the sun dims and its shadows soften under cloud, the sky turns grey (more haze in the sky shader), the haze
//    closes in when it rains
//  - rain falls round the camera (streaks that move with the wind)
//  - the streets get wet gradually while it rains: the asphalt darkens and turns glossy, puddles form in the low
//    patches; after the rain they dry over several minutes, the high patches first
// What it decides is in S.scene.userData.weather = {cover, rain, wet} for the sky and the sound.
var THREE = S.THREE;
var W = { cover: 0.25, rain: 0, wet: 0 };
var mode = "auto", lastT = null, patched = 0, scanT = 0, sky = null;
var WET = { value: 0 }, PUD = { value: 0 };
// the reflections of the lights in the wet street: the lamps, signals, glows and tail lights drawn from a camera mirrored
// under the street into a half-size picture, which the wet asphalt shows (stretched toward the viewer, rippled by the
// rain, strongest in the puddles and at a glancing view)
var REFL = { value: null }, MIRVP = { value: new THREE.Matrix4() }, REFON = { value: 0 }, REFT = { value: 0 }, RAINNOW = { value: 0 };
S.scene.userData.weather = W;

// ---- the schedule: spells of 3 to 7 minutes of simulated time, the same for the same moment of the drive
function hash(n) { var x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); }
function spellAt(t) {
  var b = Math.floor(t / 300), r = hash(b), r2 = hash(b + 71.3);
  if (b === 0) return { cover: 0.2, rain: 0 };                        // the drive starts in fair weather
  if (r < 0.42) return { cover: 0.12 + 0.25 * r2, rain: 0 };          // clear, a few clouds
  if (r < 0.70) return { cover: 0.5 + 0.35 * r2, rain: 0 };           // cloudy
  if (r < 0.80) return { cover: 0.85, rain: 0.25 + 0.2 * r2 };        // drizzle
  return { cover: 0.95, rain: 0.55 + 0.45 * r2 };                     // rain
}
function target(t) {
  if (mode === "clear") return { cover: 0.15, rain: 0 };
  if (mode === "cloudy") return { cover: 0.75, rain: 0 };
  if (mode === "rain") return { cover: 0.97, rain: 0.85 };
  if (mode === "drizzle") return { cover: 0.88, rain: 0.3 };
  return spellAt(t);
}
S.on("control", function (name, value) {
  if (name === "weather") mode = String(value || "auto").toLowerCase();
});

// ---- wet streets: the city's asphalt, sidewalks, kerbs, lane paint and stains get a shader addition
var WET_RE = /CityGen_Streets|CityGenside_walks|CityGen_Curb|CityGen_lanes|DecalsStain/i;
var NOISE = [
  "float wHash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }",
  "float wNoise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);",
  "  return mix(mix(wHash(i), wHash(i + vec2(1.0, 0.0)), f.x), mix(wHash(i + vec2(0.0, 1.0)), wHash(i + vec2(1.0, 1.0)), f.x), f.y); }",
  "float wFbm(vec2 p){ float s = 0.0, a = 0.5; for (int k = 0; k < 4; k++) { s += a * wNoise(p); p = p * 2.03 + 3.1; a *= 0.5; } return s; }"
].join("\n");
function patch(m) {
  if (!m || m.userData.wetDone || !(m.isMeshStandardMaterial || m.isMeshPhongMaterial || m.isMeshLambertMaterial)) return;
  var std = !!m.isMeshStandardMaterial;
  m.userData.wetDone = true; m.userData.envBase = m.envMapIntensity == null ? 1 : m.envMapIntensity;
  var prev = m.onBeforeCompile;
  m.onBeforeCompile = function (sh, r) {
    if (prev) prev(sh, r);
    sh.uniforms.uWet = WET; sh.uniforms.uPud = PUD;
    sh.uniforms.uRefl = REFL; sh.uniforms.uMirVP = MIRVP; sh.uniforms.uRefOn = REFON; sh.uniforms.uRefT = REFT; sh.uniforms.uRainNow = RAINNOW;
    sh.vertexShader = sh.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vWetP;\nvarying vec3 vWetN;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\nvWetP = (modelMatrix * vec4(transformed, 1.0)).xyz;\nvWetN = normalize(mat3(modelMatrix) * objectNormal);");
    sh.fragmentShader = sh.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec3 vWetP;\nvarying vec3 vWetN;\nuniform float uWet;\nuniform float uPud;\nuniform sampler2D uRefl;\nuniform mat4 uMirVP;\nuniform float uRefOn;\nuniform float uRefT;\nuniform float uRainNow;\n" + NOISE)
      // how wet this spot is: the low patches (where the noise is high) get wet first and dry last
      .replace("#include <map_fragment>", "#include <map_fragment>\n" +
        "float wN = wFbm(vWetP.xz * 0.16);\n" +
        "float wLoc = clamp(uWet * 1.35 - (1.0 - wN) * 0.45, 0.0, 1.0);\n" +
        "float wUp = smoothstep(0.75, 0.95, vWetN.y);\n" +
        "wLoc *= mix(0.6, 1.0, wUp);\n" +
        "float wPud = smoothstep(0.60, 0.68, wN + 0.06 * wNoise(vWetP.xz * 1.7)) * uPud * wUp;\n" +
        "diffuseColor.rgb *= 1.0 - 0.40 * wLoc - 0.12 * wPud;")
      // water fills the rough texture of the asphalt: glossy, and mirror-like in the puddles
      .replace("#include <roughnessmap_fragment>", "#include <roughnessmap_fragment>\n" + (std ?
        "roughnessFactor = mix(roughnessFactor, roughnessFactor * 0.32 + 0.06, wLoc);\n" +
        "roughnessFactor = mix(roughnessFactor, 0.03, wPud);" : ""))
      .replace("#include <emissivemap_fragment>", "#include <emissivemap_fragment>\n" +
        "if (uRefOn > 0.5 && wLoc + wPud > 0.01) {\n" +
        "  vec4 rc = uMirVP * vec4(vWetP, 1.0);\n" +
        "  vec2 ruv = rc.xy / rc.w * 0.5 + 0.5;\n" +
        "  ruv += (vec2(wNoise(vWetP.xz * 7.0 + uRefT * 3.0), wNoise(vWetP.zx * 7.0 - uRefT * 2.6)) - 0.5) * 0.008 * uRainNow;\n" +
        "  float spr = mix(0.028, 0.007, wPud);\n" +
        "  vec3 rr = vec3(0.0);\n" +
        "  for (int k = -3; k <= 3; k++) { float w = 1.0 - abs(float(k)) / 4.0; rr += texture2D(uRefl, ruv + vec2(0.0, float(k) * spr * 0.33)).rgb * w; }\n" +
        "  rr *= 0.25;\n" +
        "  vec3 vdir = normalize(vViewPosition);\n" +
        "  float fres = 0.04 + 0.96 * pow(1.0 - clamp(dot(normal, vdir), 0.0, 1.0), 5.0);\n" +
        "  totalEmissiveRadiance += rr * (0.3 * wLoc + 1.0 * wPud) * mix(0.35, 1.0, fres) * wUp;\n" +
        "}");
  };
  var key = m.customProgramCacheKey ? m.customProgramCacheKey.bind(m) : function () { return ""; };
  m.customProgramCacheKey = function () { return key() + "|wet2"; };
  m.needsUpdate = true; patched++;
}
var wetMats = [];
function scan() {
  S.root.traverse(function (o) {
    if (!o.isMesh || !o.material || o.userData.mine) return;
    [].concat(o.material).forEach(function (m) {
      if (m && !m.userData.wetDone && WET_RE.test(m.name || "")) { patch(m); wetMats.push(m); }
    });
  });
}

// ---- rain: streaks round whichever camera is drawing (three's cameraPosition), kept still in the world and wrapped
// round as the camera moves; each streak is a thin quad a couple of pixels wide, facing the camera
var N = 16000, BOX = 60, HGT = 34, rain = null;
function makeRain() {
  var seed = new Float32Array(N * 4 * 4), corner = new Float32Array(N * 4 * 2), idx = new Uint32Array(N * 6);
  for (var i = 0; i < N; i++) {
    var a = Math.random(), b = Math.random(), c = Math.random(), d = Math.random();
    for (var e = 0; e < 4; e++) { var k = i * 4 + e; seed.set([a, b, c, d], k * 4); corner.set([e >> 1, (e & 1) ? 1 : -1], k * 2); }
    idx.set([i * 4, i * 4 + 1, i * 4 + 2, i * 4 + 2, i * 4 + 1, i * 4 + 3], i * 6);
  }
  var g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(new Float32Array(N * 4 * 3), 3));
  g.setAttribute("aSeed", new THREE.BufferAttribute(seed, 4));
  g.setAttribute("aCorner", new THREE.BufferAttribute(corner, 2));
  g.setIndex(new THREE.BufferAttribute(idx, 1));
  var mat = new THREE.ShaderMaterial({
    uniforms: { uTime: { value: 0 }, uRain: { value: 0 }, uWind: { value: new THREE.Vector2(1.2, 0.5) },
                uCol: { value: new THREE.Color(0.7, 0.74, 0.8) }, uRes: { value: new THREE.Vector2(1600, 900) } },
    vertexShader: [
      "attribute vec4 aSeed; attribute vec2 aCorner; uniform float uTime; uniform float uRain; uniform vec2 uWind; uniform vec2 uRes;",
      "varying float vA; varying float vX;",
      "void main(){",
      "  float B = " + BOX.toFixed(1) + ", H = " + HGT.toFixed(1) + ", sp = 8.0 + 2.5 * aSeed.w;",
      "  vec3 base = vec3(aSeed.x * B, aSeed.y * H, aSeed.z * B);",
      "  vec3 vel = vec3(uWind.x, -sp, uWind.y);",
      "  vec3 p = base + vel * uTime;",
      "  p.xz = cameraPosition.xz + mod(p.xz - cameraPosition.xz + 0.5 * B, B) - 0.5 * B;",
      "  p.y = cameraPosition.y + mod(p.y - cameraPosition.y + 0.5 * H, H) - 0.5 * H;",
      "  vec3 q = p - vel * 0.06;                                    // the streak's tail: where the drop was a moment ago",
      "  float on = step(aSeed.w, uRain);                            // fewer drops in a drizzle",
      "  float d = length(p - cameraPosition);",
      "  vA = on * smoothstep(0.4, 2.0, d) * (1.0 - smoothstep(16.0, 30.0, d));",
      "  vec4 c0 = projectionMatrix * viewMatrix * vec4(p, 1.0), c1 = projectionMatrix * viewMatrix * vec4(q, 1.0);",
      "  if (c0.w < 0.05 || c1.w < 0.05 || vA < 0.001) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); vA = 0.0; return; }",
      "  vec2 s0 = c0.xy / c0.w * uRes, s1 = c1.xy / c1.w * uRes, dir = s1 - s0;",
      "  vec2 nrm = length(dir) > 1e-4 ? normalize(vec2(-dir.y, dir.x)) : vec2(1.0, 0.0);",
      "  float wpx = clamp(18.0 / d, 0.9, 3.0);                      // wider close by",
      "  vec4 c = aCorner.x > 0.5 ? c1 : c0;",
      "  c.xy += nrm * aCorner.y * wpx / uRes * c.w;",
      "  vX = aCorner.y;",
      "  gl_Position = c;",
      "}"].join("\n"),
    fragmentShader: "uniform vec3 uCol; varying float vA; varying float vX; void main(){ if (vA < 0.01) discard; float e = 1.0 - abs(vX); gl_FragColor = vec4(uCol, 0.55 * vA * (0.4 + 0.6 * e)); }",
    transparent: true, depthWrite: false, fog: false
  });
  rain = new THREE.Mesh(g, mat); rain.frustumCulled = false; rain.renderOrder = 7; rain.userData.mine = true;
  rain.visible = false; S.scene.add(rain);
}
makeRain();

function findSky() { if (sky) return sky; S.scene.traverse(function (o) { if (!sky && o.material && o.material.uniforms && o.material.uniforms.sunPosition && o.material.uniforms.turbidity) sky = o; }); return sky; }
var grey = new THREE.Color(), fogRain = new THREE.Color("#7d858e"), fogRainN = new THREE.Color("#10141b"), camP = new THREE.Vector3();
var fogNear0 = null, fogFar0 = null, clock = 0;
var mirCam = new THREE.PerspectiveCamera(); mirCam.matrixAutoUpdate = false; mirCam.matrixWorldAutoUpdate = false; mirCam.layers.set(5);
var mirRT = null, RM = new THREE.Matrix4(), FLIPX = new THREE.Matrix4().makeScale(-1, 1, 1), upW = new THREE.Vector3(), o0 = new THREE.Vector3(), clr = new THREE.Color();
var layT = 0;
function markLights() {           // what shines: glows, halos, flares (drawn added) and sprites
  S.scene.traverse(function (o) {
    if (o === rain || o.name === "clouds" || !o.material) return;
    var m = Array.isArray(o.material) ? o.material[0] : o.material;
    if (m && (m.blending === THREE.AdditiveBlending || o.isSprite || o.isPoints)) o.layers.enable(5);
  });
}
function mirror() {
  var r = S.renderer, cv = r.domElement, w = Math.max(64, (cv.width || 1600) >> 1), h = Math.max(64, (cv.height || 900) >> 1);
  if (!mirRT) { mirRT = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType }); REFL.value = mirRT.texture; }
  if (mirRT.width !== w || mirRT.height !== h) mirRT.setSize(w, h);
  // the street's plane: the city's z = 0, in the world
  S.root.updateMatrixWorld(); o0.set(0, 0, 0).applyMatrix4(S.root.matrixWorld);
  upW.set(0, 0, 1).transformDirection(S.root.matrixWorld);
  var n = upW, d = -n.dot(o0);
  RM.set(1 - 2 * n.x * n.x, -2 * n.x * n.y, -2 * n.x * n.z, -2 * d * n.x,
         -2 * n.y * n.x, 1 - 2 * n.y * n.y, -2 * n.y * n.z, -2 * d * n.y,
         -2 * n.z * n.x, -2 * n.z * n.y, 1 - 2 * n.z * n.z, -2 * d * n.z,
         0, 0, 0, 1);
  S.camera.updateMatrixWorld();
  mirCam.matrixWorld.multiplyMatrices(RM, S.camera.matrixWorld);
  mirCam.matrixWorldInverse.copy(mirCam.matrixWorld).invert();
  mirCam.projectionMatrix.multiplyMatrices(FLIPX, S.camera.projectionMatrix);   // (mirrored back, so faces keep their side)
  mirCam.projectionMatrixInverse.copy(mirCam.projectionMatrix).invert();
  MIRVP.value.multiplyMatrices(mirCam.projectionMatrix, mirCam.matrixWorldInverse);
  var prevT = r.getRenderTarget(), prevAuto = r.shadowMap.autoUpdate, prevA = r.getClearAlpha(); r.getClearColor(clr);
  r.shadowMap.autoUpdate = false;
  var vis = rain.visible; rain.visible = false;
  r.setRenderTarget(mirRT); r.setClearColor(0x000000, 1); r.clear();
  r.render(S.scene, mirCam);
  r.setRenderTarget(prevT); r.setClearColor(clr, prevA); r.shadowMap.autoUpdate = prevAuto; rain.visible = vis;
}
var hud = null;
function showHud() {
  if (!S.el) return;
  if (!hud) { hud = document.createElement("div"); hud.style.cssText = "position:absolute;top:48px;left:50%;transform:translateX(-50%);z-index:4;pointer-events:none;padding:2px 10px;border-radius:8px;background:rgba(10,14,22,.55);color:#dfe5ee;font:12px Inter,system-ui,sans-serif"; S.el.appendChild(hud); }
  var kind = W.rain > 0.5 ? "Rain" : W.rain > 0.08 ? "Drizzle" : W.cover > 0.6 ? "Cloudy" : W.cover > 0.35 ? "Some clouds" : "Clear";
  var txt = kind + (mode !== "auto" ? " (set)" : "");
  if (W.wet > 0.02) txt += " · streets " + Math.round(W.wet * 100) + "% wet";
  if (!wetMats.length && clock > 60) txt += " · street surfaces not found";
  if (hud.textContent !== txt) hud.textContent = txt;
}

S.on("step", function (dt) {
  dt = Math.min(0.2, dt || 0.016);
  clock += dt;
  var t = +S.time() || 0;
  // the weather eases toward the spell's (about a minute to change), the rain a little faster
  var T = target(t), sdt = lastT == null ? dt : Math.max(0, Math.min(1, t - lastT)); lastT = t;
  if (sdt < 1e-6 && mode !== "auto") sdt = dt;                       // paused: a weather set by hand still comes in
  W.cover += (T.cover - W.cover) * Math.min(1, sdt / 50);
  W.rain += (T.rain - W.rain) * Math.min(1, sdt / (T.rain > W.rain ? 35 : 25));
  // the streets: wet in about 1-2 minutes of rain (faster when it pours); dry in some 6-10 minutes after it stops
  // (faster in the sun)
  var dayF = S.scene.userData.dayF == null ? 1 : S.scene.userData.dayF;
  if (W.rain > 0.05) W.wet = Math.min(1, W.wet + sdt * W.rain / 70);
  else W.wet = Math.max(0, W.wet - sdt / (600 - 240 * dayF * (1 - W.cover)));
  // the puddles: they fill once the street is soaked and are the last to go
  var pT = Math.max(0, Math.min(1, (W.wet - 0.5) / 0.4));
  PUD.value += (pT - PUD.value) * Math.min(1, sdt / (pT > PUD.value ? 30 : 90));
  WET.value = W.wet;

  // the streets' materials (the city's pieces are copied in over the first minutes: look again now and then)
  scanT -= dt; if (scanT <= 0) { scanT = 4; scan(); }
  for (var i = 0; i < wetMats.length; i++) { var m = wetMats[i]; m.envMapIntensity = m.userData.envBase * (1 + 2.2 * W.wet); }

  // the light under the clouds: the sun dims and its shadows soften; the sky's light greys
  var c = W.cover, oc = Math.max(0, (c - 0.35) / 0.65);              // overcast part
  if (S.sun) {
    S.sun.intensity *= 1 - 0.8 * oc * oc - 0.1 * W.rain;
    if (S.sun.shadow && "intensity" in S.sun.shadow) S.sun.shadow.intensity = 1 - 0.75 * oc;
  }
  if (S.hemi) { grey.setRGB(0.62, 0.65, 0.7).multiplyScalar(0.25 + 0.75 * dayF); S.hemi.color.lerp(grey, 0.7 * oc); S.hemi.intensity *= 1 + 0.5 * oc * dayF; }
  var sk = findSky();
  if (sk) {
    var u = sk.material.uniforms;
    if (!sk.userData.base) sk.userData.base = { tu: u.turbidity.value, ra: u.rayleigh ? u.rayleigh.value : 1, mi: u.mieCoefficient ? u.mieCoefficient.value : 0.005 };
    var B0 = sk.userData.base;
    u.turbidity.value = B0.tu + (20 - B0.tu) * oc;
    if (u.rayleigh) u.rayleigh.value = B0.ra * (1 - 0.75 * oc);
    if (u.mieCoefficient) u.mieCoefficient.value = B0.mi + (0.04 - B0.mi) * oc;
  }
  // the haze closes in under rain
  var f = S.scene.fog;
  if (f) {
    if (fogNear0 == null) { fogNear0 = f.near || 250; fogFar0 = f.far || 1400; }
    f.near = fogNear0 * (1 - 0.7 * W.rain); f.far = fogFar0 * (1 - 0.55 * W.rain - 0.15 * oc);
    grey.copy(fogRainN).lerp(fogRain, dayF); f.color.lerp(grey, Math.min(1, 0.85 * oc));
  }
  // the reflections in the wet street
  RAINNOW.value = W.rain; REFT.value = clock;
  layT -= dt; if (layT <= 0) { layT = 3; markLights(); }
  if (W.wet > 0.02) { try { mirror(); REFON.value = 1; } catch (e) { REFON.value = 0; } } else REFON.value = 0;
  showHud();
  // the rain itself
  if (rain) {
    rain.visible = W.rain > 0.01;
    var mu = rain.material.uniforms;
    var cv = S.renderer.domElement; mu.uRes.value.set((cv.width || 1600) / 2, (cv.height || 900) / 2);
    mu.uTime.value = clock; mu.uRain.value = W.rain;
    mu.uCol.value.setRGB(0.55, 0.58, 0.63).multiplyScalar(0.35 + 0.65 * dayF);
  }
});
S.on("stop", function () {
  if (hud && hud.parentNode) hud.parentNode.removeChild(hud);
  if (mirRT) mirRT.dispose();
  if (rain) { S.scene.remove(rain); rain.geometry.dispose(); rain.material.dispose(); }
  wetMats.forEach(function (m) { WET.value = 0; PUD.value = 0; m.envMapIntensity = m.userData.envBase; });
});
