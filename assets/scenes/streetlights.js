// The city's street lamps at night. The drive finds the lamp heads on the city's own poles (their poles are merged into the
// city's meshes, so it finds them by shape) and sends them in "site" as lamps [[x, y, z], ...]. From dusk to dawn each one:
//  - glows: a warm orange halo round the head (sodium-vapour orange)
//  - shows its light cone: a row of soft billboards from the head down to the ground, bigger and fainter as they go down
//  - lights the street: a pool of orange light on the ground under it, and the lamps nearest the camera also light what
//    is under them for real (a few spot lights moved from lamp to lamp as the camera goes)
// All the halos and cones are one draw, the pools one more, so hundreds of lamps cost little.
var THREE = S.THREE;
// the view draws with a logarithmic depth buffer (a city kilometres deep): a shader of ours must write its depth the
// same way, or it is hidden behind everything (or shows through)
function logDepth(m) {
  m.vertexShader = "#include <common>\n#include <logdepthbuf_pars_vertex>\n" + m.vertexShader.replace(/\}\s*$/, "\n#include <logdepthbuf_vertex>\n}");
  m.fragmentShader = "#include <logdepthbuf_pars_fragment>\n" + m.fragmentShader.replace(/void main\(\)\s*\{/, "void main(){\n  #include <logdepthbuf_fragment>\n");
  return m;
}
var COLOR = new THREE.Color("#ff9a3c"), NEAR_LIGHTS = 6, CONE_STEPS = 9;
var built = 0, pts = null, pools = null, spots = [], lamps = [], nightF = 0, toast = null, acc = 0;
function latestSite() {               // the latest "site" the drive sent (it carries the lamps)
  var it = S.stream ? S.stream() : [];
  for (var i = it.length - 1; i >= 0 && i >= it.length - 6000; i--) { var x = it[i]; if (x && x.channel === "site" && x.data) return x.data; }
  return null;
}
function radial(soft) {
  var c = document.createElement("canvas"); c.width = c.height = 128;
  var g = c.getContext("2d"), r = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  if (soft) { r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(0.35, "rgba(255,255,255,0.55)"); r.addColorStop(1, "rgba(255,255,255,0)"); }
  else { r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(0.08, "rgba(255,255,255,0.9)"); r.addColorStop(0.3, "rgba(255,255,255,0.25)"); r.addColorStop(1, "rgba(255,255,255,0)"); }
  g.fillStyle = r; g.fillRect(0, 0, 128, 128);
  var t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
var ptsMat = new THREE.ShaderMaterial({
  uniforms: { map: { value: radial(false) }, color: { value: new THREE.Color().copy(COLOR) }, k: { value: 0 }, scale: { value: 800 }, fNear: { value: 1e5 }, fFar: { value: 2e5 }, mist: { value: 0 } },
  vertexShader: "attribute float size; attribute float alpha; varying float vA; uniform float scale, fNear, fFar, mist;\n" +
    "void main(){ vec4 mv = modelViewMatrix * vec4(position, 1.0); gl_Position = projectionMatrix * mv;\n" +
    // (the haze: a lamp fades out a little beyond where the city does; in fog its halo spreads, wider and softer)
    " float d = -mv.z, hz = 1.0 - smoothstep(fNear, fFar * 1.25, d);\n" +
    " gl_PointSize = clamp(size * (1.0 + 2.2 * mist) * scale / max(0.5, d), 0.0, 1024.0); vA = alpha * hz * (1.0 - 0.45 * mist); }",
  fragmentShader: "uniform sampler2D map; uniform vec3 color; uniform float k; varying float vA;\n" +
    "void main(){ vec4 t = texture2D(map, gl_PointCoord); gl_FragColor = vec4(color * t.a * vA * k, 1.0); }",
  transparent: true, depthWrite: false, depthTest: true, blending: THREE.AdditiveBlending, toneMapped: false
});
logDepth(ptsMat);
var poolMat = new THREE.MeshBasicMaterial({ map: radial(true), color: COLOR.clone(), transparent: true, depthWrite: false,
  blending: THREE.AdditiveBlending, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4, toneMapped: false, opacity: 0 });
function build(list) {
  lamps = list; built = list.length;
  var n = list.length, per = 1 + CONE_STEPS, P = new Float32Array(n * per * 3), SZ = new Float32Array(n * per), AL = new Float32Array(n * per), j = 0;
  list.forEach(function (L) {
    var x = L[0], y = L[1], z = L[2];
    P[3 * j] = x; P[3 * j + 1] = y; P[3 * j + 2] = z - 0.05; SZ[j] = 2.4; AL[j] = 1.0; j++;      // the halo round the head
    for (var s = 1; s <= CONE_STEPS; s++) {                                                      // the cone, down to the ground
      var u = s / CONE_STEPS, zz = z - 0.25 - u * (z - 0.6);
      P[3 * j] = x; P[3 * j + 1] = y; P[3 * j + 2] = zz;
      SZ[j] = 0.7 + u * 0.95 * z;           // wider as it goes down (about the lamp's height across at the ground)
      AL[j] = 0.10 * (1 - 0.75 * u); j++;
    }
  });
  var g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.BufferAttribute(P, 3));
  g.setAttribute("size", new THREE.BufferAttribute(SZ, 1));
  g.setAttribute("alpha", new THREE.BufferAttribute(AL, 1));
  pts = new THREE.Points(g, ptsMat); pts.frustumCulled = false; pts.renderOrder = 5; pts.userData.mine = true;
  S.root.add(pts);
  var pg = new THREE.PlaneGeometry(1, 1);
  pools = new THREE.InstancedMesh(pg, poolMat, n); pools.frustumCulled = false; pools.renderOrder = 4; pools.userData.mine = true;
  var m = new THREE.Matrix4();
  list.forEach(function (L, i) { var d = Math.max(6, 1.6 * L[2]); m.makeScale(d, d, 1); m.setPosition(L[0], L[1], 0.2); pools.setMatrixAt(i, m); });
  pools.instanceMatrix.needsUpdate = true;
  S.root.add(pools);
  for (var k = 0; k < NEAR_LIGHTS; k++) {
    var sp = new THREE.SpotLight(COLOR.getHex(), 0, 32, 1.0, 0.65, 1.3); sp.castShadow = false;
    sp.position.set(0, 0, -100); sp.target.position.set(0, 0, -101);
    S.root.add(sp); S.root.add(sp.target); spots.push(sp);
  }
  if (toast && toast.parentNode) toast.parentNode.removeChild(toast);
  console.log("street lamps: " + n);
}
var camL = new THREE.Vector3();
// The few real spot lights move from lamp to lamp as the camera goes. To avoid any lamp popping on or off, each spot
// keeps its lamp while that lamp stays among the nearest; one that has to move first fades out, moves while dark and
// then fades in at its new lamp. Each spot is also dimmed by distance, so a lamp coming into the set starts faint at
// the edge and brightens as the car approaches.
function placeSpots() {
  if (!lamps.length) return;
  S.camera.getWorldPosition(camL); S.root.worldToLocal(camL);
  var near = lamps.map(function (L, i) { var dx = L[0] - camL.x, dy = L[1] - camL.y; return [dx * dx + dy * dy, i]; })
    .sort(function (a, b) { return a[0] - b[0]; }).slice(0, NEAR_LIGHTS + 1);
  var edge = Math.sqrt(near[Math.min(NEAR_LIGHTS, near.length - 1)][0]) + 1;   // the first lamp left out
  var want = {}; near.slice(0, NEAR_LIGHTS).forEach(function (e) { want[e[1]] = Math.sqrt(e[0]); });
  var held = {};
  spots.forEach(function (sp) {
    var u = sp.userData;
    if (u.lamp != null && want[u.lamp] != null && !held[u.lamp]) { held[u.lamp] = 1; u.goal = 1; }
    else u.goal = 0;                                                  // its lamp left the set: fade out, then move
  });
  spots.forEach(function (sp) {
    var u = sp.userData;
    if (u.goal || u.w > 0.02) return;                                 // still lit or still fading
    for (var i in want) if (!held[i]) {
      held[i] = 1; var L = lamps[i]; u.lamp = +i; u.goal = 1;
      sp.position.set(L[0], L[1], L[2] - 0.1); sp.target.position.set(L[0], L[1], 0); sp.target.updateMatrixWorld();
      break;
    }
  });
  spots.forEach(function (sp) {                                       // distance dimming toward the edge of the set
    var u = sp.userData, d = u.lamp != null ? want[u.lamp] : null;
    u.far = d == null ? 0 : 1 - smoothF(0.55 * edge, edge, d);
  });
}
function smoothF(a, b, x) { var t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); }
function fadeSpots(dt) {
  spots.forEach(function (sp) {
    var u = sp.userData, g = (u.goal || 0) * (u.far == null ? 1 : u.far);
    if (u.w == null) u.w = 0;
    u.w += Math.max(-dt * 0.8, Math.min(dt * 0.6, g - u.w));          // about 1.5 s to fade in, a little faster out
    if (u.w < 0.02 && !u.goal) u.w = 0;
    sp.intensity = 140 * nightF * u.w;
  });
}
S.on("data", function () {});
S.on("step", function (dt) {
  acc += dt || 0.016;
  if (!built) {
    if (acc < 1) return; acc = 0;
    var site = latestSite();
    if (site && site.lamps && site.lamps.length) build(site.lamps);
    else if (site && !site.lamps && !toast && S.el) {
      toast = document.createElement("div");
      toast.style.cssText = "position:absolute;right:10px;bottom:10px;z-index:4;padding:5px 10px;border-radius:8px;background:rgba(10,14,22,.7);color:#e6e9ef;font:12px Inter,system-ui,sans-serif;pointer-events:none";
      toast.textContent = "Street lamps: restart the drive to find them";
      S.el.appendChild(toast);
      setTimeout(function () { if (toast && toast.parentNode) toast.parentNode.removeChild(toast); }, 8000);
    }
    return;
  }
  var day = S.scene.userData.dayF; if (day == null) day = 1;
  var want = 1 - Math.max(0, Math.min(1, (day - 0.25) / 0.45));     // on at dusk, full at night
  nightF += (want - nightF) * Math.min(1, (dt || 0.016) * 0.8);
  var h = (S.renderer.domElement.height || 800);
  ptsMat.uniforms.scale.value = h / (2 * Math.tan((S.camera.fov || 50) * Math.PI / 360));
  ptsMat.uniforms.k.value = nightF * 1.4;
  var Wf = S.scene.userData.weather, fgo = S.scene.fog;
  ptsMat.uniforms.mist.value = Wf ? Math.min(1, (Wf.fog || 0) + 0.3 * (Wf.rain || 0)) : 0;
  if (fgo) { ptsMat.uniforms.fNear.value = fgo.near; ptsMat.uniforms.fFar.value = fgo.far; }
  poolMat.opacity = nightF * 0.55;
  pts.visible = pools.visible = nightF > 0.01;
  if (acc >= 0.3) { acc = 0; placeSpots(); }
  fadeSpots(Math.min(0.1, dt || 0.016));                           // (always present: a light count change recompiles every material)
});
S.on("stop", function () {
  [pts, pools].forEach(function (o) { if (o && o.parent) o.parent.remove(o); });
  spots.forEach(function (sp) { if (sp.parent) sp.parent.remove(sp); if (sp.target.parent) sp.target.parent.remove(sp.target); });
});
