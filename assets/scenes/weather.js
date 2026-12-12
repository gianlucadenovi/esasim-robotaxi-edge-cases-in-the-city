// The weather: clear spells, cloudy ones and now and then rain, changing by itself (or set from the Weather control).
// It runs after look.js, which sets the light for the hour; here the clouds and the rain take their share of it:
//  - the sun dims and its shadows soften under cloud, the sky turns grey (more haze in the sky shader), the haze
//    closes in when it rains
//  - rain falls round the camera (streaks that move with the wind)
//  - the streets get wet gradually while it rains: the asphalt darkens and turns glossy, puddles form in the low
//    patches; after the rain they dry over several minutes, the high patches first
// What it decides is in S.scene.userData.weather = {cover, rain, wet} for the sky and the sound.
var THREE = S.THREE;
// the view draws with a logarithmic depth buffer (a city kilometres deep): a shader of ours must write its depth the
// same way, or it is hidden behind everything (or shows through)
function logDepth(m) {
  m.vertexShader = "#include <common>\n#include <logdepthbuf_pars_vertex>\n" + m.vertexShader.replace(/\}\s*$/, "\n#include <logdepthbuf_vertex>\n}");
  m.fragmentShader = "#include <logdepthbuf_pars_fragment>\n" + m.fragmentShader.replace(/void main\(\)\s*\{/, "void main(){\n  #include <logdepthbuf_fragment>\n");
  return m;
}
var W = { cover: 0.25, rain: 0, wet: 0, fog: 0 };
var fogMist = new THREE.Color("#cdd0d4"), fogMistN = new THREE.Color("#55493c");
var mode = "auto", lastT = null, patched = 0, scanT = 0, sky = null;
var WET = { value: 0 }, PUD = { value: 0 };
// the reflections of the lights in the wet street: the lamps, signals, glows and tail lights drawn from a camera mirrored
// under the street into a half-size picture, which the wet asphalt shows (stretched toward the viewer, rippled by the
// rain, strongest in the puddles and at a glancing view)
var REFL = { value: null }, MIRVP = { value: new THREE.Matrix4() }, REFON = { value: 0 }, REFT = { value: 0 }, RAINNOW = { value: 0 }, SKYREF = { value: new THREE.Color() };
var SSR = { value: null }, SSRON = { value: 0 }, PROJ = { value: new THREE.Matrix4() };
S.scene.userData.weather = W;

// ---- the schedule: spells of 3 to 7 minutes of simulated time, the same for the same moment of the drive
function hash(n) { var x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); }
function spellAt(t) {
  var b = Math.floor(t / 300), r = hash(b), r2 = hash(b + 71.3);
  if (b === 0) return { cover: 0.2, rain: 0, fog: 0 };                // the drive starts in fair weather
  // fog is likelier in the early morning (the night's cold air over the rivers): then some of the clear spells are foggy
  var hr = S.scene.userData.hourNow ? S.scene.userData.hourNow() : 12, morning = hr >= 4 && hr < 10;
  if (morning && r >= 0.30 && r < 0.42) return { cover: 0.9, rain: 0, fog: 0.65 + 0.35 * r2 };
  if (r < 0.42) return { cover: 0.12 + 0.25 * r2, rain: 0, fog: 0 };  // clear, a few clouds
  if (r < 0.64) return { cover: 0.5 + 0.35 * r2, rain: 0, fog: 0 };   // cloudy
  if (r < 0.72) return { cover: 0.9, rain: 0, fog: 0.6 + 0.4 * r2 };  // fog
  if (r < 0.82) return { cover: 0.85, rain: 0.25 + 0.2 * r2, fog: 0.15 }; // drizzle (a little mist with it)
  return { cover: 0.95, rain: 0.55 + 0.45 * r2, fog: 0 };             // rain
}
function target(t) {
  if (mode === "clear") return { cover: 0.15, rain: 0, fog: 0 };
  if (mode === "cloudy") return { cover: 0.75, rain: 0, fog: 0 };
  if (mode === "rain") return { cover: 0.97, rain: 0.85, fog: 0 };
  if (mode === "drizzle") return { cover: 0.88, rain: 0.3, fog: 0.15 };
  if (mode === "fog") return { cover: 0.92, rain: 0, fog: 1 };
  return spellAt(t);
}
S.on("control", function (name, value) {
  if (name === "weather") mode = String(value || "auto").toLowerCase();
});

