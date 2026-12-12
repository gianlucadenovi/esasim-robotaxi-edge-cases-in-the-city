// Rain on the robotaxi's glass, seen from inside: drops gather on the windshield and the side windows while it rains;
// the windshield wipers (the model has none at the front: two are added, parked along the bottom of the glass) sweep it
// clear, slowly in a drizzle (intermittent), faster in rain and fastest in a downpour. The drops are kept on the glass
// itself: for each pixel of the driver's view the ray through it is followed to the glass, so a drop stays where it
// landed as the head moves, and a wiper clears exactly the part it sweeps. A drop bends the view behind it like a lens.
var THREE = S.THREE;
var car = null, glass = null, G = null, wipers = [], clk = 0, wetGlass = 0, dryT = -1e9, lastRainT = -1e9, overlay = null, frameTex = null;
var ortho = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), oscene = new THREE.Scene();

// ---- the wipers' timing: a sweep up and back (D s), then a pause, every P s
function wiperMode(rain) {
  if (rain < 0.05) return null;
  if (rain < 0.35) return { P: 7.0, D: 1.3 };            // intermittent
  if (rain < 0.8) return { P: 1.45, D: 1.3 };            // normal
  return { P: 0.95, D: 0.9 };                            // fast
}
var THMAX = 3.0;                                         // how far it sweeps (rad, about 172 degrees: a half circle)
function wiperAngle(t, M) {
  if (!M) return 0;
  var tc = t - Math.floor(t / M.P) * M.P;
  return tc < M.D ? THMAX * (1 - Math.cos(2 * Math.PI * tc / M.D)) / 2 : 0;
}

