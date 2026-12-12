// The sky beyond the city: clouds that drift and follow the weather, stars at night, two ridges of mountains on the
// horizon all round (the near one darker, the far one paler in the haze) and, at night, the lights of far towns at
// their feet. Reads the hour's light from look.js (the sun, the haze colour) and the weather from weather.js.
var THREE = S.THREE;
// the view draws with a logarithmic depth buffer (a city kilometres deep): a shader of ours must write its depth the
// same way, or it is hidden behind everything (or shows through)
function logDepth(m) {
  m.vertexShader = "#include <common>\n#include <logdepthbuf_pars_vertex>\n" + m.vertexShader.replace(/\}\s*$/, "\n#include <logdepthbuf_vertex>\n}");
  m.fragmentShader = "#include <logdepthbuf_pars_fragment>\n" + m.fragmentShader.replace(/void main\(\)\s*\{/, "void main(){\n  #include <logdepthbuf_fragment>\n");
  return m;
}
var CLOUD_K = 1.0;                                     // how bright the clouds are by day (1: like a sunlit white wall)
var CX = 150, CY = -60;                                // the middle of the city (its frame: x east, y north, z up)
var TONE = "\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n";
function rnd(seed) { var s = seed >>> 0; return function () { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; }

// ---- clouds and stars: a dome round the camera (the scene's frame, y up)
var NOISE = [
  "float h2(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }",
  "float h3(vec3 p){ return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453); }",
  "float vn(vec2 p){ vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);",
  "  return mix(mix(h2(i), h2(i + vec2(1.0, 0.0)), f.x), mix(h2(i + vec2(0.0, 1.0)), h2(i + vec2(1.0, 1.0)), f.x), f.y); }",
  "float fbm(vec2 p){ float s = 0.0, a = 0.5; mat2 r = mat2(0.8, -0.6, 0.6, 0.8); for (int k = 0; k < 6; k++) { s += a * vn(p); p = r * p * 2.02 + 1.7; a *= 0.5; } return s; }"
].join("\n");
var cloudMat = new THREE.ShaderMaterial({
  uniforms: {
    uTime: { value: 0 }, uCover: { value: 0.3 }, uRain: { value: 0 }, uDay: { value: 1 },
    uSunDir: { value: new THREE.Vector3(0, 1, 0) }, uSunCol: { value: new THREE.Color(1, 1, 1) }, uSunI: { value: 1 },
    uAmb: { value: new THREE.Color(0.6, 0.65, 0.7) }, uK: { value: CLOUD_K }, uFogC: { value: new THREE.Color() }, uFogK: { value: 0 }
  },
  vertexShader: "varying vec3 vDir; void main(){ vDir = mat3(modelMatrix) * position; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
  fragmentShader: [
    "uniform float uTime, uCover, uRain, uDay, uSunI, uK, uFogK; uniform vec3 uSunDir, uSunCol, uAmb, uFogC; varying vec3 vDir;",
    NOISE,
    "void main(){",
    "  vec3 d = normalize(vDir);",
    "  if (d.y < -0.01) discard;",
    "  float hz = smoothstep(0.0, 0.16, d.y);                         // the clouds thin into the haze at the horizon",
    "  vec2 p = d.xz / (d.y + 0.10) * 0.55 + vec2(uTime * 0.0035, uTime * 0.0012);",
    "  float n = fbm(p) * 0.85 + 0.15 * fbm(p * 3.1 + 7.0);",
    "  float thr = 1.0 - uCover * 0.95;",
    "  float c = smoothstep(thr - 0.06, thr + 0.22, n);",
    "  c = mix(c, 1.0, smoothstep(0.82, 1.0, uCover) * 0.85);         // overcast: a closed deck",
    "  float thick = smoothstep(thr, thr + 0.45, n) * 0.7 + 0.3 * smoothstep(0.7, 1.0, uCover);",
    // by day: lit on top by the sun, grey underneath, darker the thicker and the rainier; a bright rim toward the sun
    "  float sunUp = clamp(uSunDir.y * 6.0 + 0.3, 0.0, 1.0);",
    "  vec3 lit = uSunCol * uSunI * 0.42 * sunUp + uAmb * 0.55;",
    "  vec3 dayC = lit * (1.0 - 0.55 * thick - 0.35 * uRain - 0.25 * smoothstep(0.6, 1.0, uCover));",
    "  float rim = pow(max(dot(d, uSunDir), 0.0), 10.0) * (1.0 - thick) * sunUp;",
    "  dayC += uSunCol * uSunI * 0.5 * rim;",
    // at night: dark, lit a little from below by the city (orange)
    "  vec3 nightC = vec3(0.020, 0.023, 0.032) + vec3(0.055, 0.032, 0.016) * (0.4 + thick) * (0.6 + 0.4 * uCover);",
    "  vec3 col = mix(nightC, dayC * uK, uDay);",
    "  float a = c * hz;",
    // stars: where the sky is clear and dark
    "  float st = 0.0;",
    "  if (uDay < 0.35) {",
    "    vec3 g = floor(d * 620.0); float r = h3(g);",
    "    st = step(0.9972, r) * (0.4 + 0.6 * fract(r * 913.0)) * (0.75 + 0.25 * sin(uTime * (1.5 + 3.0 * fract(r * 77.0)) + r * 40.0));",
    "    st *= (1.0 - c) * (1.0 - uDay / 0.35) * smoothstep(0.05, 0.3, d.y) * (1.0 - uRain);",
    "  }",
    "  vec3 outC = col * a + vec3(0.9, 0.93, 1.0) * st * 1.6;",
    "  float outA = max(a, st);",
    "  vec3 res = outA > 0.0 ? outC / outA : col;",
    // in fog the sky is only the fog: its colour all round, a little lighter overhead (the sun or the city glow above it)
    "  float fk = uFogK * (1.0 - 0.25 * smoothstep(0.2, 1.0, d.y) * (1.0 - uFogK));",
    "  res = mix(res, uFogC * (1.0 + 0.12 * smoothstep(0.0, 1.0, d.y)), fk); outA = mix(outA, 1.0, fk);",
    "  gl_FragColor = vec4(res, outA);",
    TONE,
    "}"].join("\n"),
  transparent: true, depthWrite: false, side: THREE.BackSide, fog: false
});
logDepth(cloudMat);
var dome = new THREE.Mesh(new THREE.SphereGeometry(2400, 48, 24), cloudMat);
dome.frustumCulled = false; dome.renderOrder = -10; dome.userData.mine = true; dome.name = "clouds";
S.root.add(dome);                                     // (under the city's root; its shader turns it to the world)

// ---- the land beyond the city's ground, out to the mountains (it is all in the haze: the haze's colour)
var far = new THREE.Mesh(new THREE.RingGeometry(1850, 3600, 128, 1), new THREE.MeshBasicMaterial({ color: 0x4a5a44, fog: true }));
far.position.set(CX, CY, -0.6); far.userData.mine = true; far.receiveShadow = false; far.castShadow = false;
S.root.add(far);

// ---- the mountains: two ridges all round
function ridge(n, seed, octs) {               // a closed ridge line: n heights 0..1 round the circle
  var R = rnd(seed), layers = octs.map(function (o) { var a = []; for (var i = 0; i < o[0]; i++) a.push(R()); return { f: o[0], amp: o[1], v: a }; });
  var out = new Float32Array(n), lo = 1e9, hi = -1e9;
  for (var i = 0; i < n; i++) {
    var u = i / n, s = 0;
    layers.forEach(function (L) {
      var x = u * L.f, i0 = Math.floor(x) % L.f, i1 = (i0 + 1) % L.f, f = x - Math.floor(x), w = (1 - Math.cos(f * Math.PI)) / 2;
      var v = L.v[i0] * (1 - w) + L.v[i1] * w;
      s += L.amp * (1 - Math.abs(2 * v - 1));                          // ridged: sharp crests, rounder valleys
    });
    out[i] = s; lo = Math.min(lo, s); hi = Math.max(hi, s);
  }
  for (i = 0; i < n; i++) out[i] = (out[i] - lo) / (hi - lo);
  return out;
}
var mtnMat = new THREE.ShaderMaterial({
  uniforms: { uFog: { value: new THREE.Color() }, uRock: { value: new THREE.Color() }, uHaze: { value: 0.5 }, uVis: { value: 1 } },
  vertexShader: "attribute float aT; varying float vT; void main(){ vT = aT; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
  fragmentShader: "uniform vec3 uFog, uRock; uniform float uHaze, uVis; varying float vT;\n" +
    "void main(){ float h = clamp(uHaze + (1.0 - vT) * 0.28, 0.0, 1.0); h = 1.0 - (1.0 - h) * uVis;\n" +
    "  gl_FragColor = vec4(mix(uRock * (0.8 + 0.4 * vT), uFog, h), 1.0);" + TONE + "}",
  fog: false
});
logDepth(mtnMat);
function mountains(radius, hMin, hMax, seed, haze) {
  var n = 1440, H = ridge(n, seed, [[5, 1.0], [11, 0.55], [27, 0.3], [61, 0.16], [140, 0.08], [300, 0.04]]);
  var pos = new Float32Array((n + 1) * 2 * 3), tt = new Float32Array((n + 1) * 2), idx = [];
  for (var i = 0; i <= n; i++) {
    var a = i / n * Math.PI * 2, h = hMin + (hMax - hMin) * Math.pow(H[i % n], 1.3), c = Math.cos(a), s = Math.sin(a);
    pos.set([c * radius, s * radius, -2, c * radius, s * radius, h], i * 6);
    tt[i * 2] = 0; tt[i * 2 + 1] = 1;
    if (i < n) { var k = i * 2; idx.push(k, k + 2, k + 1, k + 1, k + 2, k + 3); }
  }
  var g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(pos, 3)); g.setAttribute("aT", new THREE.BufferAttribute(tt, 1)); g.setIndex(idx);
  var m = new THREE.Mesh(g, mtnMat.clone()); m.material.uniforms.uHaze.value = haze;
  m.material.side = THREE.DoubleSide; m.position.set(CX, CY, 0); m.frustumCulled = false; m.userData.mine = true;
  m.renderOrder = -5; S.root.add(m); return m;
}
var ridges = [mountains(3300, 140, 520, 7, 0.62), mountains(2650, 50, 240, 19, 0.38)];