// ---- wet streets: the city's asphalt, sidewalks, kerbs, lane paint and stains get a shader addition
var WET_RE = /CityGen_Streets|side_?walk|CityGen_Curb|CityGen_lanes|DecalsStain|simple_concrete|concrete|marble_tiles|pavement|paving|plaza/i;
var NOISE = [
  "float wHash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }",
  "float wNoise(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);",
  "  return mix(mix(wHash(i), wHash(i + vec2(1.0, 0.0)), f.x), mix(wHash(i + vec2(0.0, 1.0)), wHash(i + vec2(1.0, 1.0)), f.x), f.y); }",
  "float wFbm(vec2 p){ float s = 0.0, a = 0.5; for (int k = 0; k < 4; k++) { s += a * wNoise(p); p = p * 2.03 + 3.1; a *= 0.5; } return s; }"
].join("\n");
function patch(m) {
  if (!m || m.userData.wetDone || !(m.isMeshStandardMaterial || m.isMeshPhongMaterial || m.isMeshLambertMaterial)) return;
  var std = !!m.isMeshStandardMaterial, decal = /decal|stain/i.test(m.name || "");
  m.userData.wetDone = true; m.userData.envBase = m.envMapIntensity == null ? 1 : m.envMapIntensity;
  var prev = m.onBeforeCompile;
  m.onBeforeCompile = function (sh, r) {
    if (prev) prev(sh, r);
    compiled++;
    sh.uniforms.uWet = WET; sh.uniforms.uPud = PUD;
    sh.uniforms.uRefl = REFL; sh.uniforms.uMirVP = MIRVP; sh.uniforms.uRefOn = REFON; sh.uniforms.uRefT = REFT; sh.uniforms.uRainNow = RAINNOW; sh.uniforms.uSkyRef = SKYREF; sh.uniforms.uSSR = SSR; sh.uniforms.uSSROn = SSRON; sh.uniforms.uProj = PROJ;
    sh.vertexShader = sh.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 vWetP;\nvarying vec3 vWetN;")
      .replace("#include <begin_vertex>", "#include <begin_vertex>\nvWetP = (modelMatrix * vec4(transformed, 1.0)).xyz;\nvWetN = normalize(mat3(modelMatrix) * objectNormal);");
    sh.fragmentShader = sh.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec3 vWetP;\nvarying vec3 vWetN;\nuniform float uWet;\nuniform float uPud;\nuniform sampler2D uRefl;\nuniform mat4 uMirVP;\nuniform float uRefOn;\nuniform float uRefT;\nuniform float uRainNow;\nuniform vec3 uSkyRef;\nuniform sampler2D uSSR;\nuniform float uSSROn;\nuniform mat4 uProj;\n" + NOISE)
      // how wet this spot is: the low patches (where the noise is high) get wet first and dry last; damp asphalt only
      // darkens and turns a little glossy
      .replace("#include <map_fragment>", "#include <map_fragment>\n" +
        "float wN = wFbm(vWetP.xz * 0.16);\n" +
        "float wLoc = clamp(uWet * 1.35 - (1.0 - wN) * 0.45, 0.0, 1.0);\n" +
        "float wUp = smoothstep(0.75, 0.95, vWetN.y);\n" +
        "wLoc *= mix(0.6, 1.0, wUp);\n" +
        "float wA = diffuseColor.a;\n" +
        "diffuseColor.rgb *= 1.0 - 0.38 * wLoc;\n" + (std ? "" : "float wPud = 0.0;\n"))
      // the puddles: where the model itself has them. The street's own roughness map is smooth there (the city was
      // made to look wet, with its puddles drawn in it); a puddle decal is its own shape (its alpha). Only there the
      // water is a mirror; elsewhere a damp sheen.
      .replace("#include <roughnessmap_fragment>", "#include <roughnessmap_fragment>\n" + (std ?
        "float wSpot = 1.0 - smoothstep(0.28, 0.55, roughnessFactor);\n" +
        (decal ? "wSpot = max(wSpot, wA);\n" : "") +
        "float wPud = wSpot * uPud * wUp;\n" +
        "roughnessFactor = mix(roughnessFactor, roughnessFactor * 0.55 + 0.08, wLoc);\n" +
        "roughnessFactor = mix(roughnessFactor, 0.03, wPud);\n" +
        "diffuseColor.rgb *= 1.0 - 0.3 * wPud;" : ""))
      .replace("#include <emissivemap_fragment>", "#include <emissivemap_fragment>\n" +
        "if (uRefOn > 0.5 && wLoc + wPud > 0.01) {\n" +
        "  vec4 rc = uMirVP * vec4(vWetP, 1.0);\n" +
        "  vec2 ruv = rc.xy / rc.w * 0.5 + 0.5;\n" +
        "  ruv += (vec2(wNoise(vWetP.xz * 7.0 + uRefT * 3.0), wNoise(vWetP.zx * 7.0 - uRefT * 2.6)) - 0.5) * 0.008 * uRainNow;\n" +
        "  float spr = mix(0.016, 0.003, wPud) * (1.0 + uRainNow);\n" +
        "  vec3 rr = vec3(0.0);\n" +
        "  for (int k = -3; k <= 3; k++) { float w = 1.0 - abs(float(k)) / 4.0; rr += texture2D(uRefl, ruv + vec2(0.0, float(k) * spr * 0.33)).rgb * w; }\n" +
        "  rr *= 0.25;\n" +
        "  vec3 vdir = normalize(vViewPosition);\n" +
        "  float fres = 0.04 + 0.96 * pow(1.0 - clamp(dot(normal, vdir), 0.0, 1.0), 5.0);\n" +
        "  totalEmissiveRadiance += rr * (0.22 * wLoc + 1.0 * wPud) * (0.08 + 0.92 * fres) * wUp;\n" +
        "}\n" +
        "");
  };
  var key = m.customProgramCacheKey ? m.customProgramCacheKey.bind(m) : function () { return ""; };
  m.customProgramCacheKey = function () { return key() + "|wet7" + (decal ? "d" : ""); };
  m.needsUpdate = true; patched++;
}
var wetMats = [];
// and whatever the ground under the robotaxi is made of, by its name or not: rays straight down round the car; a
// surface facing up, near the street's level, that is not a car, gets wet too
var probeT = 5, ray = new THREE.Raycaster(), pv = new THREE.Vector3(), dn = new THREE.Vector3(), nW = new THREE.Vector3();
function probe() {
  var carO = S.root.getObjectByName("car"); if (!carO) return;
  var targets = []; S.root.children.forEach(function (c) { if (c !== carO && !c.userData.mine && c.name !== "npc_copy" && !/^npc_/.test(c.name || "")) targets.push(c); });
  carO.getWorldPosition(pv);
  dn.set(0, 0, -1).transformDirection(S.root.matrixWorld);
  for (var i = -3; i <= 3; i++) for (var j = -3; j <= 3; j++) {      // (out to 12 m: the sidewalks on both sides too)
    var o = new THREE.Vector3(i * 4, j * 4, 6).applyMatrix4(S.root.matrixWorld).sub(new THREE.Vector3(0, 0, 0).applyMatrix4(S.root.matrixWorld)).add(pv);
    ray.set(o, dn); ray.far = 12;
    var hits = ray.intersectObjects(targets, true);
    for (var k = 0; k < hits.length && k < 3; k++) {
      var h = hits[k], ob = h.object; if (!ob.isMesh || !h.face) continue;
      nW.copy(h.face.normal).transformDirection(ob.matrixWorld);
      if (nW.dot(dn) > -0.8) continue;                                // not facing up
      var m = Array.isArray(ob.material) ? ob.material[h.face.materialIndex || 0] : ob.material;
      if (m && !m.userData.wetDone && !/glass|leaf|foliage|tree/i.test(m.name || "")) { patch(m); if (m.userData.wetDone) wetMats.push(m); }
      break;
    }
  }
}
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
var N = 26000, BOX = 60, HGT = 34, rain = null, rainDrawn = 0, compiled = 0;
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
                uCol: { value: new THREE.Color(0.7, 0.74, 0.8) }, uRes: { value: new THREE.Vector2(1600, 900) },
                uCarInv: { value: new THREE.Matrix4().makeTranslation(0, -1e5, 0) } },
    vertexShader: [
      "attribute vec4 aSeed; attribute vec2 aCorner; uniform float uTime; uniform float uRain; uniform vec2 uWind; uniform vec2 uRes; uniform mat4 uCarInv;",
      "varying float vA; varying float vX;",
      "void main(){",
      "  float B = " + BOX.toFixed(1) + ", H = " + HGT.toFixed(1) + ", sp = 12.0 + 4.0 * aSeed.w;",
      "  vec3 base = vec3(aSeed.x * B, aSeed.y * H, aSeed.z * B);",
      "  vec3 vel = vec3(uWind.x, -sp, uWind.y);",
      "  vec3 p = base + vel * uTime;",
      "  p.xz = cameraPosition.xz + mod(p.xz - cameraPosition.xz + 0.5 * B, B) - 0.5 * B;",
      "  p.y = cameraPosition.y + mod(p.y - cameraPosition.y + 0.5 * H, H) - 0.5 * H;",
      "  vec3 q = p - vel * 0.06;                                    // the streak's tail: where the drop was a moment ago",
      "  float on = step(aSeed.w, uRain);                            // fewer drops in a drizzle",
      // none inside the robotaxi (its box in its own frame: z up, x across, y along)
      "  vec3 lp = (uCarInv * vec4(p, 1.0)).xyz, lq = (uCarInv * vec4(q, 1.0)).xyz;",
      "  if ((abs(lp.x) < 1.0 && abs(lp.y) < 2.45 && lp.z > -0.2 && lp.z < 1.75) || (abs(lq.x) < 1.0 && abs(lq.y) < 2.45 && lq.z > -0.2 && lq.z < 1.75)) on = 0.0;",
      "  float d = length(p - cameraPosition);",
      "  vA = on * smoothstep(0.4, 2.0, d) * (1.0 - smoothstep(16.0, 30.0, d));",
      "  vec4 c0 = projectionMatrix * viewMatrix * vec4(p, 1.0), c1 = projectionMatrix * viewMatrix * vec4(q, 1.0);",
      "  if (c0.w < 0.05 || c1.w < 0.05 || vA < 0.001) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); vA = 0.0; return; }",
      "  vec2 s0 = c0.xy / c0.w * uRes, s1 = c1.xy / c1.w * uRes, dir = s1 - s0;",
      "  vec2 nrm = length(dir) > 1e-4 ? normalize(vec2(-dir.y, dir.x)) : vec2(1.0, 0.0);",
      "  float wpx = clamp(7.0 / d, 0.45, 1.2);                      // a little wider close by",
      "  vec4 c = aCorner.x > 0.5 ? c1 : c0;",
      "  c.xy += nrm * aCorner.y * wpx / uRes * c.w;",
      "  vX = aCorner.y;",
      "  gl_Position = c;",
      "}"].join("\n"),
    fragmentShader: "uniform vec3 uCol; varying float vA; varying float vX; void main(){ if (vA < 0.01) discard; float e = 1.0 - abs(vX); gl_FragColor = vec4(uCol, 0.14 * vA * (0.4 + 0.6 * e)); }",
    transparent: true, depthWrite: false, fog: false, side: THREE.DoubleSide   // (the quads all wind one way: seen from the back)
  });
  logDepth(mat);
  rain = new THREE.Mesh(g, mat); rain.frustumCulled = false; rain.renderOrder = 7; rain.userData.mine = true;
  rain.visible = false; S.root.add(rain);                          // (under the city's root: its shader works in the world)
  rain.onBeforeRender = function () { rainDrawn++; };
}
makeRain();

