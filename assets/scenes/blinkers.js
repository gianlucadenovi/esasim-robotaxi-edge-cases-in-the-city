// The robotaxi's front lamps and direction lights, drawn on the model's own lamps (no added bulbs):
//  - the headlamps: two U-shaped position lights in each (always on), the beam pixels inside them (lit from dusk to dawn,
//    with two spot lights on the road), and the direction light, an orange rectangle between the two U's
//  - the side repeaters: the model's own white strips along the bottom of the door mirrors, bright amber with a glow
//  both flash about 1.5 times a second on the side the car turns to ("car.blink": l, r, or h for both: the hazard lights)
//  - looking at the lit headlamps from the front gives a lens flare (a glow, a horizontal streak and ghosts toward the
//    middle of the picture), stronger the more straight on and the darker it is
// The lamp surfaces are found on the model at start: rays from in front of the car find the dark band of the headlamp
// glass and its width, and the mirror housings' fronts; the lit pixels are a live texture on ribbons laid 4 mm out from it.
// The car's frame: x to its left, y to its back, z up; the nose is at y = -2.3.
var THREE = S.THREE;
var host = null, ms = [], tries = 0, info = "", built = false;
var sides = [], reps = [], heads = [], AMBER = "#ffa21a", AMB_DIM = new THREE.Color("#ff8a00");
var GLOWT = (function () {
  var c = document.createElement("canvas"); c.width = c.height = 64; var g = c.getContext("2d"), r = g.createRadialGradient(32, 32, 0, 32, 32, 32);
  r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(0.3, "rgba(255,255,255,0.5)"); r.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = r; g.fillRect(0, 0, 64, 64); var t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
})();
function lum(m) { if (!m || !m.color) return 1; var c = m.color; return 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b; }
var rc = new THREE.Raycaster();
function hitFront(x, z) {         // from 6 m in front of the car toward its back
  var o = host.localToWorld(new THREE.Vector3(x, -6, z)), t = host.localToWorld(new THREE.Vector3(x, 3, z));
  rc.set(o, t.sub(o).normalize()); rc.far = 9; rc.camera = S.camera;
  var h = rc.intersectObjects(ms, false)[0]; if (!h) return null;
  var p = host.worldToLocal(h.point.clone()), m = Array.isArray(h.object.material) ? h.object.material[h.face.materialIndex] : h.object.material;
  return { y: p.y, lum: lum(m), dark: lum(m) < 0.15 || /lamp|light|lens|glass|chrome|black/i.test(((m && m.name) || "") + " " + h.object.name) };
}
function ribbon(cols, zA, zB, xs, push) {    // a strip on the surface: columns at xs, from zA to zB, `push` m out in front
  var pos = [], uv = [], idx = [];
  var lastY = [null, null];
  xs.forEach(function (x, i) {
    [zA, zB].forEach(function (z, j) {
      var h = hitFront(x, z), y = h ? h.y : lastY[j];
      if (y === null) { for (var k = i + 1; k < xs.length && y === null; k++) { var h2 = hitFront(xs[k], z); if (h2) y = h2.y; } if (y === null) y = -2.25; }
      lastY[j] = y; pos.push(x, y - push, z); uv.push(i / (xs.length - 1), j);
    });
  });
  for (var i = 0; i < xs.length - 1; i++) { var a = 2 * i; idx.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); }
  var g = new THREE.BufferGeometry();
  g.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
  g.setIndex(idx); g.computeVertexNormals(); return g;
}
function canvasTex(w, h) {
  var c = document.createElement("canvas"); c.width = w; c.height = h;
  var t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; return { c: c, g: c.getContext("2d"), t: t };
}
function lampMat(tex) {
  return new THREE.MeshStandardMaterial({ color: 0x000000, emissive: 0xffffff, emissiveMap: tex, emissiveIntensity: 3, roughness: 0.2, metalness: 0,
    side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -2 });
}
function build() {
  host = S.root.getObjectByName("car"); if (!host) return false;
  ms = []; var glass = [];
  host.traverse(function (o) {
    if (!o.isMesh) return;
    var nm = o.name + " " + ((o.material && o.material.name) || "");
    if (/mirror/i.test(nm)) glass.push(o);
    if (!o.userData.mine && o.visible) ms.push(o);
  });
  if (ms.length < 20) return false;
  host.updateMatrixWorld(true);
  // ---- the headlamps: the dark band of glass at the front corners, between 0.68 and 0.95 m up
  var ymin = 9, rows = [];
  for (var z = 0.66; z <= 0.96; z += 0.004) { var h = hitFront(0.68, z); if (h) { rows.push([z, h]); ymin = Math.min(ymin, h.y); } }
  var bands = [], cur = null;
  rows.forEach(function (r) { var ok = r[1].dark && r[1].y < ymin + 0.35; if (ok) { if (!cur) { cur = [r[0], r[0]]; bands.push(cur); } cur[1] = r[0]; } else cur = null; });
  var best = null;
  bands.forEach(function (b) { var m = (b[0] + b[1]) / 2; if (m > 0.70 && m < 0.92 && b[1] - b[0] >= 0.02 && (!best || b[1] - b[0] > best[1] - best[0])) best = b; });
  var z0 = 0.765, z1 = 0.835, src = "default";
  if (best) { z0 = best[0]; z1 = best[1]; src = "found"; }
  if (z1 - z0 > 0.10) { var mz = (z0 + z1) / 2; z0 = mz - 0.05; z1 = mz + 0.05; }
  var zm = (z0 + z1) / 2, h0 = hitFront(0.55, zm), yref = h0 ? h0.y : ymin, xo = 0.6;
  for (var x = 0.55; x <= 0.92; x += 0.01) { var hx = hitFront(x, zm); if (hx && hx.y < yref + 0.08) xo = x; else break; }
  xo = Math.max(0.66, Math.min(0.86, xo - 0.015));
  var xi = Math.max(0.45, xo - 0.30);
  // the headlamp goes on past that, round the corner: its outer unit (the box at the corner); the band ends where the
  // surface is no longer the dark glass
  var xb = xo;
  for (var x2 = xo + 0.01; x2 <= Math.min(1.0, xo + 0.40); x2 += 0.01) { var h2 = hitFront(x2, zm); if (h2 && (h2.dark || h2.lum < 0.75) && h2.y < yref + 0.45) xb = x2; else if (x2 - xb > 0.06) break; }
  if (xb - xo < 0.10) xb = Math.min(0.95, xo + 0.20);
  var split = (xo - xi) / (xb - xi);          // where the inner part ends, as a fraction of the whole lamp
  info = "front lamps " + src + ": z " + z0.toFixed(3) + "-" + z1.toFixed(3) + ", x " + xi.toFixed(2) + "-" + xo.toFixed(2) + "-" + xb.toFixed(2);
  [1, -1].forEach(function (sg) {             // 1: the car's left, -1: its right
    var xs = []; for (var i = 0; i <= 28; i++) xs.push(sg * (xi + (xb - xi) * i / 28));
    var ct = canvasTex(512, 64), mesh = new THREE.Mesh(ribbon(28, z0, z1, xs, 0.004), lampMat(ct.t));
    mesh.userData.mine = true; mesh.renderOrder = 2; host.add(mesh);
    sides.push({ side: sg > 0 ? "l" : "r", ct: ct, mesh: mesh, split: split, centre: new THREE.Vector3(sg * (xi + xb) / 2, (h0 ? h0.y : -2.25) - 0.01, zm), key: "" });
  });
  // ---- the side repeaters: the model's own light strips along the bottom of each door mirror's housing (white parts
  // right by the mirror glass); they turn bright amber with a glow when flashing. Their materials are copied first, so
  // nothing else on the car that shares them lights up.
  var inv = new THREE.Matrix4().copy(host.matrixWorld).invert();
  ["l", "r"].forEach(function (sd) {
    var bb = new THREE.Box3(), n = 0;
    glass.forEach(function (m) { var b = new THREE.Box3().setFromObject(m).applyMatrix4(inv), c = b.getCenter(new THREE.Vector3()); if (sd === "l" ? c.x > 0.6 : c.x < -0.6) { bb.union(b); n++; } });
    if (!n) return;
    var zone = bb.clone().expandByScalar(0.14), found = [];
    ms.forEach(function (o) {
      if (glass.indexOf(o) >= 0 || Array.isArray(o.material)) return;
      var b = new THREE.Box3().setFromObject(o).applyMatrix4(inv), sz = b.getSize(new THREE.Vector3());
      if (!zone.containsBox(b) || Math.max(sz.x, sz.y, sz.z) > 0.4) return;
      if (lum(o.material) < 0.55) return;                       // the strip is light (white or silver) on the dark housing
      found.push(o);
    });
    found.forEach(function (o) {
      var m = o.material.clone(); m.emissive = new THREE.Color(AMBER); m.emissiveIntensity = 0; o.material = m;
      var gl = new THREE.Sprite(new THREE.SpriteMaterial({ map: GLOWT, color: 0xff9a1a, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false, opacity: 0 }));
      var c = new THREE.Box3().setFromObject(o).applyMatrix4(inv).getCenter(new THREE.Vector3());
      gl.position.copy(c); gl.scale.set(0.28, 0.16, 1); gl.renderOrder = 5; gl.userData.mine = true; host.add(gl);
      reps.push({ side: sd, mesh: o, white: m.color.clone(), glow: gl });
    });
    info += "; " + sd + " mirror strip: " + found.length + " part(s)";
  });
  // ---- the headlights' light on the road
  sides.forEach(function (s) {
    var sp = new THREE.SpotLight(0xfff2dc, 0, 80, 0.42, 0.55, 1.3);
    sp.position.copy(s.centre); sp.target.position.set(s.centre.x * 1.6, -22, -0.6);
    host.add(sp); host.add(sp.target); heads.push(sp);
  });
  built = true; console.log(info);
  return true;
}
// one headlamp, as on the IONIQ 5 (u = 0 at its inner end, toward the grille; u = 1 at its outer end, toward the fender):
//  - two U-shaped rectangles of light with no top side, the inner and the outer: the position / daytime running lights,
//    always on, bright white
//  - inside each U, the beam: a block of square pixels, dark by day, lit bright white from dusk to dawn (the headlights)
//  - between the two U's, the direction light: an orange rectangle that flashes
//  - all of it behind the dark glass, with its fine square grid
function paint(s, nightOn, blink) {
  var g = s.ct.g, W = 512, H = 64; g.clearRect(0, 0, W, H);
  g.fillStyle = "#070708"; g.fillRect(0, 0, W, H);
  g.strokeStyle = "#17181b"; g.lineWidth = 1;                     // the glass's fine square grid
  for (var gx = 0; gx <= W; gx += 4) { g.beginPath(); g.moveTo(gx + 0.5, 0); g.lineTo(gx + 0.5, H); g.stroke(); }
  for (var gy = 0; gy <= H; gy += 4) { g.beginPath(); g.moveTo(0, gy + 0.5); g.lineTo(W, gy + 0.5); g.stroke(); }
  var top = 0.14 * H, bot = 0.86 * H, th = 0.10 * H;
  function U(u0, u1) {
    var x0 = u0 * W, x1 = u1 * W;
    // the beam inside: square pixels
    var ix0 = x0 + th + 2, ix1 = x1 - th - 2, iy0 = top + 3, iy1 = bot - th - 2, p = 5;
    for (var y = iy0; y + p <= iy1 + 0.5; y += p) for (var x = ix0; x + p <= ix1 + 0.5; x += p) {
      g.fillStyle = nightOn ? "#ffffff" : "#1c1d21"; g.fillRect(x + 0.8, y + 0.8, p - 1.6, p - 1.6);
    }
    // the U of the position light: the two sides and the bottom, no top
    g.fillStyle = "#ffffff";
    g.fillRect(x0, top, th, bot - top); g.fillRect(x1 - th, top, th, bot - top); g.fillRect(x0, bot - th, x1 - x0, th);
  }
  // one U on each of the lamp's two units (the inner one and the outer one at the corner), the direction light between
  var sp = Math.max(0.35, Math.min(0.75, s.split || 0.6)), gapW = Math.min(0.16, (1 - sp) * 0.45);
  U(0.03, sp - 0.02);
  U(sp + gapW, 0.97);
  g.fillStyle = blink ? "#ffa21a" : "#2a2218";
  g.fillRect((sp + 0.012) * W, 0.28 * H, (gapW - 0.024) * W, 0.46 * H);
  s.ct.t.needsUpdate = true;
}
// ---- the lens flare of the headlamps, drawn over the picture
var flare = new THREE.Scene(), ortho = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1), flares = [];
function tex(kind) {
  var c = document.createElement("canvas"); c.width = kind === "streak" ? 256 : 128; c.height = kind === "streak" ? 32 : 128;
  var g = c.getContext("2d");
  if (kind === "streak") { var lg = g.createLinearGradient(0, 0, 256, 0); lg.addColorStop(0, "rgba(255,255,255,0)"); lg.addColorStop(0.5, "rgba(255,255,255,1)"); lg.addColorStop(1, "rgba(255,255,255,0)"); g.fillStyle = lg; g.fillRect(0, 0, 256, 32); var vg = g.createLinearGradient(0, 0, 0, 32); vg.addColorStop(0, "rgba(0,0,0,1)"); vg.addColorStop(0.5, "rgba(0,0,0,0)"); vg.addColorStop(1, "rgba(0,0,0,1)"); g.globalCompositeOperation = "destination-out"; g.fillStyle = vg; g.fillRect(0, 0, 256, 32); }
  else { var r = g.createRadialGradient(64, 64, 0, 64, 64, 64);
    if (kind === "ring") { r.addColorStop(0, "rgba(255,255,255,0)"); r.addColorStop(0.75, "rgba(255,255,255,0)"); r.addColorStop(0.87, "rgba(255,255,255,0.5)"); r.addColorStop(1, "rgba(255,255,255,0)"); }
    else { r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(0.15, "rgba(255,255,255,0.75)"); r.addColorStop(0.45, "rgba(255,255,255,0.15)"); r.addColorStop(1, "rgba(255,255,255,0)"); }
    g.fillStyle = r; g.fillRect(0, 0, 128, 128); }
  var t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
}
var FT = { glow: tex("glow"), streak: tex("streak"), ring: tex("ring") };
function piece(kind, at, sx, sy, col, k) {
  var m = new THREE.Sprite(new THREE.SpriteMaterial({ map: FT[kind], color: col, transparent: true, blending: THREE.AdditiveBlending, depthTest: false, depthWrite: false, toneMapped: false, opacity: 0 }));
  m.userData = { at: at, sx: sx, sy: sy, k: k }; flare.add(m); return m;
}
[0, 1].forEach(function () {
  flares.push([piece("glow", 0, 0.30, 0.30, 0xfff6ea, 0.9), piece("streak", 0, 1.6, 0.05, 0xcfe0ff, 0.55),
    piece("ring", 0.6, 0.12, 0.12, 0x9fc7ff, 0.25), piece("glow", 1.2, 0.05, 0.05, 0xffe0b0, 0.3), piece("ring", 1.6, 0.22, 0.22, 0xc9a8ff, 0.15)]);
});
var tmpV = new THREE.Vector3(), fwd = new THREE.Vector3(), camP = new THREE.Vector3(), vis = [0, 0], occT = 0, occ = [false, false];
var occRc = new THREE.Raycaster();
var night = 0, headLevel = 0;
S.on("step", function (dt) {
  if (!built) { if (tries++ % 30 === 0) build(); if (!built) return; }
  var b = String(S.value("car.blink") || ""), on = ((S.time() || 0) * 1.5) % 1 < 0.5;
  night = 1 - (S.scene.userData.dayF === undefined ? 1 : S.scene.userData.dayF);
  headLevel = Math.max(0, Math.min(1, (night - 0.2) / 0.5));
  var nightOn = headLevel > 0.5;
  sides.forEach(function (s) {
    var bl = on && (b === s.side || b === "h"), key = (nightOn ? 1 : 0) + "" + (bl ? 1 : 0);
    if (key !== s.key) { s.key = key; paint(s, nightOn, bl); }
    s.mesh.material.emissiveIntensity = nightOn ? 4.5 : 3.5;
  });
  reps.forEach(function (r) {
    var lit = on && (b === r.side || b === "h");
    r.mesh.material.emissiveIntensity = lit ? 7 : 0;
    if (r.mesh.material.color) r.mesh.material.color.copy(lit ? AMB_DIM : r.white);
    r.glow.material.opacity = lit ? 0.9 : 0;
  });
  heads.forEach(function (h) { h.intensity = 260 * headLevel; });
  occT += dt || 0.016;
  if (occT > 0.1 && headLevel > 0.02) {       // is a headlamp hidden from the camera by the car itself? (10 times a second)
    occT = 0; S.camera.getWorldPosition(camP);
    sides.forEach(function (s, i) {
      var p = host.localToWorld(tmpV.copy(s.centre)), d = camP.distanceTo(p);
      occRc.set(camP, p.clone().sub(camP).normalize()); occRc.far = d - 0.06;
      occ[i] = occRc.intersectObjects(ms, false).length > 0;
    });
  }
});
S.on("draw", function () {               // after the picture (look.js draws it first): the flare on top
  if (!built || headLevel < 0.02) return;
  var cam = S.camera, any = false;
  fwd.set(0, -1, 0).transformDirection(host.matrixWorld);
  S.camera.getWorldPosition(camP);
  var asp = cam.aspect; ortho.left = -asp; ortho.right = asp; ortho.top = 1; ortho.bottom = -1; ortho.updateProjectionMatrix();
  sides.forEach(function (s, i) {
    var p = host.localToWorld(tmpV.copy(s.centre)), toCam = camP.clone().sub(p), dist = toCam.length(); toCam.normalize();
    var facing = fwd.dot(toCam), sp = p.clone().project(cam);
    var want = facing > 0.15 && sp.z < 1 && Math.abs(sp.x) < 1.1 && Math.abs(sp.y) < 1.1 && !occ[i] ? Math.pow((facing - 0.15) / 0.85, 1.5) : 0;
    vis[i] += (want - vis[i]) * 0.3;
    var k = vis[i] * headLevel * Math.min(1, 18 / Math.max(dist, 1));      // fainter far away
    var sx = sp.x * asp, sy = sp.y;
    flares[i].forEach(function (m) {
      var a = m.userData.at, sc = 0.4 + 0.6 * Math.min(1, 10 / Math.max(dist, 1));
      m.position.set(sx * (1 - a), sy * (1 - a), -0.5); m.scale.set(m.userData.sx * sc * (a === 0 ? 1.4 : 1), m.userData.sy * sc * (a === 0 ? 1.4 : 1), 1);
      m.material.opacity = k * m.userData.k; m.visible = k > 0.01;
    });
    if (k > 0.01) any = true;
  });
  if (!any) return;
  var r = S.renderer, ac = r.autoClear; r.autoClear = false; r.render(flare, ortho); r.autoClear = ac;
});
S.on("stop", function () {
  sides.forEach(function (s) { if (s.mesh.parent) s.mesh.parent.remove(s.mesh); });
  reps.forEach(function (r) { if (r.glow.parent) r.glow.parent.remove(r.glow); });
  heads.forEach(function (h) { if (h.parent) h.parent.remove(h); if (h.target.parent) h.target.parent.remove(h.target); });
});