// ---- far towns: clusters of lights at the foot of the near ridge, with a faint glow above each; a few red beacons
var townMat = new THREE.ShaderMaterial({
  uniforms: { uNight: { value: 0 }, uTime: { value: 0 }, uPx: { value: 1 }, uVis: { value: 1 } },
  vertexShader: [
    "attribute vec4 aC; attribute float aSize; attribute float aKind; uniform float uTime, uPx; varying vec4 vC; varying float vK;",
    "void main(){ vC = aC; vK = aKind;",
    "  float tw = aKind > 1.5 ? step(0.5, fract(uTime * 0.6 + aC.a * 7.0)) : 0.85 + 0.15 * sin(uTime * (2.0 + 5.0 * aC.a) + aC.a * 50.0);",
    "  vC.a = tw; gl_PointSize = aSize * uPx; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }"].join("\n"),
  fragmentShader: [
    "uniform float uNight, uVis; varying vec4 vC; varying float vK;",
    "void main(){ float d = length(gl_PointCoord - 0.5) * 2.0; if (d > 1.0) discard;",
    "  float a = vK > 0.5 && vK < 1.5 ? pow(1.0 - d, 2.0) * 0.10 : smoothstep(1.0, 0.15, d);",
    "  gl_FragColor = vec4(vC.rgb * (vK > 0.5 && vK < 1.5 ? 1.0 : 3.0), a * vC.a * uNight * uVis);", TONE, "}"].join("\n"),
  transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, fog: false
});
logDepth(townMat);
(function towns() {
  var R = rnd(4242), P = [], C = [], Sz = [], K = [];
  var nT = 16;
  for (var t = 0; t < nT; t++) {
    var a0 = (t + 0.25 + 0.5 * R()) / nT * Math.PI * 2, r0 = 2150 + 380 * R(), big = R(), n = Math.floor(40 + 220 * big * big);
    var spread = (0.006 + 0.03 * big), depth = 40 + 160 * big;
    for (var i = 0; i < n; i++) {
      var g = (R() + R() + R() - 1.5) / 1.5, a = a0 + g * spread, r = r0 + (R() - 0.5) * depth;
      P.push(CX + Math.cos(a) * r, CY + Math.sin(a) * r, 0.5 + R() * (R() < 0.1 ? 25 : 6));
      var warm = R() < 0.7;                                            // sodium-orange street lights, some white
      C.push(warm ? 1.0 : 0.95, warm ? 0.62 : 0.92, warm ? 0.3 : 0.85, R()); Sz.push(1.3 + 1.4 * R()); K.push(0);
    }
    // the glow over the town
    P.push(CX + Math.cos(a0) * r0, CY + Math.sin(a0) * r0, 20 + 20 * big); C.push(1.0, 0.6, 0.32, 1); Sz.push(60 + 120 * big); K.push(1);
    if (big > 0.55) {                                                   // a radio mast or two, blinking red
      P.push(CX + Math.cos(a0 + spread) * r0, CY + Math.sin(a0 + spread) * r0, 60 + 40 * R()); C.push(1, 0.08, 0.05, R()); Sz.push(2.6); K.push(2);
    }
  }
  var g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(P, 3)); g.setAttribute("aC", new THREE.Float32BufferAttribute(C, 4));
  g.setAttribute("aSize", new THREE.Float32BufferAttribute(Sz, 1)); g.setAttribute("aKind", new THREE.Float32BufferAttribute(K, 1));
  var pts = new THREE.Points(g, townMat); pts.frustumCulled = false; pts.renderOrder = -4; pts.userData.mine = true; pts.name = "far towns";
  S.root.add(pts);
})();