function findSky() { if (sky) return sky; S.scene.traverse(function (o) { if (!sky && o.material && o.material.uniforms && o.material.uniforms.sunPosition && o.material.uniforms.turbidity) sky = o; }); return sky; }
var grey = new THREE.Color(), fogRain = new THREE.Color("#c2c8ce"), fogRainN = new THREE.Color("#10141b"), camP = new THREE.Vector3();
var fogNear0 = null, fogFar0 = null, clock = 0;
// the whole scene above the street, seen from a camera mirrored under it (cars, buildings, trees, the sky, the lamps):
// the reflection in the water, exact; the street itself and what is under it are clipped away
var mirCam = new THREE.PerspectiveCamera(); mirCam.matrixAutoUpdate = false; mirCam.matrixWorldAutoUpdate = false; mirCam.layers.set(0);
var clipPl = new THREE.Plane(), mirP = new THREE.PerspectiveCamera(), mirFrame = 0;
var mirRT = null, mirI = 0, RM = new THREE.Matrix4(), FLIPX = new THREE.Matrix4().makeScale(-1, 1, 1), upW = new THREE.Vector3(), o0 = new THREE.Vector3(), clr = new THREE.Color();
var layT = 0;
function markLights() {           // what shines: glows, halos, flares (drawn added) and sprites
  S.scene.traverse(function (o) {
    if (o === rain || o.name === "clouds" || !o.material) return;
    var m = Array.isArray(o.material) ? o.material[0] : o.material;
    if (m && (m.blending === THREE.AdditiveBlending || o.isSprite || o.isPoints)) o.layers.enable(5);
  });
}
function mirror() {
  var r = S.renderer, cv = r.domElement, w = Math.max(64, (cv.width || 1600) >> 1), h = Math.max(64, (cv.height || 900) >> 1);   // (half size: the water blurs it anyway)
  // two pictures in turn: the water samples the last one while the next is drawn (the wet sidewalks are in the picture
  // too, and a picture cannot be read while it is drawn)
  if (!mirRT) { mirRT = [new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType }), new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType })]; mirI = 0; }
  if (mirRT[0].width !== w || mirRT[0].height !== h) { mirRT[0].setSize(w, h); mirRT[1].setSize(w, h); }
  var target = mirRT[mirI], shown = mirRT[1 - mirI];
  REFL.value = shown.texture;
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
  var cm = S.camera; mirP.fov = cm.fov || 50; mirP.aspect = cm.aspect || 1.6; mirP.near = cm.near || 0.1; mirP.far = Math.min(cm.far || 6000, 100);
  mirP.updateProjectionMatrix();
  mirCam.projectionMatrix.multiplyMatrices(FLIPX, cm.isPerspectiveCamera ? mirP.projectionMatrix : cm.projectionMatrix);   // (mirrored back, so faces keep their side)
  mirCam.projectionMatrixInverse.copy(mirCam.projectionMatrix).invert();
  MIRVP.value.multiplyMatrices(mirCam.projectionMatrix, mirCam.matrixWorldInverse);
  var prevT = r.getRenderTarget(), prevAuto = r.shadowMap.autoUpdate, prevA = r.getClearAlpha(); r.getClearColor(clr);
  r.shadowMap.autoUpdate = false;
  var vis = rain.visible; rain.visible = false;
  clipPl.normal.copy(n); clipPl.constant = -n.dot(o0) - 0.05;
  var prevClip = r.clippingPlanes; r.clippingPlanes = [clipPl];
  try {
    r.setRenderTarget(target); r.setClearColor(0x000000, 1); r.clear();
    REFON.value = 0;                                // (no water reflections inside the reflection: they fed on
    r.render(S.scene, mirCam);                      //  themselves and the picture glowed brighter every frame)
    REFON.value = 1;
    REFL.value = target.texture; mirI = 1 - mirI;   // (the new one is read by the frame now drawn)
  } finally {
    r.clippingPlanes = prevClip || [];
    r.setRenderTarget(prevT); r.setClearColor(clr, prevA); r.shadowMap.autoUpdate = prevAuto; rain.visible = vis;
  }
}
var hud = null;
function showHud() {
  if (!S.el) return;
  if (!hud) { hud = document.createElement("div"); hud.style.cssText = "position:absolute;top:48px;left:50%;transform:translateX(-50%);z-index:4;pointer-events:none;padding:2px 10px;border-radius:8px;background:rgba(10,14,22,.55);color:#dfe5ee;font:12px Inter,system-ui,sans-serif"; S.el.appendChild(hud); }
  var kind = W.rain > 0.5 ? "Rain" : W.rain > 0.08 ? "Drizzle" : W.fog > 0.6 ? "Fog" : W.fog > 0.25 ? "Mist" : W.cover > 0.6 ? "Cloudy" : W.cover > 0.35 ? "Some clouds" : "Clear";
  var txt = kind + (mode !== "auto" ? " (set)" : "");
  if (W.wet > 0.02) txt += " · streets " + Math.round(W.wet * 100) + "% wet";
  if (!wetMats.length && clock > 60) txt += " · street surfaces not found";
  if (W.rain > 0.05 || W.wet > 0.02) txt += "  [" + wetMats.length + " surfaces, " + compiled + " shaders" + (W.rain > 0.05 ? ", rain " + (rainDrawn > 0 ? "drawn" : "not drawn") : "") + "]";
  rainDrawn = 0;
  if (hud.textContent !== txt) hud.textContent = txt;
}