// ---- the windshield, from the model: its plane and outline in the car's frame (a fit through its vertices)
function findGlass() {
  car = S.root.getObjectByName("car"); if (!car) return false;
  var ws = null; car.traverse(function (o) { if (!ws && /windshield/i.test(o.name || "")) ws = o; }); if (!ws) return false;
  car.updateMatrixWorld(true);
  var inv = new THREE.Matrix4().copy(car.matrixWorld).invert(), P = [], v = new THREE.Vector3();
  ws.traverse(function (m) {
    if (!m.isMesh || !m.geometry || !m.geometry.attributes.position) return;
    var a = m.geometry.attributes.position, M4 = new THREE.Matrix4().multiplyMatrices(inv, m.matrixWorld), step = Math.max(1, Math.floor(a.count / 4000));
    for (var i = 0; i < a.count; i += step) { v.fromBufferAttribute(a, i).applyMatrix4(M4); P.push(v.clone()); }
  });
  if (P.length < 10) return false;
  var c = new THREE.Vector3(); P.forEach(function (p) { c.add(p); }); c.multiplyScalar(1 / P.length);
  var C = [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
  P.forEach(function (p) { var d = [p.x - c.x, p.y - c.y, p.z - c.z]; for (var i = 0; i < 3; i++) for (var j = 0; j < 3; j++) C[i][j] += d[i] * d[j]; });
  // the normal: the direction of least spread (power iteration on the inverse is overkill: take the cross product of
  // the two widest directions, found by power iteration)
  function power(Cm, skip) {
    var x = new THREE.Vector3(0.3, 0.5, 0.8);
    for (var k = 0; k < 60; k++) {
      if (skip) x.addScaledVector(skip, -x.dot(skip));
      var y = new THREE.Vector3(Cm[0][0] * x.x + Cm[0][1] * x.y + Cm[0][2] * x.z, Cm[1][0] * x.x + Cm[1][1] * x.y + Cm[1][2] * x.z, Cm[2][0] * x.x + Cm[2][1] * x.y + Cm[2][2] * x.z);
      x = y.normalize();
    }
    if (skip) x.addScaledVector(skip, -x.dot(skip)).normalize();
    return x;
  }
  var e1 = power(C, null), e2 = power(C, e1), n = new THREE.Vector3().crossVectors(e1, e2).normalize();
  var up = new THREE.Vector3(0, 0, 1);                     // the car's frame: z up, x to its left, -y forward
  if (n.dot(up) < 0) n.negate();                           // the outside of the glass faces up (and forward)
  var ea = new THREE.Vector3(1, 0, 0).addScaledVector(n, -n.x).normalize();      // across, toward the car's left
  var es = new THREE.Vector3().crossVectors(n, ea).normalize(); if (es.dot(up) < 0) es.negate();   // up the slope
  var amin = 1e9, amax = -1e9, smin = 1e9, smax = -1e9;
  P.forEach(function (p) { var d = p.clone().sub(c), a = d.dot(ea), s = d.dot(es); amin = Math.min(amin, a); amax = Math.max(amax, a); smin = Math.min(smin, s); smax = Math.max(smax, s); });
  G = { c: c, n: n, ea: ea, es: es, amin: amin, amax: amax, smin: smin, smax: smax };
  makeWipers();
  // for the mask of what inside the car stands in front of the glass: the glass on one layer, the rest on another
  car.traverse(function (o) {
    if (!o.isMesh || o.userData.mine) return;
    var m = Array.isArray(o.material) ? o.material[0] : o.material, nm = ((m && m.name) || "") + " " + (o.name || "");
    var isGlass = /glass|window|windshield|windscreen/i.test(nm) || (m && (m.transparent || m.opacity < 0.95 || m.transmission > 0 || m.alphaMap));
    if (!isGlass && ((m && m.visible === false) || (m && m.opacity < 0.02))) return;   // hidden in the picture: hidden here too
    o.layers.enable(isGlass ? 7 : 6);
    if (!isGlass) occList.push({ o: o, two: !!(m && m.side === THREE.DoubleSide) });
  });
  console.log("windshield: " + (amax - amin).toFixed(2) + " x " + (smax - smin).toFixed(2) + " m");
  return true;
}
// ---- the two wipers, parked along the bottom of the glass, their tips toward the passenger side (the car's right)
var WIPE = [];
function makeWipers() {
  var W = G.amax - G.amin, mat = new THREE.MeshStandardMaterial({ color: 0x0d0e10, roughness: 0.55, metalness: 0.3 });
  // one long wiper from the middle of the bottom edge, as on this car: it sweeps a half circle of the glass
  WIPE = [{ a: (G.amin + G.amax) / 2, s: G.smin + 0.03, len: Math.min(0.94 * (G.smax - G.smin), 0.47 * W) }];
  WIPE.forEach(function (w) {
    var g = new THREE.Group(); g.userData.mine = true;
    var arm = new THREE.Mesh(new THREE.BoxGeometry(w.len * 0.96, 0.012, 0.012), mat); arm.position.set(w.len * 0.48, 0, 0.018); g.add(arm);
    var blade = new THREE.Mesh(new THREE.BoxGeometry(w.len * 0.86, 0.018, 0.022), mat); blade.position.set(w.len * 0.55, 0.0, 0.011); g.add(blade);
    var hub = new THREE.Mesh(new THREE.CylinderGeometry(0.018, 0.018, 0.03, 10), mat); hub.rotation.x = Math.PI / 2; hub.position.z = 0.02; g.add(hub);
    car.add(g); w.g = g;
  });
  placeWipers(0);
}
var bx = new THREE.Vector3(), by = new THREE.Vector3(), mtx = new THREE.Matrix4();
function placeWipers(th) {
  WIPE.forEach(function (w) {
    // the arm's direction on the glass: at rest toward the car's right (-ea), turning up the slope (es) and over
    bx.copy(G.ea).multiplyScalar(-Math.cos(th)).addScaledVector(G.es, Math.sin(th)).normalize();
    by.crossVectors(G.n, bx).normalize();
    mtx.makeBasis(bx, by, G.n);
    w.g.quaternion.setFromRotationMatrix(mtx);
    w.g.position.copy(G.c).addScaledVector(G.ea, w.a).addScaledVector(G.es, w.s).addScaledVector(G.n, 0.004);
  });
}

// ---- the drops: drawn over the picture, from inside the car only
var mat = new THREE.ShaderMaterial({
  uniforms: {
    uFrame: { value: null }, uRes: { value: new THREE.Vector2(1, 1) }, uInvVP: { value: new THREE.Matrix4() }, uCamCar: { value: new THREE.Vector3() },
    uCarInv: { value: new THREE.Matrix4() }, uC: { value: new THREE.Vector3() }, uN: { value: new THREE.Vector3() }, uEA: { value: new THREE.Vector3() },
    uES: { value: new THREE.Vector3() }, uBox: { value: new THREE.Vector4() }, uT: { value: 0 }, uRain: { value: 0 }, uWet: { value: 0 }, uDry: { value: -1e9 },
    uP: { value: 1 }, uD: { value: 1 }, uOn: { value: 0 }, uPiv: { value: [new THREE.Vector3(), new THREE.Vector3(0, 0, -1)] }, uTh: { value: THMAX }, uSpeed: { value: 0 },
    uMask: { value: null }, uDbg: { value: 0 }, uFlowF: { value: new THREE.Vector2() }, uFlowS: { value: new THREE.Vector2() }
  },
  vertexShader: "varying vec2 vUv; void main(){ vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }",
  fragmentShader: [
    "uniform sampler2D uFrame; uniform vec2 uRes; uniform mat4 uInvVP, uCarInv; uniform vec3 uCamCar, uC, uN, uEA, uES; uniform vec4 uBox;",
    "uniform float uT, uRain, uWet, uDry, uP, uD, uOn, uTh, uSpeed, uDbg; uniform vec3 uPiv[2]; uniform sampler2D uMask; uniform vec2 uFlowF, uFlowS; varying vec2 vUv;",
    "float h2(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }",
    // when the wiper of pivot (pa, ps, len) last went past this spot (or -1e9 if it does not reach it)
    "float lastWipe(vec2 q, vec3 pv){",
    "  if (uOn < 0.5) return -1e9;",
    "  vec2 d = q - pv.xy; float r = length(d); if (r > pv.z || r < 0.06) return -1e9;",
    "  float ph = atan(d.y, -d.x); if (ph < 0.0 || ph > uTh) return -1e9;",
    "  float t1 = uD / 6.2831853 * acos(1.0 - 2.0 * ph / uTh), t2 = uD - t1;",
    "  float k = floor(uT / uP), tc = uT - k * uP;",
    "  return tc >= t2 ? k * uP + t2 : (tc >= t1 ? k * uP + t1 : (k - 1.0) * uP + t2);",
    "}",
    // a layer of drops on the glass at (a, s) metres: cells of 'cell' m, each with a drop that lands some time after the
    // glass was last wiped (sooner in heavier rain); returns the drop's lens offset (xy) and coverage (z), highlight (w)
    "vec4 drops(vec2 q0, float cell, float seed, bool front, vec2 fl, float rate){",
    "  vec2 sh = vec2(fract(seed * 0.137), fract(seed * 0.291)) * 7.0;    // each layer's own pattern (not a shift on the glass)",
    "  vec2 q = q0 - fl + sh;                                         // the layer's own frame: it slides with the water",
    "  vec2 g = floor(q / cell), f = q / cell - g; vec4 o = vec4(0.0);",
    "  for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {",
    "    vec2 c = g + vec2(float(i), float(j)); float r1 = h2(c + seed), r2 = h2(c + seed + 7.1), r3 = h2(c + seed + 3.7), r4 = h2(c + seed + 11.3);",
    "    vec2 ctr = vec2(float(i), float(j)) + vec2(0.15 + 0.7 * r1, 0.15 + 0.7 * r2);",
    "    float rad = (0.18 + 0.32 * r3 * r3) ;",
    "    vec2 qc = (c + vec2(0.15 + 0.7 * r1, 0.15 + 0.7 * r2)) * cell + fl - sh;   // where the drop is now, on the glass",
    "    float lw = front ? max(lastWipe(qc, uPiv[0]), lastWipe(qc, uPiv[1])) : -1e9;",
    "    float since = uT - max(lw, uDry);",
    // where the wiper passes, the glass stays nearly clear between its sweeps: only a few new drops land in that time
    "    float rt = lw > -1e8 ? rate * 0.08 : rate;",
    "    float delay = -log(max(r4, 1e-3)) / max(uRain * rt, 1e-4);",
    "    float age = since - delay; if (age < 0.0) continue;",
    "    vec2 dv = f - ctr; if (length(fl) > 0.0) dv.y *= 0.8;",
    "    float dd = length(dv) / rad; if (dd > 1.0) continue;",
    "    float cov = smoothstep(1.0, 0.75, dd) * min(1.0, age * 6.0) * uWet;",
    "    vec2 lens = -dv / rad * (1.0 - dd * dd) * 0.035 * rad;",
    "    float hl = smoothstep(0.35, 0.0, length(dv / rad - vec2(-0.35, 0.4))) * 0.8;",
    "    o = vec4(lens, cov, hl);",
    "  }",
    "  return o;",
    "}",
    "void main(){",
    "  vec3 base = texture2D(uFrame, vUv).rgb; vec4 D = vec4(0.0); float film = 0.0;",
    // what glass is seen here, and where on it (its point in the car's frame, from the glass pass; none: 0)
    "  vec4 G = texture2D(uMask, vUv);",
    // (key G: what the glass pass found, for checking: glass blue, the cabin in front of it red, nothing: as it is)
    "  if (uDbg > 0.5 && G.a < 0.75) { vec3 dc = G.a > 0.25 ? vec3(1.0, 0.2, 0.2) : base; gl_FragColor = vec4(mix(base, dc, 0.45), 1.0); return; }",
    "  if (G.a > 0.25 && G.a < 0.75) { gl_FragColor = vec4(base, 1.0); return; }   // the dash, a pillar: not glass",
    "  vec3 lp = G.xyz;",
    "  if (G.a < 0.25) {",
    // nothing of the car here: a window with no glass in the model (the driver's door has none): the side planes
    "    vec4 cl = uInvVP * vec4(vUv * 2.0 - 1.0, 1.0, 1.0); vec3 farW = cl.xyz / cl.w;",
    "    vec3 dir = normalize((uCarInv * vec4(farW, 1.0)).xyz - uCamCar);",
    "    if (abs(dir.x) < 0.05) { gl_FragColor = vec4(base, 1.0); return; }",
    "    float t = (sign(dir.x) * 0.86 - uCamCar.x) / dir.x; vec3 h = uCamCar + dir * t;",
    "    if (!(t > 0.0 && t < 2.5 && h.z > 0.92 && h.z < 1.48 && h.y > -1.45 && h.y < 1.05)) { gl_FragColor = vec4(base, 1.0); return; }",
    "    lp = h;",
    "  }",
    "  vec3 dw = lp - uC;",
    "  float off = dot(dw, uN);",
    "  if (abs(off) < 0.12 && lp.z > 0.8) {",
    // the windshield: coordinates on its plane (across, up the slope)
    "    vec2 q = vec2(dot(dw, uEA), dot(dw, uES));",
    "    vec4 a = drops(q, 0.020, 0.0, true, vec2(0.0), 0.5);",
    "    vec4 b = drops(q, 0.040, 5.0, true, uFlowF * 0.35, 0.3);",
    "    vec4 c2 = drops(q, 0.060, 9.0, true, uFlowF, 0.15);",
    "    D = a; if (b.z > D.z) D = b; if (c2.z > D.z) D = c2; film = 1.0;",
    "    if (uDbg > 0.5) { float lw0 = lastWipe(q, uPiv[0]); gl_FragColor = vec4(mix(base, lw0 > -1e8 ? vec3(0.2, 1.0, 0.3) : vec3(0.2, 0.4, 1.0), 0.45), 1.0); return; }",
    "  } else if (abs(lp.x) > 0.45) {",
    // a side window: coordinates along the car and up
    "    vec2 q = vec2(lp.y, lp.z);",
    "    vec4 a = drops(q, 0.018, 17.0, false, uFlowS * 0.15, 0.7), b = drops(q, 0.035, 23.0, false, uFlowS, 0.35);",
    "    D = b.z > a.z ? b : a; film = 0.6;",
    "    if (uDbg > 0.5) { gl_FragColor = vec4(mix(base, vec3(0.2, 0.4, 1.0), 0.45), 1.0); return; }",
    "  } else {",
    // the glass roof and the rear window: drops that stay
    "    vec4 a = drops(lp.xy, 0.022, 31.0, false, vec2(0.0), 0.8); D = a; film = 0.5;",
    "  }",
    "  vec3 col = base;",
    "  if (D.z > 0.0) {",
    "    vec3 refr = texture2D(uFrame, vUv + D.xy * vec2(uRes.y / uRes.x, 1.0) * 6.0).rgb;",
    "    col = mix(base, refr * 0.92 + 0.04, D.z) + vec3(D.w * D.z * 0.35);",
    "    col = mix(col, col * 0.75, D.z * smoothstep(0.6, 1.0, 1.0 - D.z) );",
    "  }",
    "  col = mix(col, col * 0.93 + vec3(0.02), film * uWet * 0.5);   // the wet glass: a little greyer",
    "  gl_FragColor = vec4(col, 1.0);",
    "}"].join("\n"),
  depthTest: false, depthWrite: false, toneMapped: false
});
overlay = new THREE.Mesh(new THREE.PlaneGeometry(2, 2), mat); overlay.frustumCulled = false; oscene.add(overlay);

function inCabin() {
  if (!car || !S.camera) return false;
  var p = car.worldToLocal(S.camera.getWorldPosition(new THREE.Vector3()));
  return Math.abs(p.x) < 1.0 && Math.abs(p.y) < 2.0 && p.z > 0.4 && p.z < 1.55;
}
var tries = 0, lastWipeOn = false, mode = null, modeT = 0;
S.on("step", function (dt) {
  dt = Math.min(0.2, dt || 0.016); clk += dt;
  if (!G) { if (tries++ % 60 === 0) findGlass(); if (!G) return; }
  var W = S.scene.userData.weather || { rain: 0, wet: 0 };
  // the glass: wet while it rains; it dries in a couple of minutes after (the drops last that long on the side windows)
  if (W.rain > 0.03) { wetGlass = Math.min(1, wetGlass + dt / 8); lastRainT = clk; } else wetGlass = Math.max(0, wetGlass - dt / 60);   // dries in a minute
  if (wetGlass <= 0) dryT = clk;
  // the wipers: their pace follows the rain (changed only between sweeps, so an arm never jumps)
  // after the rain stops the wipers keep going for a few sweeps, clearing what is left in their reach, then park
  var want = wiperMode(W.rain > 0.05 ? W.rain : (clk - lastRainT < 7 && wetGlass > 0.05 ? 0.5 : 0)), cur = mode;
  var inSweep = cur && (clk - Math.floor(clk / cur.P) * cur.P) < cur.D;
  if (!inSweep && (want ? (!cur || want.P !== cur.P) : cur)) mode = want;
  placeWipers(wiperAngle(clk, mode));
  // the water on the glass moves: on the windshield the bigger drops creep down the slope, and at speed the air pushes
  // them up it instead; on the side windows they run back and down. (Offsets in metres on the glass.)
  var v = Math.abs(+S.value("car.kmh") || 0) / 3.6;
  // (slowly: a drop sliding across the edge of the wiper's sweep would vanish into the clean part and pop back out)
  flowF.y += dt * (-0.012 + 0.0005 * Math.max(0, v - 12) * Math.max(0, v - 12));
  flowF.x += dt * 0.002 * Math.sin(clk * 0.7);
  flowS.x += dt * (0.035 * v);
  flowS.y += dt * (-0.03 + 0.006 * Math.sin(clk));
});
var flowF = new THREE.Vector2(), flowS = new THREE.Vector2(), lastEyeK = "", maskAge = 0, qCar = new THREE.Quaternion(), qCam = new THREE.Quaternion(), cabinHold = 0;
var maskRT = null;
function logDepth(m) {          // (the view's depth is logarithmic: our passes must write it the same way)
  m.vertexShader = "#include <common>\n#include <logdepthbuf_pars_vertex>\n" + m.vertexShader.replace(/\}\s*$/, "\n#include <logdepthbuf_vertex>\n}");
  m.fragmentShader = "#include <logdepthbuf_pars_fragment>\n" + m.fragmentShader.replace(/void main\(\)\s*\{/, "void main(){\n  #include <logdepthbuf_fragment>\n");
  return m;
}
var posMat = logDepth(new THREE.ShaderMaterial({
  uniforms: { uCarInv: { value: new THREE.Matrix4() } },
  vertexShader: "uniform mat4 uCarInv; varying vec3 vP; void main(){ vec4 wp = modelMatrix * vec4(position, 1.0); vP = (uCarInv * wp).xyz; gl_Position = projectionMatrix * viewMatrix * wp; }",
  fragmentShader: "varying vec3 vP; void main(){ gl_FragColor = vec4(vP, 1.0); }",
  side: THREE.DoubleSide
}));
// the cabin's parts, each drawn with its own sidedness: a panel seen from behind is not drawn in the picture, so it must
// not hide the glass here either (drawing everything two-sided had the inside of the door and pillar skins cover the
// driver's window)
function occ(side) { return logDepth(new THREE.ShaderMaterial({
  vertexShader: "void main(){ gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }",
  fragmentShader: "void main(){ gl_FragColor = vec4(0.0, 0.0, 0.0, 0.5); }",   // the cabin in front of the glass: marked 0.5
  side: side
})); }
var occF = occ(THREE.FrontSide), occD = occ(THREE.DoubleSide), occList = [];
function drawMask(r, w, h) {
  // the glass seen from here, each pixel its point in the car's frame (first, into the depth too), then the parts of
  // the car in front of it (the dash, the pillars, the mirror, the seats) blank it out; what is behind the glass (the
  // hood) fails the depth test and leaves it
  if (!maskRT) maskRT = new THREE.WebGLRenderTarget(w, h, { type: THREE.HalfFloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter });
  if (maskRT.width !== w || maskRT.height !== h) maskRT.setSize(w, h);
  posMat.uniforms.uCarInv.value.copy(car.matrixWorld).invert();
  var prevRT = r.getRenderTarget(), cam = S.camera, keep = cam.layers.mask, bg = S.scene.background, ov = S.scene.overrideMaterial, sm = r.shadowMap.autoUpdate, ac = r.autoClear;
  var cc = new THREE.Color(); r.getClearColor(cc); var ca = r.getClearAlpha();
  r.shadowMap.autoUpdate = false; S.scene.background = null; r.autoClear = false;
  try {
    r.setRenderTarget(maskRT); r.setClearColor(0x000000, 0); r.clear(true, true, true);
    cam.layers.set(7); S.scene.overrideMaterial = posMat; r.render(S.scene, cam);
    S.scene.overrideMaterial = null;
    for (var i = 0; i < occList.length; i++) { var e = occList[i]; if (e.o.material !== occF && e.o.material !== occD) e.keep = e.o.material; e.o.material = e.two ? occD : occF; }
    cam.layers.set(6); r.render(S.scene, cam);
  } finally {           // whatever happens, every part gets its own material back (a part left with ours broke other scripts)
    for (var j = 0; j < occList.length; j++) if (occList[j].keep) occList[j].o.material = occList[j].keep;
    cam.layers.mask = keep; S.scene.overrideMaterial = ov; S.scene.background = bg;
    r.setRenderTarget(prevRT);   // back to the screen: left on the glass map, the drops were drawn into it instead of the view on every frame the map was redone (the glass blinked dry, and the map came out spoilt)
  }
  r.setClearColor(cc, ca); r.shadowMap.autoUpdate = sm; r.autoClear = ac;
  return maskRT.texture;
}
S.on("draw", function () {
  // (inside the car: kept on for a moment after the eye seems to leave it, so a frame of jitter does not blink it off)
  if (inCabin()) cabinHold = 10; else if (cabinHold > 0) cabinHold--;
  if (!G || wetGlass <= 0.01 || cabinHold <= 0) return;
  var r = S.renderer, cv = r.domElement, w = cv.width, h = cv.height;
  if (!frameTex || frameTex.image.width !== w || frameTex.image.height !== h) {
    if (frameTex) frameTex.dispose();
    frameTex = new THREE.FramebufferTexture(w, h); frameTex.minFilter = frameTex.magFilter = THREE.LinearFilter;
  }
  var prevT = r.getRenderTarget(); r.setRenderTarget(null);
  r.copyFramebufferToTexture(frameTex, new THREE.Vector2(0, 0));

  r.setRenderTarget(null);
  mat.uniforms.uFlowF.value.copy(flowF); mat.uniforms.uFlowS.value.copy(flowS);
  var W = S.scene.userData.weather || { rain: 0, wet: 0 }, u = mat.uniforms;
  u.uFrame.value = frameTex; u.uRes.value.set(w, h);
  S.camera.updateMatrixWorld();
  u.uInvVP.value.multiplyMatrices(S.camera.matrixWorld, S.camera.projectionMatrixInverse);
  car.updateMatrixWorld(); u.uCarInv.value.copy(car.matrixWorld).invert();
  u.uCamCar.value.copy(car.worldToLocal(S.camera.getWorldPosition(new THREE.Vector3())));
  // the glass map depends only on where the eye is in the car (and the picture's size): redrawn when that changes,
  // and once a second anyway (the wipers, a door), instead of every frame
  car.getWorldQuaternion(qCar); S.camera.getWorldQuaternion(qCam); qCar.invert().multiply(qCam);   // the eye's turn in the car
  var eyeK = u.uCamCar.value.toArray().map(function (v) { return v.toFixed(3); }).join(",") + "|" +
    qCar.toArray().map(function (v) { return v.toFixed(3); }).join(",") + "|" + w + "x" + h;
  maskAge++;
  if (eyeK !== lastEyeK || maskAge > 60 || !maskRT) { lastEyeK = eyeK; maskAge = 0; mat.uniforms.uMask.value = drawMask(r, w, h); }
  u.uC.value.copy(G.c); u.uN.value.copy(G.n); u.uEA.value.copy(G.ea); u.uES.value.copy(G.es);
  u.uBox.value.set(G.amin, G.amax, G.smin, G.smax);
  u.uT.value = clk; u.uRain.value = Math.max(W.rain, 0.02); u.uWet.value = wetGlass; u.uDry.value = dryT;
  u.uOn.value = mode ? 1 : 0; if (mode) { u.uP.value = mode.P; u.uD.value = mode.D; }
  WIPE.forEach(function (wp, i) { u.uPiv.value[i].set(wp.a, wp.s, wp.len); });
  if (WIPE.length < 2) u.uPiv.value[1].set(0, 0, -1);
  var auto = r.autoClear; r.autoClear = false;
  r.render(oscene, ortho);
  r.autoClear = auto; r.setRenderTarget(prevT);
});
try { window.addEventListener("keydown", function (e) { if ((e.key === "g" || e.key === "G") && !e.ctrlKey && !e.metaKey && !(e.target && /input|textarea|select/i.test(e.target.tagName))) mat.uniforms.uDbg.value = mat.uniforms.uDbg.value > 0.5 ? 0 : 1; }); } catch (x) { }
S.on("stop", function () {
  WIPE.forEach(function (w) { if (w.g && w.g.parent) w.g.parent.remove(w.g); });
  if (frameTex) frameTex.dispose(); if (maskRT) maskRT.dispose();
});
