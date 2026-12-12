// The city's pieces, prepared for fast drawing without changing how they look:
//  1. the trees' leaves drawn cut out (alpha test) instead of blended: no white rim round each leaf card
//  2. the meshes of each piece merged: every mesh is a separate draw call for the processor, and the city has thousands
//     (each drawn again for the shadows). Meshes with the same material are joined into one, in blocks of 80 x 80 m so the
//     view still skips the blocks out of sight. Same triangles, same materials, same places: the picture is unchanged.
//     Done a little each frame after loading, so the page never freezes; the joined meshes replace the originals at once.
//  3. the procedural block used four more times: copies that share its (merged) geometry and textures
var COPIES = [   // [x, y, z, turn about the vertical, degrees]
  [-259.8, 0, 0, 180], [-239.9, -240, 0.002, 0], [0, -240, 0.006, 180], [259.8, -240, 0.010, 0]
];
var THREE = S.THREE, PIECES = ["tile_n", "tile_ne"], CHUNK = 80;
var MERGE = false;     // off: joining the meshes took more memory than the page could hold (the tab crashed); to redo in a lighter way
var state = {}, made = [], copied = false, info = [];
function loaded(id) {
  var t = S.root.getObjectByName(id); if (!t) return null;
  var n = 0; t.traverse(function (o) { if (o.isMesh) n++; }); return n >= 20 ? t : null;
}
// ---- 1. leaves
function fixFoliage(root) {
  root.traverse(function (o) {
    if (!o.isMesh || !o.material) return;
    [].concat(o.material).forEach(function (m) {
      if (m.userData.leafDone) return;
      var nm = (m.name || "") + " " + (o.name || "");
      var leafy = /leaf|leaves|foliage|tree|plant|bush|hedge|grass|ivy|branch/i.test(nm), glass = /glass|window|water/i.test(nm);
      if (!(m.map && !glass && (leafy || m.alphaTest > 0 || (m.transparent && m.opacity >= 0.99)))) return;
      m.userData.leafDone = true;
      m.alphaTest = 0.5; m.transparent = false; m.depthWrite = true; m.opacity = 1;
      m.side = THREE.DoubleSide; if (m.map) m.map.premultiplyAlpha = false; m.needsUpdate = true;
    });
  });
}
// ---- 2. merging
function sig(g) { return ["normal", "uv", "uv1", "color"].map(function (a) { return g.attributes[a] ? (a + g.attributes[a].itemSize) : ""; }).join("|"); }
function start(id, root) {
  root.updateMatrixWorld(true);
  var inv = new THREE.Matrix4().copy(root.matrixWorld).invert(), list = [];
  root.traverse(function (o) {
    if (!o.isMesh || o.isSkinnedMesh || o.isInstancedMesh || !o.geometry || !o.geometry.attributes.position) return;
    if (o.geometry.morphAttributes && Object.keys(o.geometry.morphAttributes).length) return;
    if (o.material && [].concat(o.material).some(function (m) { return m.transparent; })) return;   // blended glass keeps its own sorting
    list.push(o);
  });
  state[id] = { root: root, inv: inv, list: list, i: 0, groups: {}, phase: "collect", meshes: list.length, keys: null, k: 0, out: [] };
}
function addPart(st, o, g, mat, start_, count) {
  var M = new THREE.Matrix4().multiplyMatrices(st.inv, o.matrixWorld), N = new THREE.Matrix3().getNormalMatrix(M);
  var pos = g.attributes.position, idx = g.index;
  // which block: the part's middle, in the piece's frame
  var bb = g.boundingBox || (g.computeBoundingBox(), g.boundingBox), c = bb.getCenter(new THREE.Vector3()).applyMatrix4(M);
  var key = mat.uuid + "#" + sig(g) + "#" + Math.floor(c.x / CHUNK) + "," + Math.floor(c.y / CHUNK) + "," + Math.floor(c.z / CHUNK);
  var G = st.groups[key] || (st.groups[key] = { mat: mat, sig: sig(g), parts: [], nv: 0, ni: 0, shadow: o.castShadow, recv: o.receiveShadow });
  G.parts.push({ g: g, M: M, N: N, s: start_, n: count });
  G.nv += pos.count; G.ni += count;
}
function collect(st, budget) {
  var t0 = performance.now();
  while (st.i < st.list.length && performance.now() - t0 < budget) {
    var o = st.list[st.i++], g = o.geometry, mats = [].concat(o.material);
    var total = g.index ? g.index.count : g.attributes.position.count;
    if (Array.isArray(o.material) && g.groups.length) g.groups.forEach(function (gr) { var m = mats[gr.materialIndex]; if (m) addPart(st, o, g, m, gr.start, Math.min(gr.count, total - gr.start)); });
    else addPart(st, o, g, mats[0], 0, total);
  }
  return st.i >= st.list.length;
}
var v3 = new THREE.Vector3();
function build(G) {                 // one merged geometry from the group's parts (each part's vertices once; its triangles' indices)
  var sg = G.sig.split("|");
  var useN = sg[0] === "normal3", useUV = sg[1] === "uv2", useUV1 = sg[2] === "uv12", useC = sg[3] !== "";
  var cs = useC ? +sg[3].replace("color", "") : 0;
  var P = new Float32Array(G.nv * 3), Nn = useN ? new Float32Array(G.nv * 3) : null, U = useUV ? new Float32Array(G.nv * 2) : null;
  var U1 = useUV1 ? new Float32Array(G.nv * 2) : null, C = useC ? new Float32Array(G.nv * cs) : null;
  var I = G.nv > 65535 ? new Uint32Array(G.ni) : new Uint16Array(G.ni), vo = 0, io = 0, seen = new Map();
  G.parts.forEach(function (p) {
    var g = p.g, a = g.attributes, n = a.position.count, base;
    var k = g.uuid + ":" + p.M.elements.join(",");          // the same mesh split by material: its vertices once per group
    if (seen.has(k)) base = seen.get(k);
    else {
      base = vo; seen.set(k, base);
      for (var i = 0; i < n; i++) {
        v3.fromBufferAttribute(a.position, i).applyMatrix4(p.M); P[3 * (vo + i)] = v3.x; P[3 * (vo + i) + 1] = v3.y; P[3 * (vo + i) + 2] = v3.z;
        if (Nn) { v3.fromBufferAttribute(a.normal, i).applyMatrix3(p.N).normalize(); Nn[3 * (vo + i)] = v3.x; Nn[3 * (vo + i) + 1] = v3.y; Nn[3 * (vo + i) + 2] = v3.z; }
        if (U) { U[2 * (vo + i)] = a.uv.getX(i); U[2 * (vo + i) + 1] = a.uv.getY(i); }
        if (U1) { U1[2 * (vo + i)] = a.uv1.getX(i); U1[2 * (vo + i) + 1] = a.uv1.getY(i); }
        if (C) { C[cs * (vo + i)] = a.color.getX(i); C[cs * (vo + i) + 1] = a.color.getY(i); C[cs * (vo + i) + 2] = a.color.getZ(i); if (cs === 4) C[cs * (vo + i) + 3] = a.color.getW(i); }
      }
      vo += n;
    }
    var flip = p.M.determinant() < 0;                       // a mirrored part: its triangles turned so they still face out
    for (var j = 0; j < p.n; j += 3) {
      var i0 = g.index ? g.index.getX(p.s + j) : p.s + j, i1 = g.index ? g.index.getX(p.s + j + 1) : p.s + j + 1, i2 = g.index ? g.index.getX(p.s + j + 2) : p.s + j + 2;
      I[io++] = base + i0; I[io++] = base + (flip ? i2 : i1); I[io++] = base + (flip ? i1 : i2);
    }
  });
  var out = new THREE.BufferGeometry();
  out.setAttribute("position", new THREE.BufferAttribute(vo < G.nv ? P.slice(0, vo * 3) : P, 3));
  if (Nn) out.setAttribute("normal", new THREE.BufferAttribute(vo < G.nv ? Nn.slice(0, vo * 3) : Nn, 3));
  if (U) out.setAttribute("uv", new THREE.BufferAttribute(vo < G.nv ? U.slice(0, vo * 2) : U, 2));
  if (U1) out.setAttribute("uv1", new THREE.BufferAttribute(vo < G.nv ? U1.slice(0, vo * 2) : U1, 2));
  if (C) out.setAttribute("color", new THREE.BufferAttribute(vo < G.nv ? C.slice(0, vo * cs) : C, cs));
  out.setIndex(new THREE.BufferAttribute(io < I.length ? I.slice(0, io) : I, 1));
  out.computeBoundingBox(); out.computeBoundingSphere();
  var m = new THREE.Mesh(out, G.mat); m.castShadow = true; m.receiveShadow = true; m.name = "merged";
  return m;
}
function finish(id, st) {           // the joined meshes in, the originals out, all in one frame
  var olds = st.list, root = st.root;
  st.out.forEach(function (m) { root.add(m); });
  var geos = new Set();
  olds.forEach(function (o) { if (o.parent) o.parent.remove(o); geos.add(o.geometry); });
  root.traverse(function (o) { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });   // (the few left as they were: glass)
  geos.forEach(function (g) { g.dispose(); });
  info.push(id + ": " + st.meshes + " meshes joined into " + st.out.length);
  console.log("city merge: " + info[info.length - 1]);
}
function work() {                   // a slice of the work each frame (about 12 ms)
  for (var n = 0; n < PIECES.length; n++) {
    var id = PIECES[n], st = state[id];
    if (st === "done") continue;
    if (!st) {
      var r = loaded(id);
      if (!r) { if (waited > 90) { state[id] = "done"; continue; } return false; }   // a piece that never loads: go on without it
      fixFoliage(r);
      if (!MERGE) { state[id] = "done"; r.traverse(function (o) { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } }); continue; }
      start(id, r); return false;
    }
    if (st.phase === "collect") { if (collect(st, 12)) { st.phase = "build"; st.keys = Object.keys(st.groups); } return false; }
    if (st.phase === "build") {
      var t0 = performance.now();
      while (st.k < st.keys.length && performance.now() - t0 < 12) st.out.push(build(st.groups[st.keys[st.k++]]));
      if (st.k >= st.keys.length) { finish(id, st); state[id] = "done"; }
      return false;
    }
  }
  return true;
}
// ---- 3. the copies of the procedural block, once it is merged
function copyTiles() {
  var src = S.root.getObjectByName("tile_n"), z = new THREE.Vector3(0, 0, 1);
  COPIES.forEach(function (c) {
    var k = src.clone(true); k.name = "tile_n_copy";
    k.position.set(c[0], c[1], c[2]);
    k.quaternion.copy(new THREE.Quaternion().setFromAxisAngle(z, c[3] * Math.PI / 180).multiply(src.quaternion));
    src.parent.add(k); made.push(k);
  });
  copied = true;
}
var allDone = false, waited = 0;
// ---- the grass beds round the trees lie almost on the sidewalk: the two fought in the depth buffer (flickering, the
// grass coming and going). Raise each grass piece 3 cm. (Looked for again now and then: the copies come later.)
var liftT = 2, upW = new THREE.Vector3(), a0 = new THREE.Vector3(), a1 = new THREE.Vector3();
function liftGrass() {
  S.root.traverse(function (o) {
    if (!o.isMesh || o.userData.lifted || !o.parent) return;
    var ms = [].concat(o.material);
    if (!ms.some(function (m) { return m && /grass/i.test(m.name || ""); })) return;
    if (ms.length > 1 && !ms.every(function (m) { return m && /grass/i.test(m.name || ""); })) return;   // shared with other surfaces: leave it
    o.userData.lifted = true;
    // 3 cm up in the world, expressed in the frame of the piece's parent
    o.parent.updateMatrixWorld(true);
    upW.set(0, 0, 0.03).transformDirection(S.root.matrixWorld).multiplyScalar(0.03);
    a0.set(0, 0, 0); o.parent.localToWorld(a0); a1.copy(a0).add(upW);
    o.parent.worldToLocal(a0); o.parent.worldToLocal(a1);
    o.position.add(a1.sub(a0));
    o.updateMatrixWorld(true);
  });
}
S.on("step", function (dt) {
  liftT -= dt || 0.016; if (liftT <= 0) { liftT = 5; liftGrass(); }
  if (copied) return;
  waited += dt || 0.016;
  if (!allDone) { allDone = work(); if (!allDone) return; }
  copyTiles();
});
S.on("stop", function () { made.forEach(function (k) { if (k.parent) k.parent.remove(k); }); });