S.on("step", function (dt) {
  dt = Math.min(0.2, dt || 0.016);
  clock += dt;
  var t = +S.time() || 0;
  // the weather eases toward the spell's (about a minute to change), the rain a little faster
  var T = target(t), sdt = lastT == null ? dt : Math.max(0, Math.min(1, t - lastT)); lastT = t;
  if (sdt < 1e-6 && mode !== "auto") sdt = dt;                       // paused: a weather set by hand still comes in
  // (a weather chosen by hand comes in within some 15 s, the clouds first, then the rain or the fog; the schedule's own
  // changes take a few minutes, as real weather does)
  var hand = mode !== "auto", kT = hand ? 0.12 : 1;
  W.cover += (T.cover - W.cover) * Math.min(1, sdt / (50 * kT));
  W.rain += (T.rain - W.rain) * Math.min(1, sdt / ((T.rain > W.rain ? 35 : 25) * kT));
  W.fog += ((T.fog || 0) - W.fog) * Math.min(1, sdt / ((T.fog > W.fog ? 45 : 60) * kT));   // fog rolls in in under a minute, lifts a little slower
  // the streets: wet in about 1-2 minutes of rain (faster when it pours); dry in some 6-10 minutes after it stops
  // (faster in the sun)
  var dayF = S.scene.userData.dayF == null ? 1 : S.scene.userData.dayF;
  if (W.rain > 0.05) W.wet = Math.min(1, W.wet + sdt * (0.3 + W.rain) / 30);
  else if (W.fog > 0.5 && W.wet < 0.15 * W.fog) W.wet = Math.min(0.15 * W.fog, W.wet + sdt / 400);   // fog leaves the streets damp
  else W.wet = Math.max(0, W.wet - sdt / (240 - 120 * dayF * (1 - W.cover)));   // dry in some 2-4 minutes (faster in the sun): dry patches first, then the puddles go
  // the puddles: they fill once the street is soaked and are the last to go
  var pT = Math.max(0, Math.min(1, (W.wet - 0.35) / 0.4));
  PUD.value += (pT - PUD.value) * Math.min(1, sdt / (pT > PUD.value ? 30 : 45));
  WET.value = W.wet;

  // the streets' materials (the city's pieces are copied in over the first minutes: look again now and then)
  scanT -= dt; if (scanT <= 0) { scanT = 4; scan(); }
  probeT -= dt; if (probeT <= 0) { probeT = 10; try { probe(); } catch (e) { } }
  for (var i = 0; i < wetMats.length; i++) { var m = wetMats[i]; m.envMapIntensity = m.userData.envBase * (1 + 5.0 * W.wet); }

  // the light under the clouds: the sun dims and its shadows soften; the sky's light greys
  var c = W.cover, oc = Math.max(0, (c - 0.35) / 0.65);              // overcast part
  if (S.sun) {
    S.sun.intensity *= (1 - 0.8 * oc * oc - 0.1 * W.rain) * (1 - 0.6 * W.fog);   // in fog the sun is a pale disc, its shadows faint
    if (S.sun.shadow && "intensity" in S.sun.shadow) S.sun.shadow.intensity = (1 - 0.75 * oc) * (1 - 0.8 * W.fog);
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
    // in rain a whitish haze closes in: some 200 m of sight in a downpour (the haze begins a few metres out)
    var rf = Math.min(1, W.rain / 0.85);
    f.near = fogNear0 + (8 - fogNear0) * rf; f.far = (fogFar0 + (200 - fogFar0) * rf) * (1 - 0.15 * oc * (1 - rf));
    grey.copy(fogRainN).lerp(fogRain, dayF); f.color.lerp(grey, Math.min(1, 0.85 * oc + 0.15 * rf));
    // fog: the city fades within some 50 m (the far end eased on a log scale, so the first wisps thin the distance
    // gently and the last ones close it in), the haze milky white by day and at night a dim grey lit orange by the city
    if (W.fog > 0.005) {
      var fg = W.fog, fFar = Math.exp(Math.log(Math.max(f.far, 1)) + (Math.log(55) - Math.log(Math.max(f.far, 1))) * fg);
      f.far = Math.min(f.far, fFar); f.near = Math.min(f.near, f.near + (1 - f.near) * Math.min(1, fg * 1.3));
      grey.copy(fogMistN).lerp(fogMist, dayF); f.color.lerp(grey, Math.min(1, fg * 1.2));
    }
  }
  // lightning: the sky and the street lit for a moment, flickering (a stroke is a few flashes in a fraction of a second)
  var fl = S.scene.userData.flash;
  if (fl) {
    var age = (performance.now() - fl.t) / 1000;
    if (age < 0.6) {
      var fk = fl.k * (age < 0.07 ? 1 : age < 0.12 ? 0.25 : age < 0.2 ? 0.8 : Math.max(0, 1 - (age - 0.2) / 0.4) * 0.5);
      if (S.hemi) { S.hemi.intensity += 2.5 * fk; S.hemi.color.lerp(grey.setRGB(0.85, 0.88, 1.0), Math.min(1, fk)); }
      if (f) f.color.lerp(grey.setRGB(0.75, 0.78, 0.9), 0.6 * fk);
      S.scene.environmentIntensity = (S.scene.environmentIntensity || 0.3) + 1.5 * fk;
    } else S.scene.userData.flash = null;
  }
  // the reflections in the wet street
  RAINNOW.value = W.rain; REFT.value = clock;
  if (f) SKYREF.value.copy(f.color).multiplyScalar(0.5 + 2.8 * dayF);   // the sky near the horizon: the haze's colour
  layT -= dt; if (layT <= 0) { layT = 3; markLights(); }
  // (redrawn every frame: every other frame made the reflections stutter; it only goes 100 m out, the haze hides
  // farther things in the water anyway, and fewer of the city's pieces are drawn for it)
  if (W.wet > 0.02) { try { mirror(); REFON.value = 1; } catch (e) { REFON.value = 0; } } else REFON.value = 0;
  showHud();
  // the rain itself
  if (rain) {
    rain.visible = W.rain > 0.01;
    var mu = rain.material.uniforms;
    var cv = S.renderer.domElement; mu.uRes.value.set((cv.width || 1600) / 2, (cv.height || 900) / 2);
    mu.uTime.value = clock; mu.uRain.value = W.rain;
    var carO = S.root.getObjectByName("car");
    if (carO) { carO.updateMatrixWorld(); mu.uCarInv.value.copy(carO.matrixWorld).invert(); }
    // bright enough to read against the grey sky after the picture's exposure (the drops catch the light all round)
    mu.uCol.value.setRGB(1.6, 1.7, 1.85).multiplyScalar(0.25 + 0.75 * dayF);
  }
});
S.on("stop", function () {
  if (hud && hud.parentNode) hud.parentNode.removeChild(hud);
  if (mirRT) { mirRT[0].dispose(); mirRT[1].dispose(); }
  if (rain) { if (rain.parent) rain.parent.remove(rain); rain.geometry.dispose(); rain.material.dispose(); }
  wetMats.forEach(function (m) { WET.value = 0; PUD.value = 0; m.envMapIntensity = m.userData.envBase; });
});
