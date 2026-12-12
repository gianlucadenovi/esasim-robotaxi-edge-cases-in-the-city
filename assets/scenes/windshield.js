// Rain on the robotaxi's glass, seen from inside: drops gather on the windshield and the side windows while it rains;
// the windshield wipers (the model has none at the front: two are added, parked along the bottom of the glass) sweep it
// clear, slowly in a drizzle (intermittent), faster in rain and fastest in a downpour. The drops are kept on the glass
// itself: for each pixel of the driver's view the ray through it is followed to the glass, so a drop stays where it
// landed as the head moves, and a wiper clears exactly the part it sweeps. A drop bends the view behind it like a lens.
var THREE = S.THREE;
var car = null, glass = null, G = null, wipers = [], clk = 0, wetGlass = 0, dryT = -1e9, overlay = null, frameTex = null;
var ortho = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), oscene = new THREE.Scene();

// ---- the wipers' timing: a sweep up and back (D s), then a pause, every P s
function wiperMode(rain) {
  if (rain < 0.05) return null;
  if (rain < 0.35) return { P: 7.0, D: 1.3 };            // intermittent
  if (rain < 0.8) return { P: 1.45, D: 1.3 };            // normal
  return { P: 0.95, D: 0.9 };                            // fast
}
var THMAX = 1.85;                                        // how far they sweep (rad, about 106 degrees)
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
  console.log("windshield: " + (amax - amin).toFixed(2) + " x " + (smax - smin).toFixed(2) + " m");
  return true;
}
// ---- the two wipers, parked along the bottom of the glass, their tips toward the passenger side (the car's right)
var WIPE = [];
function makeWipers() {
  var W = G.amax - G.amin, mat = new THREE.MeshStandardMaterial({ color: 0x0d0e10, roughness: 0.55, metalness: 0.3 });
  WIPE = [{ a: G.amin + 0.74 * W, s: G.smin + 0.035, len: 0.44 * W },      // the driver's: from left of the middle
          { a: G.amin + 0.42 * W, s: G.smin + 0.03, len: 0.37 * W }];      // the passenger's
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
    uP: { value: 1 }, uD: { value: 1 }, uOn: { value: 0 }, uPiv: { value: [new THREE.Vector3(), new THREE.Vector3()] }, uTh: { value: THMAX }, uSpeed: { value: 0 }
  },
  vertexShader: "varying vec2 vUv; void main(){ vUv = position.xy * 0.5 + 0.5; gl_Position = vec4(position.xy, 0.0, 1.0); }",
  fragmentShader: [
    "uniform sampler2D uFrame; uniform vec2 uRes; uniform mat4 uInvVP, uCarInv; uniform vec3 uCamCar, uC, uN, uEA, uES; uniform vec4 uBox;",
    "uniform float uT, uRain, uWet, uDry, uP, uD, uOn, uTh, uSpeed; uniform vec3 uPiv[2]; varying vec2 vUv;",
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
    "vec4 drops(vec2 q, float cell, float seed, bool front){",
    "  vec2 g = floor(q / cell), f = q / cell - g; vec4 o = vec4(0.0);",
    "  for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {",
    "    vec2 c = g + vec2(float(i), float(j)); float r1 = h2(c + seed), r2 = h2(c + seed + 7.1), r3 = h2(c + seed + 3.7), r4 = h2(c + seed + 11.3);",
    "    vec2 ctr = vec2(float(i), float(j)) + vec2(0.15 + 0.7 * r1, 0.15 + 0.7 * r2);",
    "    float rad = (0.18 + 0.32 * r3 * r3) ;",
    "    vec2 qc = (c + vec2(0.15 + 0.7 * r1, 0.15 + 0.7 * r2)) * cell;",
    "    float lw = front ? max(lastWipe(qc, uPiv[0]), lastWipe(qc, uPiv[1])) : -1e9;",
    "    float since = uT - max(lw, uDry);",
    "    float delay = -log(max(r4, 1e-3)) / max(uRain * 0.9, 1e-3);",
    "    float age = since - delay; if (age < 0.0) continue;",
    "    vec2 dv = f - ctr; if (!front) dv.x *= 0.8;",
    "    float dd = length(dv) / rad; if (dd > 1.0) continue;",
    "    float cov = smoothstep(1.0, 0.75, dd) * min(1.0, age * 6.0) * uWet;",
    "    vec2 lens = -dv / rad * (1.0 - dd * dd) * 0.035 * rad;",
    "    float hl = smoothstep(0.35, 0.0, length(dv / rad - vec2(-0.35, 0.4))) * 0.8;",
    "    o = vec4(lens, cov, hl);",
    "  }",
    "  return o;",
    "}",
    "void main(){",
    "  vec4 cl = uInvVP * vec4(vUv * 2.0 - 1.0, 1.0, 1.0); vec3 far = cl.xyz / cl.w;",
    "  vec3 dir = normalize((uCarInv * vec4(far, 1.0)).xyz - uCamCar);   // the ray, in the car's frame",
    "  vec3 base = texture2D(uFrame, vUv).rgb; vec4 D = vec4(0.0); bool hit = false; float film = 0.0;",
    // the windshield
    "  float dn = dot(dir, uN);",
    "  if (abs(dn) > 1e-4) {",
    "    float t = dot(uC - uCamCar, uN) / dn;",
    "    if (t > 0.0) { vec3 h = uCamCar + dir * t - uC; vec2 q = vec2(dot(h, uEA), dot(h, uES));",
    "      if (q.x > uBox.x + 0.03 && q.x < uBox.y - 0.03 && q.y > uBox.z + 0.02 && q.y < uBox.w - 0.02) {",
    "        hit = true; vec4 a = drops(q, 0.022, 0.0, true), b = drops(q + 0.37, 0.045, 5.0, true);",
    "        D = b.z > a.z ? b : a; film = 1.0;",
    "      } } }",
    // the side windows: the planes x = +-0.9 m, from the dash up to the roof, the front doors' length
    "  if (!hit && abs(dir.x) > 0.05) {",
    "    float sx = sign(dir.x) * 0.9, t = (sx - uCamCar.x) / dir.x; vec3 h = uCamCar + dir * t;",
    "    if (t > 0.0 && h.z > 0.98 && h.z < 1.42 && h.y > -1.35 && h.y < 0.9) {",
    "      vec2 q = vec2(h.y + uT * uSpeed * 0.0, h.z);",
    "      vec4 a = drops(q, 0.02, 17.0, false); D = a; film = 0.6;",
    "    } }",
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
  if (W.rain > 0.03) wetGlass = Math.min(1, wetGlass + dt / 8); else wetGlass = Math.max(0, wetGlass - dt / 150);
  if (wetGlass <= 0) dryT = clk;
  // the wipers: their pace follows the rain (changed only between sweeps, so an arm never jumps)
  var want = wiperMode(W.rain), cur = mode;
  var inSweep = cur && (clk - Math.floor(clk / cur.P) * cur.P) < cur.D;
  if (!inSweep && (want ? (!cur || want.P !== cur.P) : cur)) mode = want;
  placeWipers(wiperAngle(clk, mode));
});
S.on("draw", function () {
  if (!G || wetGlass <= 0.01 || !inCabin()) return;
  var r = S.renderer, cv = r.domElement, w = cv.width, h = cv.height;
  if (!frameTex || frameTex.image.width !== w || frameTex.image.height !== h) {
    if (frameTex) frameTex.dispose();
    frameTex = new THREE.FramebufferTexture(w, h); frameTex.minFilter = frameTex.magFilter = THREE.LinearFilter;
  }
  var prevT = r.getRenderTarget(); r.setRenderTarget(null);
  r.copyFramebufferToTexture(frameTex, new THREE.Vector2(0, 0));
  var W = S.scene.userData.weather || { rain: 0, wet: 0 }, u = mat.uniforms;
  u.uFrame.value = frameTex; u.uRes.value.set(w, h);
  S.camera.updateMatrixWorld();
  u.uInvVP.value.multiplyMatrices(S.camera.matrixWorld, S.camera.projectionMatrixInverse);
  car.updateMatrixWorld(); u.uCarInv.value.copy(car.matrixWorld).invert();
  u.uCamCar.value.copy(car.worldToLocal(S.camera.getWorldPosition(new THREE.Vector3())));
  u.uC.value.copy(G.c); u.uN.value.copy(G.n); u.uEA.value.copy(G.ea); u.uES.value.copy(G.es);
  u.uBox.value.set(G.amin, G.amax, G.smin, G.smax);
  u.uT.value = clk; u.uRain.value = Math.max(W.rain, 0.02); u.uWet.value = wetGlass; u.uDry.value = dryT;
  u.uOn.value = mode ? 1 : 0; if (mode) { u.uP.value = mode.P; u.uD.value = mode.D; }
  WIPE.forEach(function (wp, i) { u.uPiv.value[i].set(wp.a, wp.s, wp.len); });
  var auto = r.autoClear; r.autoClear = false;
  r.render(oscene, ortho);
  r.autoClear = auto; r.setRenderTarget(prevT);
});
S.on("stop", function () {
  WIPE.forEach(function (w) { if (w.g && w.g.parent) w.g.parent.remove(w.g); });
  if (frameTex) frameTex.dispose();
});
