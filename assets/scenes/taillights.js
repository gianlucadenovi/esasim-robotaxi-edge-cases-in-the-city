// The IONIQ 5's rear lamp bar: a band of square "parametric pixel" LEDs across the dark strip under the rear window,
// drawn as a live texture laid on the model's own surface there:
//   position lights (always on): each lamp block shows its outline in pixels, and a thin red line runs under it
//   braking ("car.brake"): the blocks fill in bright red, and two smaller blocks light up toward the middle
//   direction lights ("car.blink" l, r, h): the bottom row under each side's red blocks flashes amber
//   reversing ("car.gear" R): a small block of white pixels just inside the red blocks on each side
// The strip is found on the model at start: rays from behind the car find the dark band of the tailgate and its width,
// and the texture is laid on a ribbon that follows the surface, 4 mm out from it.
var THREE = S.THREE;
var host = null, mesh = null, cv = null, ctx2 = null, tex = null, info = "", tries = 0;
var CW = 1536, CH = 96;
function meshesOf(o) { var out = []; o.traverse(function (m) { if (m.isMesh && !m.userData.mine && m.visible) out.push(m); }); return out; }
function lum(mat) { if (!mat || !mat.color) return 1; var c = mat.color; return 0.2126 * c.r + 0.7152 * c.g + 0.0722 * c.b; }
function find() {
  host = S.root.getObjectByName("car"); if (!host) return false;
  var ms = meshesOf(host); if (ms.length < 20) return false;
  host.updateMatrixWorld(true);
  var rc = new THREE.Raycaster(); rc.camera = S.camera;
  function hit(x, z) {        // from 6 m behind the car (model +y), toward its nose
    var o = host.localToWorld(new THREE.Vector3(x, 6, z)), t = host.localToWorld(new THREE.Vector3(x, -3, z));
    rc.set(o, t.sub(o).normalize()); rc.far = 9;
    var h = rc.intersectObjects(ms, false)[0]; if (!h) return null;
    var p = host.worldToLocal(h.point.clone()), m = Array.isArray(h.object.material) ? h.object.material[h.face.materialIndex] : h.object.material;
    return { y: p.y, obj: h.object, dark: lum(m) < 0.12 || /lamp|light|tail|glass|black|dark/i.test((m && m.name || "") + " " + h.object.name), name: (m && m.name) || h.object.name };
  }
  // the lamp strip: the dark band across the tailgate under the Hyundai badge (the one with the IONIQ 5 lettering), between
  // 0.80 and 1.10 m high, a little off the middle; the rear window's dark glass above it is not it
  var rows = [], ymax = -9;
  for (var z = 0.70; z <= 1.30; z += 0.005) { var h = hit(0.45, z); if (h) { rows.push([z, h]); ymax = Math.max(ymax, h.y); } }
  var bands = [], cur = null;
  rows.forEach(function (r) {
    var ok = r[1].dark && r[1].y > ymax - 0.45;
    if (ok) { if (!cur) { cur = [r[0], r[0]]; bands.push(cur); } cur[1] = r[0]; } else cur = null;
  });
  var best = null;
  bands.forEach(function (bd) { var m = (bd[0] + bd[1]) / 2; if (m > 0.80 && m < 1.10 && bd[1] - bd[0] >= 0.025 && (!best || bd[1] - bd[0] > best[1] - best[0])) best = bd; });
  var z0 = 0.915, z1 = 0.975, src = "default";
  if (best) { z0 = best[0] - 0.0025; z1 = best[1] + 0.0025; src = "found"; }
  if (z1 - z0 > 0.12) { var mm = (z0 + z1) / 2; z0 = mm - 0.06; z1 = mm + 0.06; }
  var zm = (z0 + z1) / 2, xe = 0.3;
  // the bar runs along the whole black band, nearly to the sides of the tailgate: it ends where the band does (the surface
  // is no longer dark there), wherever the band curves
  var h0 = hit(0.3, zm), yref = h0 ? h0.y : ymax;
  for (var x = 0.3; x <= 1.0; x += 0.01) { var hx = hit(x, zm); if (hx && hx.dark && hx.y > yref - 0.30) xe = x; else break; }
  xe = Math.max(0.55, Math.min(0.92, xe - 0.01));
  // the tailgate's seam: the gap between the tailgate and the body, just under the band (a ray there goes deeper into the
  // gap, or meets another part); the gap between each side's two lamp blocks sits on it, as on the real car
  var seam = null, zs = z0 - 0.025, prev = null;
  for (var xs = 0.35; xs <= xe - 0.05; xs += 0.003) {
    var hs = hit(xs, zs);
    if (prev && (!hs || hs.y < prev.y - 0.008 || hs.obj !== prev.obj)) {     // a candidate; the outermost that fits wins
      var uc = (xe - xs) / (2 * xe) - 0.0036 - 0.005; if (uc > 0.05 && uc < 0.2) seam = xs;
    }
    prev = hs || prev;
  }
  if (seam !== null) {
    var us = (xe - seam) / (2 * xe), gap = 0.0036, w = us - gap - 0.005;
    {
      BLOCKS = [[0.005, us - gap], [us + gap, us + gap + w]];
      var e = us + gap + w;
      REV = [e + 0.004, e + 0.040]; MID = [e + 0.046, e + 0.098];
    }
  }
  info = "rear lamps (seam " + (seam === null ? "not found" : seam.toFixed(3) + " m") + ") " + src + ": z " + z0.toFixed(3) + "-" + z1.toFixed(3) + " m, half width " + xe.toFixed(2) + " m; dark bands " + bands.map(function (bd) { return bd[0].toFixed(2) + "-" + bd[1].toFixed(2); }).join(" ");
  // the ribbon on the surface
  var N = 48, pos = [], uv = [], idx = [];
  for (var i = 0; i <= N; i++) {
    var u = i / N, xx = xe - 2 * xe * u;      // u = 0 at the car's left (+x): the left of someone looking at the car's back
    [z0, z1].forEach(function (zz, j) {
      var hh = hit(xx, zz), yy = hh ? hh.y : ymax;
      pos.push(xx, yy + 0.004, zz); uv.push(u, j);
    });
  }
  for (i = 0; i < N; i++) { var a = 2 * i; idx.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); }
  var geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
  geo.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
  geo.setIndex(idx); geo.computeVertexNormals();
  cv = document.createElement("canvas"); cv.width = CW; cv.height = CH; ctx2 = cv.getContext("2d");
  tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 4;
  var mat = new THREE.MeshStandardMaterial({ color: 0x000000, emissive: 0xffffff, emissiveMap: tex, emissiveIntensity: 3.2, roughness: 0.25, metalness: 0, side: THREE.DoubleSide, polygonOffset: true, polygonOffsetFactor: -2 });
  mesh = new THREE.Mesh(geo, mat); mesh.userData.mine = true; mesh.renderOrder = 2;
  host.add(mesh);
  // a soft red glow over each lamp block: faint with the position lights, strong while braking
  glows = [];
  [0, 1].forEach(function (side) {
    BLOCKS.concat([MID]).forEach(function (b, k) {
      var uc = (b[0] + b[1]) / 2; if (side === 1) uc = 1 - uc;
      var xx = xe - 2 * xe * uc, zz = (z0 + z1) / 2, hh = hit(xx, zz), yy = (hh ? hh.y : ymax) + 0.03;
      var sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: GLOWT, color: 0xff2a14, transparent: true, opacity: 0,
        blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }));
      sp.position.set(xx, yy, zz); sp.renderOrder = 6; sp.userData.mine = true; sp.userData.mid = k === 2;
      host.add(sp); glows.push(sp);
    });
  });
  return true;
}
// the pixel layout, in fractions of the bar's width (left half; the right half mirrors it)
var P = 0.0072;                               // one pixel's pitch, as a fraction of the width
var BLOCKS = [[0.005, 0.135], [0.142, 0.262]];  // the two lamp blocks on each side
var MID = [0.308, 0.360];                     // the small brake block toward the middle (2 rows)
var REV = [0.266, 0.302];                     // the reversing lamp: white pixels just inside the red blocks (2 rows)
function px(g, u, row, col) { var x = u * CW, w = P * CW, y = 8 + row * ((CH - 22) / 5); g.fillStyle = col; g.fillRect(x + 1.5, y + 1.5, w - 3, (CH - 22) / 5 - 3); }
function draw(brake, bl, br, flash, rev) {
  var g = ctx2; g.fillStyle = "#050505"; g.fillRect(0, 0, CW, CH);
  var DIM = "#b0140a", RED = "#ff3a22", OFF = "#141414", AMB = "#ffa21a";   // position: clearly lit; brake: full and brighter
  [0, 1].forEach(function (side) {             // 0: the left of the bar (car's left), 1: the right
    var on = side === 0 ? bl : br;
    function U(u) { return side === 0 ? u : 1 - u - P; }
    BLOCKS.forEach(function (b) {
      var n = Math.floor((b[1] - b[0]) / P);
      for (var c = 0; c < n; c++) for (var r = 0; r < 5; r++) {
        var u = b[0] + c * P, col;
        if (r === 4) col = on && flash ? AMB : OFF;                       // the direction light row
        else if (brake) col = RED;                                         // all the block
        else col = (r === 0 || r === 3 || c === 0 || c === n - 1) ? DIM : OFF;  // its outline
        px(g, U(u), r, col);
      }
      // the thin line under the block
      g.fillStyle = brake ? "#ff3a22" : "#b0140a"; var x0 = U(b[0]) * CW, x1 = U(b[0] + n * P) * CW;
      g.fillRect(Math.min(x0, x1), CH - 9, Math.abs(x1 - x0), 3);
    });
    var nm = Math.floor((MID[1] - MID[0]) / P);
    for (var c2 = 0; c2 < nm; c2++) for (var r2 = 1; r2 < 3; r2++) px(g, U(MID[0] + c2 * P), r2, brake ? RED : OFF);
    var nr = Math.floor((REV[1] - REV[0]) / P);
    for (var c3 = 0; c3 < nr; c3++) for (var r4 = 1; r4 < 3; r4++) px(g, U(REV[0] + c3 * P), r4, rev ? "#ffffff" : OFF);
  });
  // the middle: dark pixels behind the badge
  for (var u2 = 0.36; u2 < 0.64; u2 += P) for (var r3 = 0; r3 < 5; r3++) px(g, u2, r3, "#121212");
  tex.needsUpdate = true;
}
var glows = [], glowW = 0, hostS = new THREE.Vector3(), camH = new THREE.Vector3();
var GLOWT = (function () {
  var c = document.createElement("canvas"); c.width = c.height = 128;
  var g = c.getContext("2d"), r = g.createRadialGradient(64, 64, 0, 64, 64, 64);
  r.addColorStop(0, "rgba(255,255,255,1)"); r.addColorStop(0.2, "rgba(255,255,255,0.6)"); r.addColorStop(0.5, "rgba(255,255,255,0.15)"); r.addColorStop(1, "rgba(255,255,255,0)");
  g.fillStyle = r; g.fillRect(0, 0, 128, 128);
  var t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t;
})();
var last = "", shown = false, lastT = null, lastV = 0, decel = 0;
S.on("step", function () {
  if (!mesh) { if (tries++ % 30 === 0) find(); if (!mesh) return; }
  if (!shown && info) { shown = true; console.log(info); }
  // the stop lamps: when the car brakes, that is, when it slows down by more than about 0.6 m/s2 with the brake (or the
  // motor's regeneration) on, or holds still on the brake; light regeneration while coasting does not light them
  var kmh = Math.abs(+S.value("car.kmh") || 0), now = S.time() || 0;
  if (lastT !== null && now > lastT) { var a = (lastV - kmh) / 3.6 / (now - lastT); decel += (a - decel) * Math.min(1, (now - lastT) * 4); }
  lastT = now; lastV = kmh;
  var onBrake = +S.value("car.brake") > 0.5;
  var brake = onBrake && (decel > 0.6 || kmh < 0.5), b = String(S.value("car.blink") || ""), flash = (now * 1.5) % 1 < 0.5;
  if (mesh) mesh.material.emissiveIntensity = brake ? 4.2 : 2.6;
  var bl = b === "l" || b === "h", br = b === "r" || b === "h";
  var rev = String(S.value("car.gear") || "") === "R";
  var key = (brake ? 1 : 0) + "" + (bl ? 1 : 0) + (br ? 1 : 0) + (flash ? 1 : 0) + (rev ? 1 : 0);
  if (key !== last) { last = key; draw(brake, bl, br, flash, rev); }
  // the glow: eases up when the brakes come on (stronger the harder the car slows), eases back when they are released;
  // seen from behind the car, fading away as the camera goes round to its sides and front
  if (glows.length) {
    var want = brake ? 0.65 + 0.35 * Math.min(1, Math.max(0, decel) / 3) : 0.16;
    var dt = Math.min(0.1, Math.max(0, now - (glowT || now))); glowT = now;
    glowW += (want - glowW) * Math.min(1, dt * (want > glowW ? 12 : 5));
    var host = mesh.parent; host.getWorldScale(hostS);
    S.camera.getWorldPosition(camH); host.worldToLocal(camH);
    glows.forEach(function (sp) {
      var dx = camH.x - sp.position.x, dy = camH.y - sp.position.y, dz = camH.z - sp.position.z;
      var f = dy / (Math.hypot(dx, dy, dz) || 1);                    // 1 straight behind the car (model +y)
      var t = Math.max(0, Math.min(1, (f + 0.1) / 0.6)); t = t * t * (3 - 2 * t);
      var w = sp.userData.mid ? (brake ? glowW : 0) : glowW;
      sp.material.opacity = 0.85 * w * t;
      var size = (sp.userData.mid ? 0.45 : 0.7) * (0.6 + 0.6 * w) / (hostS.x || 1);
      sp.scale.set(size, size, 1); sp.visible = sp.material.opacity > 0.005;
    });
  }
});
var glowT = null;
S.on("stop", function () { glows.forEach(function (g) { if (g.parent) g.parent.remove(g); }); if (mesh && mesh.parent) mesh.parent.remove(mesh); });
