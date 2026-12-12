// When a script of the scene fails, which one and where: the engine shows only the message, so this (loaded first) catches
// the error as the engine reports it, shows the script and line in a small box at the bottom left of the view, and sends it
// to the drive, which writes it in the run's log ("3D view script error: ..."). Each different error once.
var seen = {}, count = 0, box = null;
function where(e) {
  var st = String((e && e.stack) || ""), m = st.match(/scenes\/[\w.-]+\.js:\d+(:\d+)?/);
  if (!m) return "";
  var p = m[0].split(":");            // the engine adds 2 lines in front of each script
  return p[0] + " line " + Math.max(1, (+p[1] || 0) - 2);
}
function show(txt) {
  if (!S.el) return;
  if (!box) {
    box = document.createElement("div");
    box.style.cssText = "position:absolute;left:10px;bottom:10px;z-index:9;max-width:60%;padding:6px 10px;border-radius:8px;" +
      "background:rgba(120,16,16,.85);color:#fff;font:12px/1.4 ui-monospace,Menlo,monospace;white-space:pre-wrap;pointer-events:auto;cursor:pointer";
    box.title = "Click to hide";
    box.onclick = function () { box.style.display = "none"; };
    S.el.appendChild(box);
  }
  box.style.display = "block";
  box.textContent = (box.textContent ? box.textContent + "\n" : "") + txt;
}
function report(e) {
  var msg = (e && e.message) || String(e), at = where(e), line = msg + (at ? "  (" + at + ")" : "");
  if (seen[line] || count > 12) return;
  seen[line] = 1; count++;
  show(line);
  try { S.send("view_error", line.slice(0, 380)); } catch (x) { }
}
var orig = console.error;
console.error = function () {
  for (var i = 0; i < arguments.length; i++) { var a = arguments[i]; if (a && (a instanceof Error || a.stack)) report(a); }
  return orig.apply(console, arguments);
};
// A thing to draw whose geometry is not a geometry stops the whole frame inside three.js ("reading 'position'"): find it,
// say what it is (its name and the names above it), and hide it so the rest of the scene still draws.
var gAcc = 0, hidden = 0;
function chain(o) { var n = []; for (var p = o; p && n.length < 6; p = p.parent) n.push(p.name || p.type); return n.join(" < "); }
S.on("step", function (dt) {
  gAcc += dt || 0.016; if (gAcc < 0.5) return; gAcc = 0;
  S.scene.traverse(function (o) {
    if (!(o.isMesh || o.isPoints || o.isLine || o.isSprite) || !o.visible) return;
    var g = o.geometry;
    if (g && g.attributes && g.attributes.position) return;
    o.visible = false; hidden++;
    var keys = g ? Object.keys(g).slice(0, 6).join(",") : "none";
    report(new Error("a thing to draw has no usable geometry, hidden: " + chain(o) + " (geometry: " + (g ? (g.type || "object") + " [" + keys + "]" : "none") + ")"));
  });
});
S.on("stop", function () { console.error = orig; if (box && box.parentNode) box.parentNode.removeChild(box); });
