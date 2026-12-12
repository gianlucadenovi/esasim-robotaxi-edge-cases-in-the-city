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
  gAcc += dt || 0.016; if (gAcc < 2) return; gAcc = 0;
  S.scene.traverse(function (o) {
    if (!(o.isMesh || o.isPoints || o.isLine || o.isSprite) || !o.visible) return;
    var g = o.geometry;
    if (g && g.attributes && g.attributes.position) return;
    o.visible = false; hidden++;
    var keys = g ? Object.keys(g).slice(0, 6).join(",") : "none";
    report(new Error("a thing to draw has no usable geometry, hidden: " + chain(o) + " (geometry: " + (g ? (g.type || "object") + " [" + keys + "]" : "none") + ")"));
  });
});
// What the drive's buttons did: a note says the button was sent and then what the drive answered (its event), or that
// no answer came, with the reason the page gives when sending fails. (Before, a button sent nowhere showed nothing.)
var ack = null, ackEl = null;
function note(txt, ok) {
  if (!S.el) return;
  if (!ackEl) { ackEl = document.createElement("div"); S.el.appendChild(ackEl); }
  ackEl.style.cssText = "position:absolute;left:50%;bottom:64px;transform:translateX(-50%);z-index:6;padding:6px 12px;border-radius:8px;" +
    "background:" + (ok === false ? "rgba(140,20,20,.88)" : "rgba(10,14,22,.82)") + ";color:#fff;font:13px Inter,system-ui,sans-serif;pointer-events:none";
  ackEl.textContent = txt; ackEl.style.display = "block";
  clearTimeout(note.t); note.t = setTimeout(function () { if (ackEl) ackEl.style.display = "none"; }, ok == null ? 9000 : 5000);
}
function eventsSeen() { var it = S.stream ? S.stream() : [], n = 0; for (var i = 0; i < it.length; i++) if (it[i].channel === "event") n++; return n; }
var LAB = { reset: "Reset the car", brake: "Emergency stop", swerve: "Swerve" };
S.on("control", function (name) {
  if (!LAB[name]) return;
  ack = { name: name, at: Date.now(), n0: eventsSeen(), retried: false };
  note(LAB[name] + ": sent to the drive…", null);
});
S.on("step", function () {
  if (!ack) return;
  var age = Date.now() - ack.at;
  if (ack.name === "reset") {                          // the drive answers a reset with an event of its own
    var it = S.stream ? S.stream() : [], n = 0;
    for (var i = 0; i < it.length; i++) if (it[i].channel === "event") { n++; if (n > ack.n0 && it[i].data && it[i].data.kind === "reset") { note("The car was reset onto the route.", true); ack = null; return; } }
  } else if (age > 2500) { ack = null; if (ackEl) ackEl.style.display = "none"; return; }
  if (age > 4000 && !ack.retried) {                    // no answer yet: send it once more from here, to read the reason if it fails
    ack.retried = true;
    try {
      var p = S.send(ack.name, true);
      if (p && p.then) p.then(function (r) { if (r && r.ok === false) note("Not sent: " + (r.error || "the page refused it"), false); },
                              function (e) { note("Not sent: " + ((e && e.message) || e), false); });
    } catch (x) { note("Not sent: " + x.message, false); }
  }
  if (age > 12000) { note("The drive did not answer: is the run going on in this page? (the button reaches the drive only from the run's own page)", false); ack = null; }
});
S.on("stop", function () { console.error = orig; if (box && box.parentNode) box.parentNode.removeChild(box); });