// ---- every frame: follow the camera, the hour and the weather
var camP = new THREE.Vector3(), sunW = new THREE.Vector3(), rock = new THREE.Color(), clk = 0, hazeN = new THREE.Color(), hazeC = new THREE.Color();
S.on("step", function (dt) {
  clk += Math.min(0.2, dt || 0.016);
  var W = S.scene.userData.weather || { cover: 0.3, rain: 0, wet: 0 };
  var day = S.scene.userData.dayF == null ? 1 : S.scene.userData.dayF;
  S.camera.getWorldPosition(camP); dome.position.copy(S.root.worldToLocal(camP));
  var u = cloudMat.uniforms;
  u.uTime.value = +S.time() || 0;                                      // the clouds drift with the drive's clock
  u.uCover.value = W.cover; u.uRain.value = W.rain; u.uDay.value = day;
  var fogK = Math.min(1, (W.fog || 0) * 1.25); u.uFogK.value = fogK; if (S.scene.fog) u.uFogC.value.copy(S.scene.fog.color);
  if (S.sun) {
    sunW.copy(S.sun.position); if (S.sun.target) sunW.sub(S.sun.target.position); sunW.normalize();
    u.uSunDir.value.copy(sunW); u.uSunCol.value.copy(S.sun.color); u.uSunI.value = S.sun.intensity;
  }
  if (S.hemi) u.uAmb.value.copy(S.hemi.color).multiplyScalar(0.35 + 0.65 * day);
  var fogC = S.scene.fog ? S.scene.fog.color : rock.setRGB(0.6, 0.65, 0.7);
  rock.setRGB(0.045, 0.055, 0.06).multiplyScalar(0.25 + 0.75 * day);
  if (S.sun) rock.r += 0.03 * S.sun.color.r * day * (1 - W.cover), rock.g += 0.025 * S.sun.color.g * day * (1 - W.cover);
  // the haze the mountains fade into: by day the haze's own colour; at night the sky's at the horizon (the clouds lit a
  // little orange from below, as the dome draws them), not the street haze, which the lamps light: hidden in rain, the
  // mountains then sink into the dark sky instead of standing out grey; in fog, the fog's colour (the dome's too)
  var thickH = 0.35 + 0.3 * Math.max(0, Math.min(1, (W.cover - 0.7) / 0.3)), cl = 0.6 + 0.4 * W.cover;
  hazeN.setRGB(0.020 + 0.055 * (0.4 + thickH) * cl, 0.023 + 0.032 * (0.4 + thickH) * cl, 0.032 + 0.016 * (0.4 + thickH) * cl);
  hazeC.copy(hazeN).lerp(fogC, Math.max(0, Math.min(1, (day - 0.15) / 0.6))).lerp(fogC, fogK);
  ridges.forEach(function (m) { var mu = m.material.uniforms; mu.uFog.value.copy(hazeC); mu.uRock.value.copy(rock); mu.uVis.value = (1 - 0.9 * W.rain - 0.25 * Math.max(0, W.cover - 0.6)) * (1 - fogK); });
  var tu = townMat.uniforms;
  tu.uNight.value = Math.max(0, Math.min(1, (0.55 - day) / 0.4)); tu.uTime.value = clk; tu.uVis.value = (1 - 0.8 * W.rain) * (1 - fogK);
  tu.uPx.value = (S.renderer.domElement.height || 900) / 1000;
});
S.on("stop", function () {
  if (dome.parent) dome.parent.remove(dome);
  ridges.concat([far]).forEach(function (o) { S.root.remove(o); });
  var gone = []; S.root.traverse(function (o) { if (o.name === "far towns") gone.push(o); });
  gone.forEach(function (o) { o.parent.remove(o); });
});
