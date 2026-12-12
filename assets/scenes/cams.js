// The cameras as one dropdown in two groups instead of a row of buttons: "Simulation" (the outside cameras) and "Car
// cameras" (the driver's seat and the robotaxi's own cameras, at their mountings). The engine's buttons stay, hidden:
// choosing in the dropdown presses the matching one, so the engine switches the camera as it always does.
var CAR = /^(driver|cam |bumper)/;
var sel = null, bar = null, last = "";
function findBar() {
  var root = S.el || (S.renderer && S.renderer.domElement.parentNode); if (!root) return null;
  var bs = root.querySelectorAll("button[data-cam]"); return bs.length ? bs[0].parentNode : null;
}
function build(b) {
  bar = b; b.style.display = "none";
  if (sel && sel.parentNode) sel.parentNode.removeChild(sel);
  sel = document.createElement("select");
  sel.style.cssText = "position:absolute;left:12px;top:" + (b.style.top || "var(--s3d-cams,12px)") + ";z-index:5;pointer-events:auto;" +
    "background:rgba(10,14,22,.85);color:#e6e9ef;border:1px solid #2a303b;border-radius:7px;padding:4px 8px;font:12px Inter,system-ui,sans-serif;cursor:pointer";
  var groups = { sim: document.createElement("optgroup"), car: document.createElement("optgroup") };
  groups.sim.label = "Simulation"; groups.car.label = "Car cameras";
  Array.prototype.forEach.call(b.querySelectorAll("button[data-cam]"), function (btn) {
    var o = document.createElement("option"); o.value = btn.dataset.cam; o.textContent = btn.textContent;
    (CAR.test(btn.dataset.cam) ? groups.car : groups.sim).appendChild(o);
  });
  sel.appendChild(groups.sim); sel.appendChild(groups.car);
  sel.addEventListener("change", function () { var btn = bar.querySelector('button[data-cam="' + sel.value.replace(/"/g, '\\"') + '"]'); if (btn) btn.click(); });
  b.parentNode.appendChild(sel);
}
function current() {   // the engine colours the button of the camera in use
  var on = null; if (!bar) return null;
  Array.prototype.forEach.call(bar.querySelectorAll("button[data-cam]"), function (btn) { if (/92,\s*141,\s*255/.test(btn.style.background)) on = btn.dataset.cam; });
  return on;
}
var acc = 0;
S.on("step", function (dt) {
  acc += dt || 0.016; if (acc < 0.3) return; acc = 0;
  var b = findBar();
  if (b && (b !== bar || !sel || !sel.parentNode)) build(b);
  if (b && b.style.display !== "none") b.style.display = "none";
  var c = current(); if (sel && c && c !== last) { if (c === "free") freeAt = 2; last = c; sel.value = c; }
});
// The free camera starts next to the car (behind it and a little up, looking at it), wherever the car is in the city,
// instead of at a fixed place far away; from there it flies as usual. (Two frames after the switch, after the engine.)
var freeAt = 0, V = S.THREE.Vector3;
S.on("step", function () {
  if (!freeAt || --freeAt > 0) return;
  var car = S.root.getObjectByName("car"); if (!car) return;
  car.updateMatrixWorld(true);
  var target = car.localToWorld(new V(0, 0, 0.9)), eye = car.localToWorld(new V(3.5, 8.5, 3.2));
  S.camera.position.copy(eye); S.camera.lookAt(target);
  if (S.controls && S.controls.target) { S.controls.target.copy(target); if (S.controls.update) S.controls.update(); }
});
S.on("stop", function () { if (sel && sel.parentNode) sel.parentNode.removeChild(sel); });
