# ── EsaSim block ──────────────────────────────────────────────────────
# Robotaxi record check (ws-robotaxi-record-check) · version 2 · worker block, Python: def run(ctx)
# Checks a robotaxi training record: pages of sample moments (ten cameras, lidar grid, inputs, teacher labels) and statistics
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-15
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   record      Files (npz, json)         Record · several · the drive's shard_*.npz and dataset.json
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   pages       Files (jpg)               Pages
#   stats       Files (json)              Stats
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   page_every  number    A page every = 50
# Runs on  Any worker. Return a dict to fill the "result" output.
# Packages numpy, pillow (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Checks a robotaxi training record: reads its shards (shard_*.npz) and dataset.json, draws a page for a few moments (the
ten cameras, the lidar grid, the inputs and the teacher's labels) and sums up what is in it (samples, how the labels and
the next-turn commands are spread, the lights seen, kerbs and hits)."""
import json
import os


def run(ctx):
    import io
    import numpy as np
    from PIL import Image, ImageDraw
    files = [str(f.path) for f in ctx.inputs.get("record", []) or []]
    shards = sorted(p for p in files if os.path.basename(p).startswith("shard_") and p.endswith(".npz"))
    meta = next((json.load(open(p)) for p in files if os.path.basename(p) == "dataset.json"), {})
    if not shards:
        raise RuntimeError("no shard_*.npz in the input")
    every = max(1, int(ctx.params.get("page_every", 50)))
    stats = {"shards": len(shards), "samples": 0}
    A, X, N, L, F, W = [], [], [], [], [], []
    pages = 0
    for sp in shards:
        z = np.load(sp)
        names = [str(s) for s in z["cam_names"]]
        n = len(z["t"])
        stats["samples"] += n
        A.append(z["act"]); X.append(z["aux"]); N.append(z["nav"]); L.append(z["ego"]); F.append(z["flags"]); W.append(z["world"])
        for i in range(0, n, every):
            ims = []
            for c in range(len(names)):
                o, ln = z["jpg_off"][i, c]
                ims.append(Image.open(io.BytesIO(z["jpg"][o:o + ln].tobytes())).convert("RGB"))
            w, h = ims[0].size
            page = Image.new("RGB", (w * 4, h * 3), (16, 18, 22))
            dr = ImageDraw.Draw(page)
            for c, im in enumerate(ims):
                page.paste(im, ((c % 4) * w, (c // 4) * h))
                dr.text(((c % 4) * w + 3, (c // 4) * h + 2), names[c], fill=(255, 255, 255))
            bev = z["bev"][i]
            g = np.zeros((bev.shape[1], bev.shape[2], 3), np.uint8)
            g[..., 0] = np.clip(bev[0].astype(int) * 4, 0, 255)          # height: red
            g[..., 1] = np.clip(bev[1].astype(int) * 40, 0, 255)         # returns: green
            if bev.shape[0] >= 3:
                g[..., 2] = bev[2]                                       # lane paint (the lidar's bright ground returns): blue
            bim = Image.fromarray(g[::-1]).resize((h, h), Image.NEAREST)  # ahead at the top
            page.paste(bim, (2 * w, 2 * h))
            if bev.shape[0] >= 4:                                        # 0.6 s before (motion), beside it
                g2 = np.zeros_like(g); g2[..., 0] = np.clip(bev[3].astype(int) * 4, 0, 255); g2[..., 1] = g[..., 0]
                page.paste(Image.fromarray(g2[::-1]).resize((h, h), Image.NEAREST), (2 * w + h, 2 * h))
            e, nv, a, x = z["ego"][i], z["nav"][i], z["act"][i], z["aux"][i]
            turn = ["straight", "left", "right", "arrive"][int(nv[0])] if 0 <= int(nv[0]) <= 3 else "?"
            txt = ("t %.1f s   (lidar grid at left: height red, returns green; the car at the lower middle)\n\n"
                   "INPUTS  speed %.1f km/h  yaw rate %.3f rad/s  accel %.2f / %.2f m/s2  steering %.3f rad\n"
                   "        next turn: %s in %.0f m, destination in %.0f m   radar returns %d\n\n"
                   "LABELS  drive %.2f  brake %.2f  steer %.3f  target %.1f km/h\n"
                   "        light %s   stop line %s   obstacle %s\n\n"
                   "(not inputs) at %.1f, %.1f heading %.0f deg   flags hit/kerb %d %d"
                   % (z["t"][i], e[0] * 3.6, e[1], e[2], e[3], e[4], turn, nv[1], nv[2], int(z["radar_n"][i]),
                      a[0], a[1], a[2], a[3] * 3.6, ["none", "green", "yellow", "red"][int(x[0])],
                      "-" if x[1] < 0 else "%.1f m" % x[1], "-" if x[2] < 0 else "%.1f m" % x[2],
                      z["world"][i][0], z["world"][i][1], np.degrees(z["world"][i][2]) % 360, z["flags"][i][0], z["flags"][i][1]))
            dr.multiline_text((2 * w + h + 10, 2 * h + 8), txt, fill=(230, 232, 236), spacing=3)
            page.save(ctx.output("pages", "sample_%05d.jpg" % (stats["samples"] - n + i)), quality=88)
            pages += 1
    A, X, N, L, F, W = map(np.concatenate, (A, X, N, L, F, W))
    q = lambda v: [round(float(t), 3) for t in np.percentile(v, [1, 25, 50, 75, 99])]
    stats.update({
        "pages": pages,
        "speed_kmh_p1_25_50_75_99": q(L[:, 0] * 3.6),
        "steer_rad_p1_25_50_75_99": q(A[:, 2]),
        "drive_p1_25_50_75_99": q(A[:, 0]), "brake_p1_25_50_75_99": q(A[:, 1]),
        "stopped_share": round(float((np.abs(L[:, 0]) < 0.3).mean()), 3),
        "next_turn_share": {k: round(float((N[:, 0] == v).mean()), 3) for k, v in (("straight", 0), ("left", 1), ("right", 2), ("arrive", 3))},
        "light_share": {k: round(float((X[:, 0] == v).mean()), 3) for k, v in (("none", 0), ("green", 1), ("yellow", 2), ("red", 3))},
        "samples_with_a_car_hit": int(F[:, 0].sum()), "samples_on_a_kerb": int(F[:, 1].sum()),
        "distance_m": round(float(np.sum(np.hypot(np.diff(W[:, 0]), np.diff(W[:, 1])))), 1),
        "inputs_declared": meta.get("inputs"), "labels_declared": meta.get("labels"), "hour": meta.get("hour"),
    })
    ctx.log("Record check: %s" % json.dumps(stats))
    ctx.write_json("stats", "stats.json", stats)
    return stats
