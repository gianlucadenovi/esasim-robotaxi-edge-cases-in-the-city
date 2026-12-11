# ── EsaSim block ──────────────────────────────────────────────────────
# City probe (meshes and rays) (ws-city-probe-meshes-and-rays) · version 2 · worker block, Python: def run(ctx)
# Test: loads the city pieces, counts their triangles by material and times lidar rays against them.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-11
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   city        Files (glb)               City · several
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   result      Metrics (json)            Result
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   (none)
# Runs on  Any worker. Return a dict to fill the "result" output.
# Packages trimesh, open3d, numpy, scipy (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

import json, math, os, time

TILES = [("procedural_city_5", -259.8, 0.0, 0.0, 180.0), ("procedural_city_5", 0.0, 0.0, 0.004, 0.0), ("new_york_city", 298.0, 0.4, 0.008, 0.0)]


def run(ctx):
    import numpy as np
    import trimesh
    t0 = time.time()
    files = {os.path.basename(str(f.path)): str(f.path) for f in ctx.inputs.get("city", [])}
    ctx.log("files: %s" % list(files))
    out = {"tiles": []}
    V, F = [], []
    nv = 0
    mats = {}
    for name, px, py, pz, rot in TILES:
        p = [v for k, v in files.items() if k.startswith(name)][0]
        t1 = time.time()
        sc = trimesh.load(p, force="scene")
        tl = time.time() - t1
        c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))
        tris = 0
        for node in sc.graph.nodes_geometry:
            T, gname = sc.graph[node]
            g = sc.geometry[gname]
            if not hasattr(g, "faces"):
                continue
            mname = getattr(getattr(g.visual, "material", None), "name", None) or "?"
            v = trimesh.transformations.transform_points(g.vertices, T)
            # glTF y-up -> z-up: (x, y, z) -> (x, -z, y); then the tile's turn and place
            x, y, z = v[:, 0], -v[:, 2], v[:, 1]
            w = np.c_[c * x - s * y + px, s * x + c * y + py, z + pz]
            V.append(w); F.append(g.faces + nv); nv += len(w)
            tris += len(g.faces)
            mats[mname] = mats.get(mname, 0) + len(g.faces)
        out["tiles"].append({"name": name, "load_s": round(tl, 2), "triangles": tris})
        ctx.log("%s: %d triangles, loaded in %.1f s" % (name, tris, tl))
    V = np.vstack(V).astype(np.float32); F = np.vstack(F).astype(np.uint32)
    out["triangles"] = int(len(F)); out["bounds"] = [V.min(0).round(1).tolist(), V.max(0).round(1).tolist()]
    out["materials"] = dict(sorted(mats.items(), key=lambda kv: -kv[1])[:60])
    import open3d as o3d
    t1 = time.time()
    scene = o3d.t.geometry.RaycastingScene()
    scene.add_triangles(o3d.core.Tensor(V), o3d.core.Tensor(F))
    # a VLS-128 frame at 0.2 deg: 128 x 1800 rays, from a car in the middle of the city
    el = np.radians(np.linspace(-25, 15, 128)); az = np.radians(np.arange(0, 360, 0.2))
    E, A = np.meshgrid(el, az, indexing="ij")
    D = np.c_[(np.cos(E) * np.cos(A)).ravel(), (np.cos(E) * np.sin(A)).ravel(), np.sin(E).ravel()].astype(np.float32)
    O = np.tile(np.array([[-20.0, -1.85, 1.9]], np.float32), (len(D), 1))
    R = o3d.core.Tensor(np.c_[O, D])
    scene.cast_rays(R)
    t2 = time.time()
    for _ in range(5):
        h = scene.cast_rays(R)["t_hit"].numpy()
    t3 = time.time()
    hit = np.isfinite(h) & (h < 300)
    out["o3d_build_s"] = round(t2 - t1, 2); out["rays"] = int(len(D)); out["ms_per_frame"] = round((t3 - t2) / 5 * 1000, 1)
    out["hit_fraction"] = round(float(hit.mean()), 3); out["median_range_m"] = round(float(np.median(h[hit])), 1)
    out["total_s"] = round(time.time() - t0, 1)
    ctx.log(json.dumps(out)[:3000])
    return out
