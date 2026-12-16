# ── EsaSim block ──────────────────────────────────────────────────────
# Robotaxi · parking lot school (ws-robotaxi-parking-lot-school) · version 10 · worker block, Python: def run(ctx)
# The robotaxi practises in a walled parking lot from its own lidars and radars: reach a target and stop, without touching cones, posts, parked or moving cars
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-16
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   model       Files (xml, obj, png)     Model · several · motional_ioniq5.xml, its .obj meshes and the badge .png
#   policy      Files (pt, json)          Policy · several · optional · optional: lot_policy.pt from an earlier run, to go on from it (its stage too)
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   model       Files (pt, json)          Policy · lot_policy.pt (saved after every update) and lot_policy.json
#   result      Files (json, png)         Report · report.json (the training's history and the test) and pictures of test runs from above
#   lab         Files (json, py)          Lab · use = Give its parts to Robot Lab
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Inner    ctx.parts["id"]: the blocks this one holds (.params, .make(...) for sensors and actuators, .run(...) for blocks, and their functions)
#   gvpm        GNSS/IMU (Aptiv GVPM) ·ws-gnss-imu-aptiv-gvpm v1
#   battery     Battery (77.4 kWh) ·ws-battery-hyundai-e-gmp-77-4-kwh v1
#   drive_front Front drive unit (74 kW / 255 Nm) ·ws-drive-unit-hyundai-e-gmp v1
#   drive_rear  Rear drive unit (165 kW / 350 Nm) ·ws-drive-unit-hyundai-e-gmp v1
#   brakes      Brakes with ABS ·ws-brakes-hyundai-ioniq-5-with-abs v1
#   steering    Steering (R-MDPS) ·ws-steering-hyundai-r-mdps v1
#   lidar_roof  Roof lidar (VLS-128) ·ws-lidar-ouster-alpha-prime-vls-128 v1
#   lidar_fender_left Fender lidar left (QT128) ·ws-lidar-hesai-qt128 v1
#   lidar_fender_right Fender lidar right (QT128) ·ws-lidar-hesai-qt128 v1
#   radar_front Radar front (FLR4+) ·ws-radar-aptiv-flr4-imaging v1
#   radar_front_left Radar front left (corner) ·ws-radar-aptiv-corner-radar-srr-class v1
#   radar_front_right Radar front right (corner) ·ws-radar-aptiv-corner-radar-srr-class v1
#   radar_fender_left Radar fender left (corner) ·ws-radar-aptiv-corner-radar-srr-class v1
#   radar_fender_right Radar fender right (corner) ·ws-radar-aptiv-corner-radar-srr-class v1
#   radar_roof_left Radar roof left (corner) ·ws-radar-aptiv-corner-radar-srr-class v1
#   radar_roof_right Radar roof right (corner) ·ws-radar-aptiv-corner-radar-srr-class v1
#   radar_roof_rear Radar roof rear (corner) ·ws-radar-aptiv-corner-radar-srr-class v1
#   radar_rear  Radar rear (corner) ·ws-radar-aptiv-corner-radar-srr-class v1
#   radar_rear_left Radar rear left (corner) ·ws-radar-aptiv-corner-radar-srr-class v1
#   radar_rear_right Radar rear right (corner) ·ws-radar-aptiv-corner-radar-srr-class v1
#   driver      Driving controller ·ws-driving-controller-robotaxi-simplifi v1
# Settings ctx.params["key"]
#   use         select    Use = "Practise in the parking lot" of Practise in the parking lot | Give its parts to Robot Lab
#   hours       number    Train for = 8
#   start_stage number    Start at stage = 1
#   warmup_runs number    Warm-up runs = 60
#   rollout     number    Decisions an update = 2048
#   lr          number    Learning rate = 0.0003
#   test_runs   number    Test runs = 60
#   lab_robot   text      Robot in the lab = "motional_ioniq5"
#   drag_cd     number    Drag coefficient (with the sensor kit) = 0.33
#   frontal_area_m2 number    Frontal area = 2.75
#   rolling_resistance number    Rolling resistance = 0.011
#   seed        number    Seed = 1
# Runs on  NVIDIA GPU. Return a dict to fill the "result" output.
# Packages torch, mujoco>=3.3,<4, numpy, matplotlib, trimesh, open3d, pillow, scipy, moderngl (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Robotaxi (IONIQ 5 class, simplified) · the vehicle as a system of parts, each a block of its own.

Inner blocks (ctx.parts):
    gvpm                         GNSS/IMU · Aptiv GVPM
    battery                      Battery · Hyundai E-GMP 77.4 kWh
    drive_front, drive_rear      Drive unit · Hyundai E-GMP (front 74 kW / 255 Nm, rear 165 kW / 350 Nm)
    brakes                       Brakes · Hyundai IONIQ 5 with ABS
    steering                     Steering · Hyundai R-MDPS
    lidar_roof                   Lidar · Ouster Alpha Prime VLS-128
    lidar_fender_left/right      Lidar · Hesai QT128
    radar_front                  Radar · Aptiv FLR4+ (imaging)
    radar_*  (10)                Radar · Aptiv corner radar: bumper corners, fender pods, roof sides and rear, rear bumper
    cam_*    (13)                Camera · automotive 8 MP (each with its own lens)
    driver                       Driving controller · robotaxi (simplified) (function: Driver)

Use:
    Give its parts to Robot Lab   each part as a lab component (lab/<robot>/components/) and which of the profile's
                                  sensors and motor groups it is (robots/<robot>/<robot>.parts.json)
    Simulate                      in MuJoCo with the parts in the loop:
                                  1. a city drive: away from the kerb to 50 km/h, a lane change round a parked van, back
                                     into the lane, and a stop for a pedestrian in the road, seen by the lidars and radars
                                     (the controller knows the car's pose only from the GVPM, and the obstacles only
                                     from the lidar points and radar detections)
                                  2. the car's own figures: 0-100 km/h at full power, 100-0 km/h braking with ABS, the
                                     turning circle at full lock
                                  Writes drive.csv, report.json, drive.png and demo.json (the drive, for the 3D viewer).
"""
import json
import math
import os

MODEL = "motional_ioniq5"
WHEELS = ["fl", "fr", "rl", "rr"]
CAMS = ["cam_front_narrow", "cam_front_mid", "cam_front_wide", "cam_left_front", "cam_left_rear", "cam_right_front", "cam_right_rear",
        "cam_rear_left", "cam_rear_right", "cam_fender_left", "cam_fender_right", "cam_bumper_left", "cam_bumper_right"]
RADARS = ["radar_front", "radar_front_left", "radar_front_right", "radar_fender_left", "radar_fender_right", "radar_roof_left",
          "radar_roof_right", "radar_roof_rear", "radar_rear", "radar_rear_left", "radar_rear_right"]
LIDARS = ["lidar_roof", "lidar_fender_left", "lidar_fender_right"]

LAB = {"gvpm": {"sensor": "gnss_imu", "kind": "imu"}, "battery": {"sensor": "battery", "kind": "battery"}}
for _n in LIDARS:
    LAB[_n] = {"sensor": _n, "kind": "lidar"}
for _n in RADARS:
    LAB[_n] = {"sensor": _n, "kind": "radar"}
for _n in CAMS:
    LAB[_n] = {"sensor": _n, "kind": "camera"}
LAB.update({"drive_front": {"actuator": "front_axle", "kind": "wheel_drive"}, "drive_rear": {"actuator": "rear_axle", "kind": "wheel_drive"},
            "brakes": {"actuator": "brakes", "kind": "brake"}, "steering": {"actuator": "steering", "kind": "steering"}})


# ── Robot Lab ───────────────────────────────────────────────────────────────────────────────────────────────────────
def part_component(part, cid=None, kind=None):
    spec = part._spec
    cls = getattr(part.module, "Component", None)
    if cls is None or getattr(cls, "role", None) not in ("sensor", "actuator"):
        raise RuntimeError("The inner block %s is not a sensor or an actuator (no class Component)." % part.name)
    b = str(part.block)
    cid = cid or (b.split("-", 1)[1] if b.startswith(("ws-", "x-")) else b)
    sheet = spec.get("sheet") or {}
    settings = {}
    for k, v in part.params.items():
        sh = sheet.get(k) or {}
        src = dict(sh.get("source") or {})
        if src.get("kind") not in ("datasheet", "teardown", "derived", "assumed", "measured"):
            src = {"kind": "assumed", "note": "no source given in the block"}
        row = {"value": v, "unit": sh.get("unit", ""), "source": src}
        if sh.get("label"):
            row["label"] = sh["label"]
        settings[k] = row
    d = {"format": "esasim.component/1", "id": cid, "role": cls.role, "kind": kind or cls.role, "make": spec.get("make") or "",
         "product": spec.get("product") or "", "name": part.title, "module": "cmp_" + cid.replace("-", "_").replace(".", "_"),
         "summary": spec.get("summary") or "", "gives": list(getattr(cls, "gives", ()) or ()), "needs": list(getattr(cls, "needs", ()) or ()),
         "settings": settings, "block": {"id": part.block, "version": part.version, "part": part.name}}
    return d, spec.get("code") or ""


def give_to_lab(ctx):
    robot = str(ctx.params.get("lab_robot") or MODEL).strip() or MODEL
    node = ctx.node or {}
    out = {"format": "esasim.robot-parts/1", "robot": MODEL, "from": {"block": node.get("block"), "title": node.get("title")},
           "sensors": {}, "actuators": {}, "functions": {}}
    names = [k for k in LAB if k in ctx.parts]
    uses = {}
    for k in names:
        uses[ctx.parts[k].block] = uses.get(ctx.parts[k].block, 0) + 1
    for name in names:
        how, part = LAB[name], ctx.parts[name]
        cid = None
        if uses[part.block] > 1:
            b = str(part.block)
            cid = (b.split("-", 1)[1] if b.startswith(("ws-", "x-")) else b) + "--" + name.replace("_", "-")
        d, code = part_component(part, cid, how.get("kind"))
        ctx.write_json("lab", "%s/components/%s.component.json" % (robot, d["id"]), d)
        ctx.write_text("lab", "%s/components/%s.py" % (robot, d["module"]), code)
        row = {"component": d["id"], "part": name, "name": d["name"]}
        if how.get("sensor"):
            out["sensors"][how["sensor"]] = row
        else:
            out["actuators"][how["actuator"]] = row
    if "driver" in ctx.parts:
        p = ctx.parts["driver"]
        out["functions"]["driving_controller"] = {"part": "driver", "block": p.block, "version": p.version, "name": p.title, "settings": dict(p.params)}
    ctx.write_json("lab", "%s/robots/%s/%s.parts.json" % (robot, MODEL, MODEL), out)
    ctx.log("For Robot Lab (robot %s): %d sensors, %d actuators, the driving controller." % (robot, len(out["sensors"]), len(out["actuators"])))
    return {"robot": robot, "sensors": len(out["sensors"]), "actuators": len(out["actuators"])}


# ── Simulate ────────────────────────────────────────────────────────────────────────────────────────────────────────
def _fn(part, name):
    return getattr(part, name, None) or getattr(getattr(part, "module", None), name)


def _settings(part):
    s = {}
    for k, v in part.params.items():
        try:
            s[k] = float(v)
        except (TypeError, ValueError):
            s[k] = v
    return s


def _load(ctx):
    import mujoco
    xml_path, assets = None, {}
    for f in ctx.inputs.get("model", []) or []:
        p = str(f.path)
        b = os.path.basename(p)
        if b.startswith(MODEL) and b.endswith(".xml") and ".parts" not in b and ".lab" not in b:
            xml_path = p     # motional_ioniq5.xml, or its copy from the marketplace (motional_ioniq5_<code>.xml)
        elif b.endswith((".obj", ".png", ".stl")):
            assets[b] = open(readable_input(p), "rb").read()
    if not xml_path:
        raise RuntimeError("Simulate needs the model: wire the files of lab/%s/robots/%s/ (%s.xml, its .obj meshes and the logo .png) into Model."
                           % (MODEL, MODEL, MODEL))
    return open(readable_input(xml_path)).read(), assets


class Route:
    """a polyline with a speed limit at each point: nearest(x, y) -> s, at(s) -> (x, y, heading, speed)"""

    def __init__(self, pts):
        import numpy as np
        P = np.array(pts, float)
        self.xy, self.v = P[:, :2], P[:, 2]
        seg = np.diff(self.xy, axis=0)
        self.len = np.linalg.norm(seg, axis=1)
        self.s = np.r_[0, np.cumsum(self.len)]
        self.hd = np.arctan2(seg[:, 1], seg[:, 0])
        self.last = 0

    def nearest(self, x, y):
        import numpy as np
        # (the window's segments in one go: the same arithmetic as one by one, about twenty times faster; it runs a few
        # hundred times a second)
        lo, hi = max(0, self.last - 20), min(len(self.len), self.last + 60)
        if hi <= lo:
            return 0.0
        if getattr(self, "_seg", None) is None or len(self._seg) != len(self.len):
            self._seg = self.xy[1:] - self.xy[:-1]
            self._l2 = np.maximum(self.len ** 2, 1e-9)
        A, Dd = self.xy[lo:hi], self._seg[lo:hi]
        px, py = x - A[:, 0], y - A[:, 1]
        t = np.clip((px * Dd[:, 0] + py * Dd[:, 1]) / self._l2[lo:hi], 0.0, 1.0)
        e = (A[:, 0] + t * Dd[:, 0] - x) ** 2 + (A[:, 1] + t * Dd[:, 1] - y) ** 2
        k = int(np.argmin(e))
        if not e[k] < 1e18:
            return 0.0
        i = lo + k
        self.last = i
        return float(self.s[i] + t[k] * self.len[i])

    def at(self, s):
        import numpy as np
        # (plain floats and bisect: numpy's searchsorted once failed here on the worker after 12 minutes, taking the
        # whole drive down)
        import bisect
        s = float(s)
        if s != s:
            s = 0.0
        if getattr(self, "_sl", None) is None or len(self._sl) != len(self.s):
            self._sl = [float(v) for v in self.s]
        s = min(max(s, 0.0), self._sl[-1])
        i = max(0, min(bisect.bisect_right(self._sl, s) - 1, len(self.len) - 1))
        t = (s - self.s[i]) / max(self.len[i], 1e-9)
        p = self.xy[i] + t * (self.xy[i + 1] - self.xy[i])
        return float(p[0]), float(p[1]), float(self.hd[i]), float(self.v[i] + t * (self.v[i + 1] - self.v[i]))


def _route(speed, lane):
    """the city drive: kerbside start, a lane change round the parked van at x 110-117 m and back; a pedestrian at 235 m"""
    pts = []
    def lerp(x0, x1, y0, y1, n):
        for k in range(n):
            u = k / n
            s = u * u * (3 - 2 * u)
            pts.append((x0 + (x1 - x0) * u, y0 + (y1 - y0) * s, speed))
    lerp(0, 75, 0, 0, 30)
    lerp(75, 102, 0, lane, 30)
    lerp(102, 130, lane, lane, 14)
    lerp(130, 160, lane, 0, 30)
    lerp(160, 330, 0, 0, 60)
    pts.append((330, 0, speed))
    return Route(pts)


def _world(xml, scenario):
    """the road and what stands on it (group 0, so the sensors see it and the car's own shape does not)"""
    road = ['<geom name="road" type="plane" size="0 0 0.05" rgba="0.24 0.25 0.27 1" friction="1.0 0.02 0.002"/>']
    if scenario:
        for k in range(0, 340, 6):    # lane markings (no collision, invisible to the sensors: group 1)
            road.append('<geom type="box" pos="%g 1.75 0.002" size="1.5 0.06 0.002" rgba="0.92 0.92 0.92 1" contype="0" conaffinity="0" group="1"/>' % k)
        road.append('<geom type="box" pos="165 -1.8 0.002" size="175 0.08 0.002" rgba="0.95 0.85 0.2 1" contype="0" conaffinity="0" group="1"/>')
        road.append('<geom type="box" pos="165 5.3 0.002" size="175 0.08 0.002" rgba="0.92 0.92 0.92 1" contype="0" conaffinity="0" group="1"/>')
        road.append('<body name="van" pos="113.5 0 0"><geom name="van" type="box" pos="0 0 1.15" size="2.6 1.0 1.1" rgba="0.85 0.86 0.88 1"/></body>')
        road.append('<body name="pedestrian" pos="235 0.2 0"><geom name="pedestrian" type="capsule" fromto="0 0 0.25 0 0 1.5" size="0.22" rgba="0.75 0.3 0.2 1"/></body>')
    return xml.replace("<worldbody>", "<worldbody>\n    " + "\n    ".join(road), 1)


class Car:
    """the model, its parts, one control step"""

    def __init__(self, ctx, scenario, dt_ctrl=0.02, seed=1):
        import numpy as np
        import mujoco
        import torch
        import esasim_component as ec
        self.np, self.mj, self.torch, self.ec = np, mujoco, torch, ec
        xml, assets = _load(ctx)
        self.m = mujoco.MjModel.from_xml_string(_world(xml, scenario), assets=assets)
        self.d = mujoco.MjData(self.m)
        mujoco.mj_resetDataKeyframe(self.m, self.d, 0)
        m = self.m
        self.dt = dt_ctrl
        self.nsub = int(round(dt_ctrl / m.opt.timestep))
        dev, gen = torch.device("cpu"), torch.Generator().manual_seed(int(seed))
        P = ctx.parts
        mk = lambda name, robot: P[name].make(1, dev, dt_ctrl, gen, False, robot)
        self.mass = float(m.body_subtreemass[m.body("chassis").id])
        self.cid = m.body("chassis").id
        self.gvpm = mk("gvpm", {})
        self.battery = mk("battery", {})
        self.drive = [mk("drive_front", {"axle": 0, "wheels": [0, 1]}), mk("drive_rear", {"axle": 1, "wheels": [2, 3]})]
        self.brakes = mk("brakes", {})
        self.steering = mk("steering", {})
        self.sites = {}
        def site(name):
            i = m.site(name).id
            return m.site_pos[i].copy(), m.site_quat[i].copy()
        self.lidars = {n: mk(n, {"scan": n}) for n in LIDARS if n in P}
        self.radars = {n: mk(n, {"scan": n}) for n in RADARS if n in P}
        self.cams = {}
        for n in CAMS:
            if n in P:
                cam = m.camera(n).id
                hf = 2 * math.degrees(math.atan(math.tan(math.radians(m.cam_fovy[cam]) / 2) * 16 / 9))
                self.cams[n] = mk(n, {"mount_quat": [float(x) for x in site(n)[1]], "hfov_deg": hf, "scan": n})
        self.scan_parts = dict(self.lidars, **self.radars)
        self.rays = {}
        for n, p in self.scan_parts.items():
            pos, q = site(n)
            R = np.zeros(9); mujoco.mju_quat2Mat(R, q)
            pt = p.pattern()
            self.rays[n] = dict(pos=pos, R=R.reshape(3, 3), dirs=np.asarray(pt["dirs"], float), max=pt["max_range_m"],
                                period=1.0 / pt["frame_rate_hz"], next=0.0, last=None, rates=None)
        self.act = {a: m.actuator(a).id for a in ["wheel_" + w for w in WHEELS] + ["steer_fl", "steer_fr"]}
        self.wadr = [m.jnt_dofadr[m.joint("wheel_" + w).id] for w in WHEELS]
        self.qadr = {j: m.jnt_qposadr[m.joint(j).id] for j in ["steer_fl", "steer_fr"] + ["wheel_" + w for w in WHEELS] + ["susp_" + w for w in WHEELS]}
        self.v_prev = np.zeros(3)
        self.fresh = torch.ones(1, dtype=torch.bool)
        self.t = 0.0
        self.cd_a = 0.5 * 1.204 * float(ctx.params.get("drag_cd", 0.33)) * float(ctx.params.get("frontal_area_m2", 2.75))
        self.crr = float(ctx.params.get("rolling_resistance", 0.011))
        self.spin = np.zeros(4)
        self.pw = 0.0

    def R_body(self):
        return self.d.xmat[self.cid].reshape(3, 3).copy()

    def _scan_tensors(self, T, key):
        """each sensor's latest scan (or its rates) as a tensor for the parts: made again only when a new frame was cast
        (a lidar casts 10 times a second, the physics steps 50: the same scan was copied five times over; the parts only
        read it)"""
        out = {}
        for n, r in self.rays.items():
            src = r[key]
            c = r.get("_t_" + key)
            if c is None or c[0] is not src:
                c = (src, T(src))
                r["_t_" + key] = c
            out[n] = c[1]
        return out

    def cast(self, name):
        np, mj, m, d = self.np, self.mj, self.m, self.d
        r = self.rays[name]
        Rb, pb = self.R_body(), self.d.xpos[self.cid].copy()
        org = pb + Rb @ r["pos"]
        W = (Rb @ r["R"] @ r["dirs"].T).T
        n = len(W)
        dist = np.zeros(n); gid = np.zeros(n, dtype=np.int32)
        mj.mj_multiRay(m, d, org, W.reshape(-1), np.array([1, 0, 0, 0, 0, 0], np.uint8), 1, -1, gid, dist, None, n, r["max"])
        dist[(gid < 0) | (dist > r["max"])] = -1.0
        v = d.qvel[:3]
        rates = W @ v                                    # closing speed of static things along each ray
        if name in self.radars:                          # radars: the ground is clutter, not a target
            hz = org[2] + W[:, 2] * dist
            dist[(dist > 0) & (hz < 0.15)] = -1.0
        r["last"], r["rates"] = dist, rates
        return dist

    def step(self, drive_cmd, brake_cmd, steer_cmd):
        np, torch, ec, d = self.np, self.torch, self.ec, self.d
        T = lambda a: torch.tensor(np.asarray(a, float)[None], dtype=torch.float32)
        # scans that are due
        for n, r in self.rays.items():
            if self.t >= r["next"] or r["last"] is None:
                self.cast(n)
                r["next"] = self.t + r["period"]
        Rb = self.R_body()
        v = d.qvel[:3].copy()
        acc_w = (v - self.v_prev) / self.dt
        self.v_prev = v
        w_wheels = np.array([d.qvel[a] for a in self.wadr])
        speed_fwd = float(Rb[:, 0] @ v)
        q = d.qpos[3:7].copy()
        tr = ec.Truth(t=self.t, dt=self.dt, fresh=self.fresh, base_quat=T(q), base_ang_vel_b=T(d.qvel[3:6]),
                      base_lin_vel_w=T(v), base_pos_w=T(d.qpos[:3]), base_lin_acc_b=T(Rb.T @ (acc_w + [0, 0, 9.81])),
                      scans=self._scan_tensors(T, "last"), scan_rates=self._scan_tensors(T, "rates"),
                      drive_cmd=T([drive_cmd, drive_cmd]), brake_cmd=T([brake_cmd]), steer_cmd=T([steer_cmd]),
                      wheel_speed=T(w_wheels), speed=T([speed_fwd]), drive_power_w=T([self.pw]))
        tq = np.zeros(4)
        for u in self.drive:
            o = u.update(tr)
            tq[u.wh] += o["wheel_torque"][0].numpy()
        tq += self.brakes.update(tr)["brake_torque"][0].numpy()
        st = self.steering.update(tr)["steer"][0].numpy()
        self.pw = sum(float(u.read()["power_w"][0]) for u in self.drive)
        for c in [self.gvpm, self.battery] + list(self.scan_parts.values()) + ([] if getattr(self, "skip_cam_parts", False) else list(self.cams.values())):
            c.update(tr)
        self.fresh = torch.zeros(1, dtype=torch.bool)
        for i, w in enumerate(WHEELS):
            d.ctrl[self.act["wheel_" + w]] = tq[i]
        d.ctrl[self.act["steer_fl"]], d.ctrl[self.act["steer_fr"]] = st
        # aerodynamic drag and rolling resistance on the body
        sp = float(np.linalg.norm(v))
        d.xfrc_applied[self.cid, :3] = -self.cd_a * sp * v - self.crr * self.mass * 9.81 * (v / max(sp, 0.3)) * min(sp / 0.3, 1.0)
        for _ in range(self.nsub):
            self.mj.mj_step(self.m, d)
        self.t += self.dt
        return {"wheel_torque": tq, "steer": st, "speed": speed_fwd}

    # the perception the controller gets: lidar points and radar detections in the vehicle frame
    def perception(self):
        np = self.np
        pts = []
        for n, p in self.lidars.items():
            o = p.read()
            ok = o["valid"][0].numpy()
            if ok.any():
                P = o["points"][0].numpy()[ok]
                r = self.rays[n]
                pts.append(P @ r["R"].T + r["pos"])
        radar = []
        for n, p in self.radars.items():
            o = p.read()
            r = self.rays[n]
            for rng, rate, az in o["targets"][0].numpy():
                if rng > 0:
                    a = math.radians(az)
                    x = r["pos"] + r["R"] @ np.array([rng * math.cos(a), rng * math.sin(a), 0.0])
                    radar.append((float(x[0]), float(x[1]), float(rate)))
        return (np.vstack(pts) if pts else None), radar

    def pose(self):
        o = self.gvpm.read()
        p = o["pos_w"][0].numpy()
        return (float(p[0]), float(p[1]), float(o["heading_rad"][0])), float(o["speed_mps"][0])


def simulate(ctx):
    import numpy as np
    P = ctx.params
    seed = int(P.get("seed", 1))
    v_city = float(P.get("city_speed_kmh", 50)) / 3.6
    lane = 3.5
    # ---- 1. the city drive
    car = Car(ctx, True, seed=seed)
    m, d = car.m, car.d
    route = _route(v_city, lane)
    D = _fn(ctx.parts["driver"], "Driver")(_settings(ctx.parts["driver"]), 2.988, car.mass,
                                         drive_force_n=(255 + 350) * 10.65 / 0.372 * 0.95, brake_force_n=2 * (3200 + 1700) / 0.372)
    for _ in range(int(1.0 / car.dt)):          # settle on the springs, brakes on
        car.step(0.0, 0.3, 0.0)
    car.t = 0.0
    car.fresh = car.torch.ones(1, dtype=car.torch.bool)
    rows, keys = [], []
    d0 = np.array(d.qpos[:3])
    T_END = float(P.get("drive_s", 40))
    stopped_at, first_seen, min_gap, lane_err, aeb = None, None, 1e9, [], False
    ped_x = 235.0
    while car.t < T_END:
        pose, v_est = car.pose()
        pts, radar = car.perception()
        D.perceive(pts, radar, pose, route)
        o = D.step(car.t, pose, v_est, route)
        s = car.step(o["drive"], o["brake"], o["steer"])
        x, y = float(d.qpos[0]), float(d.qpos[1])
        if o["obstacle_m"] is not None and first_seen is None and x > 160:
            first_seen = (round(car.t, 2), round(ped_x - 0.22 - (x + 2.36), 1))
        if "emergency" in o["mode"]:
            aeb = True
        gap = ped_x - 0.22 - (x + 2.36)
        if x > 170:
            min_gap = min(min_gap, gap)
        if stopped_at is None and x > 170 and abs(s["speed"]) < 0.05:
            stopped_at = round(car.t, 2)
        if x < 75 or 165 < x < 220:
            sn = route.nearest(x, y)
            rx, ry, _, _ = route.at(sn)
            lane_err.append(math.hypot(x - rx, y - ry))
        b = car.battery.read()
        hd = math.atan2(d.xmat[car.cid][3], d.xmat[car.cid][0])
        rows.append([round(car.t, 3), round(x, 3), round(y, 3), round(math.degrees(hd), 2), round(s["speed"] * 3.6, 2), round(o["target_speed"] * 3.6, 2),
                     round(o["drive"], 3), round(o["brake"], 3), round(math.degrees(o["steer"]), 2), round(math.degrees(float(s["steer"][0])), 2),
                     round(math.degrees(float(s["steer"][1])), 2), *[round(float(q), 1) for q in s["wheel_torque"]],
                     round(o["obstacle_m"], 2) if o["obstacle_m"] is not None else -1, round(float(b["power_w"][0]) / 1000, 2),
                     round(float(b["soc"][0]) * 100, 3), int(bool(car.brakes.read()["abs_active"][0])), o["mode"]])
        # the demo: every 0.05 s
        if abs(car.t / 0.05 - round(car.t / 0.05)) < 1e-6:
            j = {}
            for w in WHEELS:
                car.spin[WHEELS.index(w)] = math.degrees(d.qpos[car.qadr["wheel_" + w]])
                j["wheel_" + w] = round(float(car.spin[WHEELS.index(w)]), 1)
                j["susp_" + w] = round(float(d.qpos[car.qadr["susp_" + w]]), 4)
            for k in ("steer_fl", "steer_fr"):
                j[k] = round(math.degrees(d.qpos[car.qadr[k]]), 2)
            w_, x_, y_, z_ = d.qpos[3:7]
            keys.append({"t": round(car.t, 2), "ease": "linear", "joints": j,
                         "pos": [round(x - d0[0], 3), round(y - d0[1], 3), round(float(d.qpos[2] - d0[2]), 4)],
                         "quat": [round(float(q), 5) for q in (x_, y_, z_, w_)]})
        if stopped_at is not None and car.t > stopped_at + 3:
            break
    cols = ["t", "x", "y", "heading_deg", "speed_kmh", "target_kmh", "drive_cmd", "brake_cmd", "steer_cmd_deg", "steer_fl_deg", "steer_fr_deg",
            "T_fl", "T_fr", "T_rl", "T_rr", "obstacle_m", "battery_kw", "soc_pct", "abs", "mode"]
    with open(ctx.output("result", "drive.csv"), "w") as fh:
        fh.write(",".join(cols) + "\n")
        fh.write("\n".join(",".join(str(v) for v in r) for r in rows) + "\n")
    A = np.array([r[:-1] for r in rows], float)
    van_pass = A[(A[:, 1] > 108) & (A[:, 1] < 119)]
    drive_rep = {
        "top_speed_kmh": round(float(A[:, 4].max()), 1),
        "lane_keeping_error_m_max": round(max(lane_err), 3) if lane_err else None,
        "van_passed_with_lateral_offset_m": round(float(van_pass[:, 2].min()), 2) if len(van_pass) else None,
        "pedestrian_first_in_path_s_and_m": first_seen,
        "stopped_at_s": stopped_at, "stopped_gap_to_pedestrian_m": round(min_gap, 2),
        "emergency_braking": aeb, "energy_used_wh": round(float(car.battery.read()["energy_wh_used"][0]), 1),
        "mean_battery_kw": round(float(A[:, 16].mean()), 2), "distance_m": round(float(A[-1, 1]), 1)}
    ctx.log("City drive: up to %.1f km/h, lane kept within %s m, van passed %s m to the left; pedestrian in the path from %s; stopped %s m short of it at %s s."
            % (drive_rep["top_speed_kmh"], drive_rep["lane_keeping_error_m_max"], drive_rep["van_passed_with_lateral_offset_m"], first_seen,
               drive_rep["stopped_gap_to_pedestrian_m"], stopped_at))

    # ---- 2. the car's own figures, on an empty road
    tests = {}
    car = Car(ctx, False, seed=seed)
    for _ in range(int(1.0 / car.dt)):
        car.step(0.0, 0.3, 0.0)
    t0, x0 = car.t, float(car.d.qpos[0])
    while car.t - t0 < 15:
        s = car.step(1.0, 0.0, 0.0)
        if s["speed"] >= 100 / 3.6:
            break
    tests["zero_to_100_kmh_s"] = round(car.t - t0, 2)
    tests["zero_to_100_distance_m"] = round(float(car.d.qpos[0]) - x0, 1)
    t1, x1 = car.t, float(car.d.qpos[0])
    abs_time0 = car.brakes.abs_time
    while car.t - t1 < 10:
        s = car.step(0.0, 1.0, 0.0)
        if s["speed"] < 0.1:
            break
    tests["braking_100_to_0_m"] = round(float(car.d.qpos[0]) - x1, 1)
    tests["braking_100_to_0_s"] = round(car.t - t1, 2)
    tests["abs_active_s"] = round(car.brakes.abs_time - abs_time0, 2)
    tests["mean_decel_g"] = round((100 / 3.6) ** 2 / (2 * max(tests["braking_100_to_0_m"], 0.1)) / 9.81, 2)
    car = Car(ctx, False, seed=seed)
    for _ in range(int(1.0 / car.dt)):
        car.step(0.0, 0.3, 0.0)
    path = []
    vt = 2.5
    t0 = car.t
    while car.t - t0 < 22:
        v = float(car.np.linalg.norm(car.d.qvel[:2]))
        s = car.step(max(0.0, min(0.15, (vt - v) * 0.2)), 0.0, math.radians(40))
        if car.t - t0 > 8:
            # the outer front wheel's outside edge (the kerb-to-kerb figure is measured there)
            Rb = car.R_body()
            pw = car.d.xpos[car.cid] + Rb @ np.array([1.495, -0.88 - 0.125, 0])
            path.append(pw[:2].copy())
    Q = np.array(path)
    c = Q.mean(0)
    tests["turning_circle_kerb_to_kerb_m"] = round(2 * float(np.linalg.norm(Q - c, axis=1).mean()), 2)
    ref = {"zero_to_100_kmh_s": "Hyundai: 5.2 s (AWD 72.6 kWh) to 5.3 s (77.4 kWh)", "braking_100_to_0_m": "IONIQ 5 tests: about 35-38 m",
           "turning_circle_kerb_to_kerb_m": "Hyundai: 11.98 m"}
    ctx.log("Own figures: 0-100 km/h %.2f s (%s); 100-0 km/h %.1f m (%s); turning circle %.2f m (%s)."
            % (tests["zero_to_100_kmh_s"], ref["zero_to_100_kmh_s"], tests["braking_100_to_0_m"], ref["braking_100_to_0_m"],
               tests["turning_circle_kerb_to_kerb_m"], ref["turning_circle_kerb_to_kerb_m"]))
    rep = {"mass_kg": round(car.mass, 1), "city_drive": drive_rep, "tests": tests, "published": ref,
           "sensors": {"lidars": len(car.lidars), "radars": len(car.radars), "cameras": len(car.cams), "gnss_imu": 1}}
    ctx.write_json("result", "report.json", rep)
    if keys:
        keys[0]["label"] = "Pulling away"
        def mark(xpos, label):
            k = min(keys, key=lambda e: abs(e["pos"][0] - xpos))
            k["label"] = label
        mark(60, "50 km/h, lane kept")
        mark(88, "Lane change round the parked van")
        mark(150, "Back into the lane")
        if first_seen:
            k = min(keys, key=lambda e: abs(e["t"] - first_seen[0]))
            k["label"] = "Pedestrian seen by the lidars and radars"
        if stopped_at:
            k = min(keys, key=lambda e: abs(e["t"] - stopped_at))
            k["label"] = "Stopped %.1f m short" % min_gap
        demo = {"format": "esasim.demo/1", "title": "Robotaxi (IONIQ 5 class, simplified) · city drive", "units": "deg", "loop": True, "ease": "linear",
                "note": "From this block's MuJoCo drive with its parts in the loop: the controller follows the route from the GVPM's pose, "
                        "changes lane round a parked van and stops for a pedestrian its lidars and radars see. The van and the pedestrian are "
                        "not drawn here. Suspension travel in metres.",
                "keyframes": keys}
        ctx.write_json("result", "demo.json", demo)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(4, 1, figsize=(10, 11))
        ax[0].plot(A[:, 1], A[:, 2], label="path"); ax[0].add_patch(plt.Rectangle((110.9, -1.0), 5.2, 2.0, color="0.6", label="parked van"))
        ax[0].plot([ped_x], [0.2], "o", color="C3", label="pedestrian"); ax[0].axhline(1.75, color="0.8", ls="--"); ax[0].set_ylim(-3, 7)
        ax[0].set_xlabel("x, m"); ax[0].set_ylabel("y, m"); ax[0].legend(loc="upper right"); ax[0].set_title("City drive (lanes 3.5 m)")
        ax[1].plot(A[:, 0], A[:, 4], label="speed"); ax[1].plot(A[:, 0], A[:, 5], "--", label="target"); ax[1].set_ylabel("km/h"); ax[1].legend(loc="upper right")
        ax[2].plot(A[:, 0], A[:, 15], label="obstacle in the path (lidar, radar), m"); ax[2].plot(A[:, 0], A[:, 8], label="steering, deg")
        ax[2].legend(loc="upper right")
        ax[3].plot(A[:, 0], A[:, 11:15]); ax[3].set_ylabel("wheel torque, N m"); ax[3].set_xlabel("s")
        fig.suptitle("Robotaxi (IONIQ 5 class, simplified) (MuJoCo, parts in the loop)")
        fig.tight_layout()
        fig.savefig(ctx.output("result", "drive.png"), dpi=90)
    except Exception as e:
        ctx.log("No chart: %s" % e)
    return rep

# ── The city: six pieces of the city kit joined street to street, its road network, the route and its traffic lights ──
#
# Frame: x east, y north, z up, metres (the 3D view's frame). The pieces are glTF (y up): a point (x, y, z) of a piece is
# (x, -z, y) here, then turned by the piece's angle about z and moved to its place.
#
# The streets of the kit: two lanes of 3.7 m with a dashed centre line, parking bays on the outer side of the edge streets.
# Their centre lines were measured on the pieces' paint (lanes_white): the pieces are placed so that their edge streets lie
# on top of each other, lane on lane.
import math

TILES = [  # (asset name starts with, x, y, z, angle deg): two rows of three, joined street to street
    ("procedural_city_5", -259.8, 0.0, 0.0, 180.0),      # north row
    ("procedural_city_5", 0.0, 0.0, 0.004, 0.0),
    ("new_york_city", 298.0, 0.4, 0.008, 0.0),
    ("procedural_city_5", -239.9, -240.0, 0.002, 0.0),   # south row: its north avenue is the north row's south avenue
    ("procedural_city_5", 0.0, -240.0, 0.006, 180.0),
    ("procedural_city_5", 259.8, -240.0, 0.010, 0.0),
]
# the street centre lines of each piece, in its own glTF frame: streets along z at these x, and along x at these z
STREETS = {
    "procedural_city_5": {"x": [-129.9, -60.0, 0.0, 60.0, 119.95], "z": [-120.05, -60.0, 0.0, 60.0, 119.95]},
    "new_york_city": {"x": [-178.05, -93.95, -34.1, 54.5], "z": [-60.05, 0.0, 60.5, 121.1]},
}
LANE_W = 3.7                 # m, each way
KEEP_RIGHT = LANE_W / 2      # the car's line: the middle of the right-hand lane
SPEED_LIMIT = 30 / 3.6       # 30 km/h: the most any street of this city allows (a city-centre limit)
# where the city is on the Earth (for the GNSS fix and the map): lower Manhattan, the origin at the middle piece's centre
LAT0, LON0 = 40.7128, -74.0060


def to_world(tile, px, pz):
    """a point of a piece's glTF ground plane (x, z) in the city's frame (x, y)"""
    _, X, Y, _, ang = tile
    x, y = px, -pz
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    return c * x - s * y + X, s * x + c * y + Y


def latlon(x, y):
    """the city's frame to latitude and longitude (a local tangent plane: right to a few cm over a kilometre)"""
    R = 6378137.0
    return LAT0 + math.degrees(y / R), LON0 + math.degrees(x / (R * math.cos(math.radians(LAT0))))


# ── the pieces' meshes ──────────────────────────────────────────────────────────────────────────────────────────────
PAINT = {}   # the white street paint (stop lines, lane lines): its triangles' corners on the ground, (n, 3, 2), for the stop lines


def readable_input(path, wait_s=480.0):
    """an input file that can be opened now. On a worker running two drives side by side, the copy of an input that a
    task was given is sometimes held by the system for minutes (Permission denied); the same file given to another task
    of the run (or of an earlier run) is then used instead, and failing that it waits for it"""
    import glob
    t0 = time.time()
    while True:
        try:
            with open(path, "rb") as fh:
                fh.read(16)
            return path
        except PermissionError:
            pass
        # ...\jobs\<run>\<task>\inputs\<port>\<node>\<file>: the same file in the other tasks' inputs
        parts = os.path.normpath(path).split(os.sep)
        if "inputs" in parts:
            k = len(parts) - 1 - parts[::-1].index("inputs")
            run_dir = os.sep.join(parts[:k - 1])
            rest = os.sep.join(parts[k:])
            try:
                want = os.path.getsize(path)
            except OSError:
                want = None
            for q in sorted(glob.glob(os.path.join(run_dir, "*", rest)), reverse=True) + sorted(glob.glob(os.path.join(os.path.dirname(run_dir), "*", "*", rest)), reverse=True):
                if os.path.normpath(q) == os.path.normpath(path):
                    continue
                try:
                    if want is not None and os.path.getsize(q) != want:
                        continue
                    with open(q, "rb") as fh:
                        fh.read(16)
                    return q
                except OSError:
                    continue
        if time.time() - t0 > wait_s:
            raise PermissionError("cannot open %s (held by the system for %.0f s)" % (path, time.time() - t0))
        time.sleep(3.0)


def load_meshes(paths):
    """every triangle of the three pieces in the city's frame: V (n, 3) float32, F (m, 3) uint32, and the material class of
    each triangle: 0 street (asphalt, paint, decals), 1 kerb and sidewalk, 2 everything that stands (buildings, trees, poles)"""
    import numpy as np
    import trimesh
    V, F, K = [], [], []
    nv = 0
    cache = {}
    for tile in TILES:
        name, X, Y, Z, ang = tile
        p = sorted((q for q in paths if os.path.basename(q).startswith(name)), key=lambda q: (".preview." in q.lower(), q))
        if not p:
            raise RuntimeError("The city needs %s*.glb in its City input (the marketplace's city pieces)." % name)
        if name not in cache:
            cache[name] = trimesh.load(readable_input(p[0]), force="scene")
        sc = cache[name]
        c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        for node in sc.graph.nodes_geometry:
            T, gname = sc.graph[node]
            g = sc.geometry[gname]
            if not hasattr(g, "faces") or len(g.faces) == 0:
                continue
            m = (getattr(getattr(g.visual, "material", None), "name", None) or "").lower()
            v = trimesh.transformations.transform_points(g.vertices, T)
            x, y, z = v[:, 0], -v[:, 2], v[:, 1]
            w = np.c_[c * x - s * y + X, s * x + c * y + Y, z + Z]
            if "decal" in m:
                continue      # stains and patches painted on the street: the 3D view draws them; a lidar sees the asphalt
                              # under them (some float 0.4 m up in the pieces, and would read as a low wall across the lane)
            k = 0 if ("street" in m or "lanes" in m) else 1 if ("side_walk" in m or "curb" in m) else 2
            if "lanes_white" in m:
                PAINT.setdefault("tri", []).append(w[g.faces][:, :, :2].astype(np.float32))
            V.append(w); F.append(g.faces + nv); K.append(np.full(len(g.faces), k, np.uint8)); nv += len(w)
    return np.vstack(V).astype(np.float32), np.vstack(F).astype(np.uint32), np.concatenate(K)


def kerb_raster(V, F, K, cell=0.5):
    """a top view of the kerbs and sidewalks (True where a car cannot drive), cell metres a pixel"""
    import numpy as np
    from PIL import Image, ImageDraw
    sel = F[K == 1]
    lo = V[:, :2].min(0) - 5
    hi = V[:, :2].max(0) + 5
    W, H = int((hi[0] - lo[0]) / cell) + 1, int((hi[1] - lo[1]) / cell) + 1
    im = Image.new("1", (W, H), 0)
    dr = ImageDraw.Draw(im)
    P = (V[:, :2] - lo) / cell
    for tri in sel:
        dr.polygon([tuple(P[i]) for i in tri], fill=1)
    return {"img": np.array(im, bool), "lo": lo, "cell": cell}


def blocked(R, x, y):
    i = int((x - R["lo"][0]) / R["cell"]); j = int((y - R["lo"][1]) / R["cell"])
    img = R["img"]
    if i < 0 or j < 0 or j >= img.shape[0] or i >= img.shape[1]:
        return True
    return bool(img[j, i])


# ── the road network ────────────────────────────────────────────────────────────────────────────────────────────────
class Roads:
    """the streets' centre lines, the intersections where they cross, and the street segments between them"""

    def __init__(self, raster, bounds):
        import numpy as np
        self.R = raster
        lines = []  # (kind "v" (north-south, x fixed) or "h" (east-west, y fixed), value, tile index, extent lo, hi)
        for ti, tile in enumerate(TILES):
            st = STREETS[tile[0]]
            # the piece's extent in the city's frame
            for gx in st["x"]:
                a = to_world(tile, gx, 0.0); b = to_world(tile, gx, 10.0)
                if abs(a[0] - b[0]) < 1e-6:
                    lines.append(("v", a[0], ti))
                else:
                    lines.append(("h", a[1], ti))
            for gz in st["z"]:
                a = to_world(tile, 0.0, gz); b = to_world(tile, 10.0, gz)
                if abs(a[1] - b[1]) < 1e-6:
                    lines.append(("h", a[1], ti))
                else:
                    lines.append(("v", a[0], ti))
        self.lines = lines
        # each piece's rectangle in the city's frame (its streets end at its edges)
        self.tile_box = bounds
        # intersections: a north-south and an east-west street of the same piece cross where neither is blocked
        nodes = []
        for ti in range(len(TILES)):
            V = [l for l in lines if l[2] == ti and l[0] == "v"]
            H = [l for l in lines if l[2] == ti and l[0] == "h"]
            for v in V:
                for h in H:
                    x, y = v[1], h[1]
                    if not blocked(raster, x, y):
                        nodes.append([x, y, ti])
        # pieces that share an edge street share its intersections: merge nodes closer than 2.5 m
        merged = []
        for n in nodes:
            for m in merged:
                if math.hypot(m[0] - n[0], m[1] - n[1]) < 2.5:
                    m[3].append(n)
                    break
            else:
                merged.append([n[0], n[1], n[2], [n]])
        self.nodes = [(sum(q[0] for q in m[3]) / len(m[3]), sum(q[1] for q in m[3]) / len(m[3])) for m in merged]
        # segments: neighbouring intersections on the same street, if the street between them is clear of kerbs
        adj = {i: [] for i in range(len(self.nodes))}
        P = np.array(self.nodes)
        for kind in ("v", "h"):
            ax = 0 if kind == "v" else 1      # a north-south street keeps x; it runs along y
            groups = {}
            for i, (x, y) in enumerate(self.nodes):
                key = round((x if kind == "v" else y) / 3.0)
                groups.setdefault(key, []).append(i)
            for key, idx in groups.items():
                idx.sort(key=lambda i: self.nodes[i][1 - ax])
                for a, b in zip(idx, idx[1:]):
                    (x0, y0), (x1, y1) = self.nodes[a], self.nodes[b]
                    L = math.hypot(x1 - x0, y1 - y0)
                    if L < 20:
                        continue
                    ok = all(not blocked(raster, x0 + (x1 - x0) * u, y0 + (y1 - y0) * u)
                             for u in [k / max(2, int(L / 2)) for k in range(1, max(2, int(L / 2)))])
                    if ok:
                        adj[a].append(b); adj[b].append(a)
        self.adj = adj
        self.P = P

    def heading(self, a, b):
        (x0, y0), (x1, y1) = self.nodes[a], self.nodes[b]
        return math.atan2(y1 - y0, x1 - x0)

    def route(self, rng, length_m=3000.0, start=None):
        """a drive through the city as a list of intersections: it does not turn back, prefers going on to turning, and
        avoids streets it has already driven (a taxi going somewhere, not a random walk)"""
        deg = {i: len(a) for i, a in self.adj.items()}
        cands = [i for i in self.adj if deg[i] >= 3]
        a = start if start is not None else int(rng.choice(cands))
        b = int(rng.choice(self.adj[a]))
        seq, used, L = [a, b], {(a, b), (b, a)}, 0.0
        L += math.hypot(*(self.P[b] - self.P[a]))
        while L < length_m:
            cur, prev = seq[-1], seq[-2]
            hin = self.heading(prev, cur)
            opts = []
            for n in self.adj[cur]:
                if n == prev:
                    continue
                turn = math.atan2(math.sin(self.heading(cur, n) - hin), math.cos(self.heading(cur, n) - hin))
                w = 1.0 if abs(turn) < 0.3 else 0.55
                if (cur, n) in used:
                    w *= 0.05
                opts.append((n, w))
            if not opts:
                opts = [(prev, 1.0)]
            ws = [w for _, w in opts]
            n = opts[int(rng.choice(len(opts), p=[w / sum(ws) for w in ws]))][0]
            used.add((cur, n)); used.add((n, cur))
            L += math.hypot(*(self.P[n] - self.P[cur]))
            seq.append(n)
        return seq


# ── the car's path along a route: the right-hand lane, round the corners, with a speed at each point ────────────────
CRUISE = 0.95 * SPEED_LIMIT   # the teacher keeps a little under the limit (28.5 km/h on a 30 km/h street)


def lane_path(roads, seq, a_lat=1.6, a_brake=1.2, r_right=9.5, r_left=12.0, step=0.5, pull_over=False):
    """points (x, y, speed limit) every `step` m along the route's right-hand lane; the corners are arcs (a right turn
    round the kerb, wide enough that the rear wheel clears it, a left turn wide across the intersection); the speed is the limit, slowed for each corner
    (lateral acceleration a_lat) and for the braking before it. Also the stop lines: for each intersection the car goes
    through, the distance along the path of its stop line and the way it comes in (north-south or east-west)."""
    import numpy as np
    P = [np.array(roads.nodes[i], float) for i in seq]
    pts, stops = [], []
    def seg_dir(a, b):
        d = b - a
        return d / max(np.linalg.norm(d), 1e-9)
    def right(d):
        return np.array([d[1], -d[0]])
    # lane lines between consecutive intersections, cut back at each end for the corner
    cur = P[0] + right(seg_dir(P[0], P[1])) * KEEP_RIGHT
    pts.append(cur.copy())
    for k in range(1, len(P) - 1):
        a, b, c = P[k - 1], P[k], P[k + 1]
        d1, d2 = seg_dir(a, b), seg_dir(b, c)
        turn = math.atan2(d1[0] * d2[1] - d1[1] * d2[0], float(d1 @ d2))
        o1, o2 = b + right(d1) * KEEP_RIGHT, b + right(d2) * KEEP_RIGHT
        # where the front bumper stops on red: 1.2 m before the painted stop line of this approach (found on the city's
        # paint; 13.8 m from the centre where there is none)
        if abs(turn) < 2.8:
            stops.append({"node": seq[k], "dir": "ns" if abs(d1[1]) > abs(d1[0]) else "ew", "pt": (b - d1 * _stop_dist(b, d1) + right(d1) * KEEP_RIGHT)})
        if abs(turn) < 0.15:  # straight on
            pts += _line(cur, o1 + d1 * 0.0, step); cur = o1
            continue
        if abs(turn) > 2.8:   # a U-turn: drive to the intersection and round in a tight loop (rare: dead ends)
            r = LANE_W
            pts += _line(cur, o1, step)
            ctr = o1 - right(d1) * r
            a0 = math.atan2(o1[1] - ctr[1], o1[0] - ctr[0])
            for q in np.linspace(0, math.pi, 24)[1:]:
                pts.append(ctr + r * np.array([math.cos(a0 + q), math.sin(a0 + q)]))
            cur = pts[-1].copy()
            continue
        # the corner of the two lane lines, and the arc of radius r tangent to both
        # lane line 1: o1 + t d1 ; lane line 2: o2 + u d2 -> their crossing
        A = np.array([d1, -d2]).T
        t, u = np.linalg.solve(A, o2 - o1)
        X = o1 + t * d1
        half = abs(turn) / 2
        n_in = np.array([-d1[1], d1[0]]) * (1 if turn > 0 else -1)
        # the radius: the usual one unless the car's body would sweep over the kerb, a post or a railing at this corner
        # (corners differ: narrow streets, round or square kerbs): then the radius among a few that touches least
        # a right turn may also swing out a little first, within its own lane (up to 0.8 m: the lane is 3.7 m, the car
        # 1.9 m), as a driver keeps off a tight corner; the line eases out over LB m before the corner and back after it
        cands = ([r_right, 8.0, 6.5, 11.0, 7.2] if turn < 0 else [r_left, 10.0, 14.0, 8.5])
        shifts = [0.0, 0.4, 0.8] if turn < 0 else [0.0]
        LB = 10.0
        best = None
        for w in shifts:
            Xw = X - right(d1) * w - right(d2) * w if w else X
            for rc in cands:
                back_ = rc * math.tan(half)
                if w and float((Xw - d1 * (back_ + LB) - cur) @ d1) < 0.5:
                    continue                                    # no room to swing out after the last corner
                tall, kerb = _corner_hits(Xw, d1, n_in, rc, turn, half)
                score = 10 * tall + kerb + 1.5 * w + 0.08 * abs(rc - cands[0])
                if best is None or score < best[0]:
                    best = (score, rc, w, Xw)
            if best[0] < 1.5 * (w + 0.4):
                break                                           # clean enough: no need to swing out (further)
        _, r, w, Xw = best
        back = r * math.tan(half)
        p_in, p_out = Xw - d1 * back, Xw + d2 * back
        if w:
            q0 = p_in - d1 * LB + right(d1) * w                  # where it leaves the lane's middle
            pts += _line(cur, q0, step)
            for t_ in np.linspace(0, 1, int(LB / step) + 1)[1:]:
                sm = t_ * t_ * (3 - 2 * t_)
                pts.append(p_in - d1 * LB * (1 - t_) + right(d1) * w * (1 - sm))
        else:
            pts += _line(cur, p_in, step)
        ctr = p_in + n_in * r
        a0 = math.atan2(p_in[1] - ctr[1], p_in[0] - ctr[0])
        n = max(4, int(abs(turn) * r / step))
        for q in np.linspace(0, turn, n + 1)[1:]:
            pts.append(ctr + r * np.array([math.cos(a0 + q), math.sin(a0 + q)]))
        if w:
            for t_ in np.linspace(0, 1, int(LB / step) + 1)[1:]:
                sm = t_ * t_ * (3 - 2 * t_)
                pts.append(p_out + d2 * LB * t_ + right(d2) * w * sm)
            cur = pts[-1].copy()
        else:
            cur = p_out.copy()
    d_last = seg_dir(P[-2], P[-1])
    if pull_over:
        # a robotaxi's stop: in the middle of the last block (never in a crosswalk or an intersection), pulled over to the
        # kerb so the passenger steps out onto the sidewalk: the lane's line eases right over 18 m to 0.35 m from the kerb
        L_last = float(np.linalg.norm(P[-1] - P[-2]))
        back_e = max(14.0, min(0.5 * L_last, L_last - 24.0))
        lane_end = P[-1] + right(d_last) * KEEP_RIGHT - d_last * back_e
        kd = 9.0
        for f in (0.0, 5.0, 10.0, 15.0, 20.0):
            q0 = lane_end - d_last * f
            for off in np.arange(0.0, 8.0, 0.1):
                q = q0 + right(d_last) * off
                if blocked(roads.R, q[0], q[1]):
                    kd = min(kd, float(off))
                    break
        side = max(0.0, min(kd - 0.95 - 0.5, 3.5))
        start_sh = lane_end - d_last * 18.0
        if side > 0.05 and float((start_sh - cur) @ d_last) > 0.5:
            pts += _line(cur, start_sh, step)
            for t_ in np.linspace(0, 1, int(18.0 / step) + 1)[1:]:
                sm = t_ * t_ * (3 - 2 * t_)
                pts.append(start_sh + d_last * 18.0 * t_ + right(d_last) * side * sm)
        else:
            pts += _line(cur, lane_end + right(d_last) * side, step)
    else:
        end = P[-1] + right(d_last) * KEEP_RIGHT - d_last * 14.0
        pts += _line(cur, end, step)
    Q = np.array(pts)
    keep = np.r_[True, np.linalg.norm(np.diff(Q, axis=0), axis=1) > 0.05]
    Q = Q[keep]
    # each street's own limit (the city's map): 5% under it, along the stretch of the path on that street
    cap = np.full(len(Q), CRUISE)
    lim = getattr(roads, "limit", None)
    if lim and len(seq) >= 2:
        SA = np.array([roads.nodes[a] for a in seq[:-1]], float); SB = np.array([roads.nodes[b] for b in seq[1:]], float)
        LV = np.array([lim.get((a, b), SPEED_LIMIT) for a, b in zip(seq[:-1], seq[1:])], float)
        dd = SB - SA; L2 = np.maximum((dd ** 2).sum(1), 1e-6)
        tt = np.clip(((Q[:, None, :2] - SA[None]) * dd[None]).sum(2) / L2[None], 0, 1)
        dist = np.linalg.norm(Q[:, None, :2] - (SA[None] + tt[..., None] * dd[None]), axis=2)
        cap = 0.95 * LV[dist.argmin(1)]
    seg = np.linalg.norm(np.diff(Q, axis=0), axis=1)
    s = np.r_[0, np.cumsum(seg)]
    # the speed: limit, corners (curvature from three points), braking before them, gentle start and stop
    hd = np.unwrap(np.arctan2(np.diff(Q[:, 1]), np.diff(Q[:, 0])))
    kappa = np.r_[0, np.abs(np.diff(hd)) / np.maximum(seg[1:], 1e-3), 0]
    v = np.minimum(cap, np.sqrt(a_lat / np.maximum(kappa, 1e-6)))
    for i in range(len(v) - 2, -1, -1):
        v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * a_brake * seg[i]))
    v[-1] = 0.0
    for i in range(len(v) - 2, -1, -1):
        v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * a_brake * seg[i]))
    # where each stop line is along the path
    for st in stops:
        d2 = ((Q - st["pt"]) ** 2).sum(1)
        st["s"] = float(s[int(d2.argmin())])
        st["pt"] = [round(float(st["pt"][0]), 2), round(float(st["pt"][1]), 2)]
    return np.c_[Q, v], stops


def _stop_dist(b, d1):
    """how far before the intersection's centre b the front bumper should stop, coming along d1: 1.2 m before the white
    stop line painted across this approach's lane (a stripe across the lane: wide across, narrow along), the nearest to
    the centre beyond the crosswalk (6 to 25 m out); 13.8 m when the paint shows none"""
    import numpy as np
    T = PAINT.get("all")
    if T is None and PAINT.get("tri"):
        T = PAINT["all"] = np.concatenate(PAINT["tri"])
        PAINT["c"] = T.mean(1)
    if T is None or not len(T):
        return 13.8
    rt = np.array([d1[1], -d1[0]])
    C = PAINT["c"]
    rel = C - np.asarray(b, float)
    a = -(rel @ np.asarray(d1, float))                 # distance before the centre, along the approach
    sd = rel @ rt                                      # to the right of the street's centre line (the car's lane: + side)
    sel = np.where((a > 6.0) & (a < 25.0) & (sd > -0.3) & (sd < 4.0))[0]
    best = None
    for i in sel:
        P = T[i] - np.asarray(b, float)
        al = -(P @ np.asarray(d1, float)); ac = P @ rt
        if np.ptp(ac) >= 1.0 and np.ptp(al) <= 0.8:     # a stripe across the lane
            near = float(al.max())                        # its edge on the car's side
            if best is None or near < best:
                best = near
    return 13.8 if best is None else best + 1.2


def _corner_hits(X, d1, n_in, r, turn, half):
    """what the car's body sweeps over along a corner arc of radius r (its sides with a 0.25 m margin, the rear wheel's
    inner track): (tall, kerb) = the points over something tall (a post, a railing, a bench: over 0.3 m on the city's
    height map) and over a kerb or sidewalk"""
    import numpy as np
    W_ = globals().get("WORLD") or {}
    H = W_.get("H")
    if H is None:
        return 0, 0
    back = r * math.tan(half)
    p_in = X - d1 * back
    ctr = p_in + n_in * r
    a0 = math.atan2(p_in[1] - ctr[1], p_in[0] - ctr[0])
    off = r - math.sqrt(max(r * r - 9.0, 0.1))          # the rear wheels' track inside the front's (3 m wheelbase)
    tall = kerb = 0
    for q in np.linspace(0, turn, 28):
        p = ctr + r * np.array([math.cos(a0 + q), math.sin(a0 + q)])
        ni = (ctr - p) / r
        for side in (1.2 + off, 0.95 + off, -1.2):      # the inner side with a margin, the inner side, the outer side
            x, y = p + ni * side
            ii = int(round((x - W_["x0"]) / W_["cell"])); jj = int(round((y - W_["y0"]) / W_["cell"]))
            if 0 <= jj < H.shape[0] and 0 <= ii < H.shape[1]:
                h = H[jj, ii]
                if h > 0.3:
                    tall += 1
                elif h > 0.08:
                    kerb += 1
    return tall, kerb


def _line(a, b, step):
    import numpy as np
    L = float(np.linalg.norm(b - a))
    n = max(1, int(L / step))
    return [a + (b - a) * (k / n) for k in range(1, n + 1)]


# ── traffic lights ──────────────────────────────────────────────────────────────────────────────────────────────────
class Signals:
    """a fixed-time light at each intersection with four streets (or three): north-south green, yellow, all red, east-west
    green, yellow, all red; each intersection starts at its own point of the cycle (a green wave needs a plan; these are
    not coordinated, like many downtown grids at night)"""

    def __init__(self, roads, rng, green=22.0, yellow=3.5, all_red=1.5):
        self.g, self.y, self.r = green, yellow, all_red
        self.cycle = 2 * (green + yellow + all_red)
        self.nodes = [i for i, a in roads.adj.items() if len(a) >= 3]
        # coordinated: a green wave along the north-south streets at about 40 km/h (each light turns green when a car that
        # left the one before it on green gets there), so the lights along an avenue go green one after another
        P = roads.nodes
        self.offset = {i: float((-P[i][1] / 11.0) % self.cycle) for i in self.nodes}

    def state(self, node, t):
        """for each way in: 'ns' and 'ew' -> 'green', 'yellow' or 'red' (no light: None)"""
        if node not in self.offset:
            return None
        u = (t + self.offset[node]) % self.cycle
        half = self.g + self.y + self.r
        def one(v):
            return "green" if v < self.g else "yellow" if v < self.g + self.y else "red"
        if u < half:
            return {"ns": one(u), "ew": "red"}
        return {"ns": "red", "ew": one(u - half)}

    def time_left(self, node, t, way):
        """seconds until the light for `way` changes"""
        u = (t + self.offset[node]) % self.cycle
        half = self.g + self.y + self.r
        v = u if way == "ns" else (u - half) % self.cycle
        for edge in (self.g, self.g + self.y, half, self.cycle):
            if v < edge:
                return edge - v
        return 0.0


# ── trips: the shortest way between intersections, the streets' names, the turns along a route ───────────────────────
def _shortest(roads, a, b, ban=None, turn_m=30.0, left_m=30.0):
    """the best way from intersection a to b: Dijkstra over (intersection, the one it came from), each street segment
    its length, each turn turn_m more and a left turn (across the oncoming lane) left_m more again, so the route
    goes straight and turns seldom, the way a driver would; ban: a first segment (a, n) not to take (no turning back)"""
    import heapq
    P = roads.nodes
    def hd(u, v):
        return math.atan2(P[v][1] - P[u][1], P[v][0] - P[u][0])
    start = (a, -1)
    dist, prev = {start: 0.0}, {}
    hq = [(0.0, a, -1)]
    best = None
    while hq:
        dd, u, w = heapq.heappop(hq)
        if dd > dist.get((u, w), 1e18):
            continue
        if u == b:
            best = (u, w)
            break
        for v in roads.adj[u]:
            if v == w:
                continue
            if ban is not None and u == ban[0] and v == ban[1] and w == -1:
                continue
            cost = math.hypot(P[v][0] - P[u][0], P[v][1] - P[u][1])
            if w != -1:
                t = math.atan2(math.sin(hd(u, v) - hd(w, u)), math.cos(hd(u, v) - hd(w, u)))
                if abs(t) > 0.3:
                    cost += turn_m + (left_m if t > 0 else 0.0)
            nd = dd + cost
            if nd < dist.get((v, u), 1e18):
                dist[(v, u)], prev[(v, u)] = nd, (u, w)
                heapq.heappush(hq, (nd, v, u))
    if best is None:
        return None
    seq, st = [], best
    while st in prev or st == start:
        seq.append(st[0])
        if st == start:
            break
        st = prev[st]
    return seq[::-1]


Roads.shortest = _shortest


def _nearest_node(roads, x, y):
    import numpy as np
    d = ((roads.P - np.array([x, y])) ** 2).sum(1)
    return int(d.argmin())


Roads.nearest_node = _nearest_node


def _ordinal(n):
    return "%d%s" % (n, "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th"))


def _name_streets(roads):
    """Manhattan-style names: the north-south streets are avenues, numbered from the east (1st Ave at the east edge); the
    east-west ones are streets, numbered from the south (W 10th St at the south edge, every block two numbers up)"""
    xs = sorted({round(x / 3.0) for x, _ in roads.nodes}, reverse=True)
    ys = sorted({round(y / 3.0) for _, y in roads.nodes})
    # merge lines closer than 6 m (pieces whose edge streets meet a metre apart)
    def merge(vals):
        out = []
        for v in vals:
            if not out or abs(v - out[-1][-1]) > 2:
                out.append([v])
            else:
                out[-1].append(v)
        return out
    av = {}
    for k, grp in enumerate(merge(xs)):
        for v in grp:
            av[v] = _ordinal(k + 1) + " Ave"
    st = {}
    for k, grp in enumerate(merge(ys)):
        for v in grp:
            st[v] = "W " + _ordinal(10 + 2 * k) + " St"
    roads.avenue, roads.street = av, st


def _street_of(roads, a, b):
    """the name of the street from intersection a to b"""
    (x0, y0), (x1, y1) = roads.nodes[a], roads.nodes[b]
    if not hasattr(roads, "avenue"):
        _name_streets(roads)
    if abs(x1 - x0) < abs(y1 - y0):
        return roads.avenue.get(round(x0 / 3.0), "Avenue")
    return roads.street.get(round(y0 / 3.0), "Street")


Roads.street_of = _street_of


def maneuvers(roads, seq, pts):
    """the turns along a route: [{s, turn: left | right | straight | u-turn | arrive, onto: street name, node}], s the
    distance along the path at the intersection"""
    import numpy as np
    Q = pts[:, :2]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]
    out = []
    last_i = 0
    for k in range(1, len(seq) - 1):
        a, b, c = (np.array(roads.nodes[i]) for i in (seq[k - 1], seq[k], seq[k + 1]))
        d1, d2 = b - a, c - b
        turn = math.atan2(d1[0] * d2[1] - d1[1] * d2[0], float(d1 @ d2))
        kind = "straight" if abs(turn) < 0.3 else "u-turn" if abs(turn) > 2.8 else "left" if turn > 0 else "right"
        # the path point nearest the intersection, searched forward from the last one (the route may cross itself)
        lo = last_i
        hi = min(len(Q), lo + 2000)
        j = lo + int(((Q[lo:hi] - b) ** 2).sum(1).argmin())
        last_i = j
        out.append({"s": float(s[j]), "turn": kind, "onto": roads.street_of(seq[k], seq[k + 1]), "node": int(seq[k])})
    out.append({"s": float(s[-1]), "turn": "arrive", "onto": roads.street_of(seq[-2], seq[-1]), "node": int(seq[-1])})
    return out


# ── 3 · Drive the city ──────────────────────────────────────────────────────────────────────────────────────────────
# The robotaxi on a route through the city, live: the same car and parts as Simulate (MuJoCo, the GVPM's pose, the
# drive units, brakes and steering), the same driver; the lidars and radars see the city's own meshes (every triangle
# of the three pieces, ray-cast with Open3D: buildings, trees, poles, kerbs and the street), and the driver stops at
# the traffic lights.
import collections
import threading
import time


def _rays_scene(V, F):
    import open3d as o3d
    sc = o3d.t.geometry.RaycastingScene()
    sc.add_triangles(o3d.core.Tensor(V), o3d.core.Tensor(F))
    return sc


def ground_heights(rays, V, F, K, cell=0.2, top=4.0):
    """the city's ground for the physics, as a height map every `cell` m: rays straight down from `top` m onto the city's
    triangles. Streets come out at road level, kerbs and sidewalks at their height, and what stands on them below `top`
    (posts, poles, bins, benches, hydrants, trunks, low walls, awnings) as columns of their height; tree crowns, signs and
    lamp heads above `top` are left out (a car passes under them). Buildings: a downward ray rarely meets a wall, so a
    building's footprint is where a ray from high above meets a roof over 8 m and the street (or its paint) is more
    than 3.5 m away; those cells stand at `top` (a wall the car cannot pass). Returns heights (ny, nx), x0, y0, cell."""
    import numpy as np
    import open3d as o3d
    lo = V[:, :2].min(0) - 2.0
    hi = V[:, :2].max(0) + 2.0
    nx, ny = int((hi[0] - lo[0]) / cell) + 1, int((hi[1] - lo[1]) / cell) + 1
    xs = lo[0] + np.arange(nx) * cell
    ys = lo[1] + np.arange(ny) * cell
    Hm = np.zeros((ny, nx), np.float32)
    road = np.zeros((ny, nx), bool)
    roof = np.zeros((ny, nx), bool)
    for j0 in range(0, ny, 256):                         # in bands, to keep the ray buffers small
        j1 = min(ny, j0 + 256)
        X, Y = np.meshgrid(xs, ys[j0:j1])
        n = X.size
        R = np.zeros((n, 6), np.float32)
        R[:, 0], R[:, 1], R[:, 2], R[:, 5] = X.ravel(), Y.ravel(), top, -1.0
        hit = rays.cast_rays(o3d.core.Tensor(R))
        t = hit["t_hit"].numpy()
        pid = hit["primitive_ids"].numpy()
        ok = np.isfinite(t)
        h = np.where(ok, top - t, 0.0)
        cls = np.where(ok, K[np.minimum(pid, len(K) - 1)], 0)
        Hm[j0:j1] = np.clip(h, 0.0, top).reshape(j1 - j0, nx)
        road[j0:j1] = ((~ok) | (cls == 0)).reshape(j1 - j0, nx)
        R[:, 2] = 200.0
        t2 = rays.cast_rays(o3d.core.Tensor(R))["t_hit"].numpy()
        roof[j0:j1] = (np.isfinite(t2) & (200.0 - t2 > 8.0)).reshape(j1 - j0, nx)
    try:
        from scipy.ndimage import distance_transform_edt
        far = distance_transform_edt(~road) * cell > 3.5
        Hm[roof & far] = top
    except Exception:
        pass
    return Hm, float(lo[0]), float(lo[1]), cell


WORLD = {}            # the city's ground for the next CityCar: {"H", "x0", "y0", "cell"}


def find_lamps(rays, Hm, x0, y0, cell, top=14.0):
    """the street lamps of the city's models, for the night: their poles are merged into the city's big meshes, so they are
    found by shape. Rays straight down from `top` m: a lamp head (with its arm) is a small patch of something 4.6-13.5 m
    up with open ground under it (the ground map is low there). Its pole: horizontal rays 3 m up across the patch meet
    something at most 0.6 m thick. Tree crowns are much bigger patches; awnings, wires and building edges have no pole under
    them. Returns [[x, y, z], ...], the lamp heads (the end of the arm farthest from the pole), and counts for the log."""
    import numpy as np
    import open3d as o3d
    from scipy.ndimage import label, find_objects
    ny, nx = Hm.shape
    xs = x0 + np.arange(nx) * cell
    ys = y0 + np.arange(ny) * cell
    H = np.zeros((ny, nx), np.float32)
    for j0 in range(0, ny, 256):
        j1 = min(ny, j0 + 256)
        X, Y = np.meshgrid(xs, ys[j0:j1])
        R = np.zeros((X.size, 6), np.float32)
        R[:, 0], R[:, 1], R[:, 2], R[:, 5] = X.ravel(), Y.ravel(), top, -1.0
        t = rays.cast_rays(o3d.core.Tensor(R))["t_hit"].numpy()
        H[j0:j1] = np.where(np.isfinite(t), top - t, 0.0).reshape(j1 - j0, nx)
    over = (H > 4.6) & (H < 13.5) & (Hm < 1.0)
    lab, n = label(over)
    lamps, patches, poled = [], 0, 0
    for k, sl in enumerate(find_objects(lab)):
        if sl is None:
            continue
        m = lab[sl] == k + 1
        area = float(m.sum()) * cell * cell
        ext = max(sl[0].stop - sl[0].start, sl[1].stop - sl[1].start) * cell
        if area < 0.04 or area > 3.5 or ext > 7.0:
            continue
        patches += 1
        jj, ii = np.nonzero(m)
        jj = jj + sl[0].start
        ii = ii + sl[1].start
        px_, py_, hz = x0 + ii * cell, y0 + jj * cell, H[jj, ii]
        # the pole: horizontal rays 3 m up across the patch (and 1 m round it), from both sides; a thing they meet that is
        # at most 0.6 m thick is a pole (a building wall is not; a tree's crown was too big a patch already)
        bx0, bx1 = px_.min() - 1.0, px_.max() + 1.0
        by0, by1 = py_.min() - 1.0, py_.max() + 1.0
        pts = []
        for axis in (0, 1):
            lo_, hi_ = (bx0, bx1) if axis == 0 else (by0, by1)
            rows = np.arange(by0, by1, 0.1) if axis == 0 else np.arange(bx0, bx1, 0.1)
            L = hi_ - lo_
            R = np.zeros((2 * len(rows), 6), np.float32)
            R[:, 2] = 3.0
            if axis == 0:
                R[:len(rows), 0], R[:len(rows), 1], R[:len(rows), 3] = lo_, rows, 1.0
                R[len(rows):, 0], R[len(rows):, 1], R[len(rows):, 3] = hi_, rows, -1.0
            else:
                R[:len(rows), 1], R[:len(rows), 0], R[:len(rows), 4] = lo_, rows, 1.0
                R[len(rows):, 1], R[len(rows):, 0], R[len(rows):, 4] = hi_, rows, -1.0
            t = rays.cast_rays(o3d.core.Tensor(R))["t_hit"].numpy()
            ta, tb = t[:len(rows)], t[len(rows):]
            ok = np.isfinite(ta) & np.isfinite(tb) & (ta < L) & (tb < L)
            a_, b_ = lo_ + ta, hi_ - tb
            thick = b_ - a_
            sel = ok & (thick >= 0) & (thick <= 0.6)
            for r_, c_ in zip(rows[sel], (a_[sel] + b_[sel]) / 2):
                pts.append((c_, r_) if axis == 0 else (r_, c_))
        if not pts:
            continue
        pa = np.array(pts)
        pc = np.median(pa, axis=0)
        if np.abs(pa - pc).max() > 0.8:          # more than one thin thing: keep those round the middle one
            pa = pa[np.abs(pa - pc).max(axis=1) < 0.5]
            if not len(pa):
                continue
        poled += 1
        p = (float(pa[:, 0].mean()), float(pa[:, 1].mean()))
        far = int(np.argmax((px_ - p[0]) ** 2 + (py_ - p[1]) ** 2))
        near = (px_ - px_[far]) ** 2 + (py_ - py_[far]) ** 2 < 0.5 ** 2       # the head: the patch's end, half a metre of it
        lamps.append([round(float(px_[near].mean()), 2), round(float(py_[near].mean()), 2), round(float(hz[near].min()) - 0.1, 2)])
    out = []
    for q in lamps:
        if all((q[0] - o[0]) ** 2 + (q[1] - o[1]) ** 2 > 2.0 ** 2 for o in out):
            out.append(q)
    return out, {"poles": poled, "patches": patches}


def _city_world(xml, scenario):
    """the car's world in the city: the city's height map instead of the flat road (group 0: the parts' own MuJoCo rays
    are not used in the city; the lidars and radars cast on the city's triangles)"""
    W_ = WORLD
    ny, nx = W_["H"].shape
    rx, ry = (nx - 1) * W_["cell"] / 2, (ny - 1) * W_["cell"] / 2
    cx, cy = W_["x0"] + rx, W_["y0"] + ry
    top = float(max(W_["H"].max(), 0.5))
    W_["top"] = top
    hf = '<hfield name="city" nrow="%d" ncol="%d" size="%.3f %.3f %.3f 0.5"/>' % (ny, nx, rx, ry, top)
    if "<asset>" in xml:
        xml = xml.replace("<asset>", "<asset>\n    " + hf, 1)
    else:
        xml = xml.replace("<worldbody>", "<asset>" + hf + "</asset>\n  <worldbody>", 1)
    ground = '<geom name="city" type="hfield" hfield="city" pos="%.3f %.3f 0" rgba="0.3 0.3 0.32 1" friction="1.0 0.02 0.002" group="1"/>' % (cx, cy)
    xml = xml.replace("<worldbody>", "<worldbody>\n    " + ground, 1)
    # the other cars of the traffic, for the physics: boxes moved by the traffic (mocap: they push, nothing pushes them),
    # their size a mid-size car's (4.8 x 1.9 x 1.5 m); the unused ones wait under the ground
    tr = "".join('\n    <body name="traffic%d" mocap="true" pos="0 0 -30"><geom name="traffic%d" type="box" size="2.4 0.95 0.72" pos="0 0 0.77" '
                 'rgba="0 0 0 0" group="3" friction="0.6 0.01 0.001"/></body>' % (i, i) for i in range(TRAFFIC_BODIES))
    k = xml.rfind("</worldbody>")
    return xml[:k] + tr + "\n  " + xml[k:]


TRAFFIC_BODIES = 40


class CityCar(Car):
    """the car of Simulate, in the city: its tyres and body on the city's ground (the height map: streets, kerbs,
    sidewalks, posts, buildings), its lidars and radars casting their beams on the city's triangles"""

    def __init__(self, ctx, rays, x, y, yaw, seed=1):
        import mujoco
        global _world
        flat = _world
        _world = _city_world
        try:
            Car.__init__(self, ctx, False, seed=seed)
        finally:
            _world = flat
        hid = self.m.hfield("city").id
        n0, nr, nc = self.m.hfield_adr[hid], self.m.hfield_nrow[hid], self.m.hfield_ncol[hid]
        self.m.hfield_data[n0:n0 + nr * nc] = (WORLD["H"] / WORLD["top"]).ravel()       # row 0 at the south edge
        self.city_gid = self.m.geom("city").id
        wb = {int(self.m.jnt_bodyid[self.m.joint("wheel_" + w).id]): w for w in WHEELS}
        self.tyre_gids = {g: wb[int(self.m.geom_bodyid[g])] for g in range(self.m.ngeom) if int(self.m.geom_bodyid[g]) in wb}
        self.traffic_mocap = [int(self.m.body_mocapid[self.m.body("traffic%d" % i).id]) for i in range(TRAFFIC_BODIES)]
        self.traffic_gids = {self.m.geom("traffic%d" % i).id for i in range(TRAFFIC_BODIES)}
        self.hull_gids = {g for g in range(self.m.ngeom) if int(self.m.geom_bodyid[g]) != 0 and g not in self.tyre_gids and g not in self.traffic_gids}
        self.rays_scene = rays
        d = self.d
        d.qpos[0], d.qpos[1] = x, y
        d.qpos[2] += self.ground_at(x, y)
        d.qpos[3:7] = [math.cos(yaw / 2), 0.0, 0.0, math.sin(yaw / 2)]
        mujoco.mj_forward(self.m, d)
        self.v_prev = d.qvel[:3].copy()

    def place(self, x, y, yaw):
        """puts the car back on the street at (x, y), heading yaw, standing still with its wheels straight (the reset)"""
        import mujoco
        d = self.d
        d.qpos[:] = self.m.qpos0
        d.qvel[:] = 0.0
        if self.m.na:
            d.act[:] = 0.0
        d.ctrl[:] = 0.0
        d.qpos[0], d.qpos[1] = x, y
        d.qpos[2] += self.ground_at(x, y)
        d.qpos[3:7] = [math.cos(yaw / 2), 0.0, 0.0, math.sin(yaw / 2)]
        mujoco.mj_forward(self.m, d)
        self.v_prev = d.qvel[:3].copy()

    def set_traffic(self, boxes):
        """the traffic's cars in the physics: [(x, y, yaw), ...] (the nearest ones); the rest go under the ground
        (a box is written only when it changed: the parked cars, and the slots left empty, stay as they are)"""
        d = self.d
        last = getattr(self, "_tbox", None) or [False] * len(self.traffic_mocap)
        for i, mid in enumerate(self.traffic_mocap):
            key = tuple(boxes[i]) if i < len(boxes) else None
            if key == last[i]:
                continue
            last[i] = key
            if key is not None:
                x, y, yaw = key
                d.mocap_pos[mid] = (x, y, self.ground_at(x, y))
                d.mocap_quat[mid] = (math.cos(yaw / 2), 0.0, 0.0, math.sin(yaw / 2))
            else:
                d.mocap_pos[mid] = (0.0, 0.0, -30.0 - i)
        self._tbox = last

    def ground_at(self, x, y):
        W_ = WORLD
        i = int(round((x - W_["x0"]) / W_["cell"])); j = int(round((y - W_["y0"]) / W_["cell"]))
        H = W_["H"]
        return float(H[min(max(j, 0), H.shape[0] - 1), min(max(i, 0), H.shape[1] - 1)])

    def contacts(self):
        """what the car touches now: each tyre's contact height above the road (a kerb: some 0.15 m), and the body's
        contacts with the city (a post, a wall, a kerb under the sills) with their normal force, N"""
        import mujoco
        d, m = self.d, self.m
        tyres, body = {}, []
        f6 = __import__("numpy").zeros(6)
        for i in range(d.ncon):
            c = d.contact[i]
            g1, g2 = int(c.geom1), int(c.geom2)
            hit = self.city_gid if self.city_gid in (g1, g2) else (g1 if g1 in self.traffic_gids else (g2 if g2 in self.traffic_gids else None))
            if hit is None:
                continue
            other = g2 if g1 == hit else g1
            is_car = hit != self.city_gid                  # another car (its collision box), not the city
            if other in self.tyre_gids and is_car:         # a tyre against another car: a strike, not a kerb
                mujoco.mj_contactForce(m, d, i, f6)
                body.append((float(c.pos[0]), float(c.pos[1]), float(c.pos[2]), float(abs(f6[0])), True))
            elif other in self.tyre_gids:
                w = self.tyre_gids[other]
                tyres[w] = max(tyres.get(w, -1.0), float(c.pos[2]))
            elif other in self.hull_gids:
                mujoco.mj_contactForce(m, d, i, f6)
                body.append((float(c.pos[0]), float(c.pos[1]), float(c.pos[2]), float(abs(f6[0])), is_car))
        return tyres, body

    def cast(self, name):
        import numpy as np
        import open3d as o3d
        r = self.rays[name]
        Rb, pb = self.R_body(), self.d.xpos[self.cid].copy()
        org = pb + Rb @ r["pos"]
        W = (Rb @ r["R"] @ r["dirs"].T).T
        n = len(W)
        R = np.empty((n, 6), np.float32)
        R[:, :3] = org
        R[:, 3:] = W
        t = self.rays_scene.cast_rays(o3d.core.Tensor(R))["t_hit"].numpy().astype(float)
        dist = np.where(np.isfinite(t) & (t <= r["max"]), t, -1.0)
        v = self.d.qvel[:3]
        rates = W @ v
        if name in self.radars:
            # the FLR4+ and the corner radars are 4D: they measure elevation. Returns from the road and kerbs (below
            # 0.5 m) and from what hangs over the street (signs, signal arms, tree crowns, above 2.6 m) are clutter to the
            # tracker, not obstacles in the car's path (projected onto the road they would put a kerb corner in the lane)
            hz = org[2] + W[:, 2] * dist
            dist[(dist > 0) & ((hz < 0.5) | (hz > 2.6))] = -1.0
        r["last"], r["rates"] = dist, rates
        return dist


def _quat_mul(a, b):   # (w, x, y, z)
    w1, x1, y1, z1 = a
    w2, x2, y2, z2 = b
    return (w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2)


# the model's corners (its own glTF frame: x left, y up, z forward) as the view's parts move them
SUSP_AT = {"fl": (0.879, 0.384, 1.463), "fr": (-0.882, 0.384, 1.460), "rl": (0.863, 0.384, -1.527), "rr": (-0.864, 0.384, -1.528)}





# ── Traffic: other cars that drive and park round the robotaxi ───────────────────────────────────────────────────────
TRAFFIC_MODELS = 4          # the view's car models: 0 VW Golf GTI, 1 VW Jetta GLI, 2 Kia Carnival, 3 BMW X7
TRAFFIC_LEN = [4.29, 4.79, 5.16, 5.15]
TRAFFIC_W = [1.79, 1.80, 1.995, 2.0]


class Traffic:
    """cars that give the city life, only round the robotaxi (they appear 60-180 m away and leave past 230 m):
      - driving ones, on the streets' right-hand lanes as the robotaxi drives (the same lane lines and corners), each on a
        random way through the grid; they keep their distance from the car ahead (the robotaxi too), stop at red and
        yellow lights and before anything in their way across an intersection, and pull away again (a simple
        car-following driver, IDM)
      - parked ones, along the kerbs where the street is wide enough for a parking lane beside the traffic lane, away
        from the intersections and from anything standing on the street
    Kinematic: they are not in the physics; the robotaxi sees them through its lidar (points on their bodies, added to
    what the lidars see) and drives with them as with any car."""

    def __init__(self, roads, signals, rng, n_drive=14, n_park=26):
        import numpy as np
        self.np, self.roads, self.signals, self.rng = np, roads, signals, rng
        self.n_drive, self.n_park = n_drive, n_park
        self.cars, self.next_id = [], 1
        self.spots = self._parking_spots()
        self.parked, self.park_ctr = [], None
        self.blockers, self.clear = [], []        # cars double-parked in the robotaxi's lane; spots kept free (its stop)

    def set_trip(self, blockers, clear):
        """a new ride: the cars double-parked on its way (x, y, yaw, model), and places at the kerb kept free of parked
        cars (x, y, radius: where the passenger gets in or out)"""
        self.blockers, self.clear = list(blockers), list(clear)
        self.park_ctr = None

    # ---- the parking spots: along each street, past the traffic lane, where the kerb is far enough
    def _parking_spots(self):
        np = self.np
        R, out = self.roads, []
        W_ = WORLD
        H = W_.get("H")
        for a, nb in R.adj.items():
            for b in nb:
                A, B = np.array(R.nodes[a], float), np.array(R.nodes[b], float)
                L = float(np.linalg.norm(B - A))
                if L < 50:
                    continue
                d = (B - A) / L
                rt = np.array([d[1], -d[0]])
                # how far the kerb is on this side, at a few places along the street
                kerb = []
                for f in (0.3, 0.5, 0.7):
                    p = A + d * L * f
                    k = None
                    for off in np.arange(2.0, 12.0, 0.2):
                        q = p + rt * off
                        if H is not None and self._h(q[0], q[1]) > 0.07:
                            k = off
                            break
                    kerb.append(k if k is not None else 0.0)
                kd = min(kerb)
                if kd < LANE_W + 2.3 or kd > LANE_W + 4.2:   # a parking lane beside the one traffic lane, not a second lane
                    continue
                off = kd - 1.15
                yaw = math.atan2(d[1], d[0])
                s = 22.0
                while s < L - 22.0:
                    if self.rng.random() < 0.55:
                        q = A + d * s + rt * off
                        if self._free(q, d, rt):
                            out.append((float(q[0]), float(q[1]), yaw))
                    s += float(self.rng.uniform(6.2, 9.0))
        return out

    def _h(self, x, y):
        W_ = WORLD
        H = W_["H"]
        i = int(round((x - W_["x0"]) / W_["cell"])); j = int(round((y - W_["y0"]) / W_["cell"]))
        if j < 0 or i < 0 or j >= H.shape[0] or i >= H.shape[1]:
            return 9.0
        return float(H[j, i])

    def _free(self, q, d, rt):                   # nothing standing where the parked car would be
        for u in (-2.4, -1.2, 0.0, 1.2, 2.4):
            for v in (-0.85, 0.0, 0.85):
                p = q + d * u + rt * v
                if self._h(p[0], p[1]) > 0.12:
                    return False
        return True

    # ---- a driving car: a random way of a few intersections, starting near the robotaxi
    def _spawn(self, ex, ey, t):
        np = self.np
        R = self.roads
        nodes = list(R.adj.keys())
        for _ in range(30):
            a = int(self.rng.choice(nodes))
            pa = np.array(R.nodes[a])
            dist = float(np.hypot(pa[0] - ex, pa[1] - ey))
            if not 50.0 < dist < 200.0 or not R.adj[a]:
                continue
            seq = [int(self.rng.choice(R.adj[a]))]
            seq.insert(0, a)
            while len(seq) < 26:              # a long way: it is far from the robotaxi long before its end
                nb = [n for n in R.adj[seq[-1]] if n != seq[-2]]
                if not nb:
                    break
                seq.append(int(self.rng.choice(nb)))
            if len(seq) < 3:
                continue
            try:
                pts, stops = lane_path(R, seq)
            except Exception:
                continue
            if len(pts) < 20:
                continue
            seg = np.linalg.norm(np.diff(pts[:, :2], axis=0), axis=1)
            s = np.r_[0, np.cumsum(seg)]
            s0 = float(self.rng.uniform(0, min(40.0, s[-1] * 0.3)))
            p0 = self._at(pts, s, s0)
            if np.hypot(p0[0] - ex, p0[1] - ey) < 45.0:     # not right next to the robotaxi: it would pop up in view
                continue
            if any(np.hypot(p0[0] - c["x"], p0[1] - c["y"]) < 12.0 for c in self.cars):
                continue
            for st in stops:                     # does it turn at this intersection? (its heading 25 m on)
                h0 = self._at(pts, s, st["s"])[2]; h1 = self._at(pts, s, st["s"] + 25.0)[2]
                st["turn"] = abs((h1 - h0 + math.pi) % (2 * math.pi) - math.pi) > 0.5
            m = int(self.rng.integers(TRAFFIC_MODELS))
            car = {"id": self.next_id, "m": m, "pts": pts, "s_": s, "stops": stops, "s": s0, "v": float(min(8.0, pts[0, 2])),
                   "x": p0[0], "y": p0[1], "yaw": p0[2], "brake": 0, "steer": 0.0, "wait": 0.0,
                   "len": TRAFFIC_LEN[m], "vmax": float(self.rng.uniform(0.85, 1.05)), "gap": float(self.rng.uniform(1.6, 2.6))}
            self.next_id += 1
            self.cars.append(car)
            return True
        return False

    def _at(self, pts, s, q):
        np = self.np
        q = max(0.0, min(float(s[-1]) - 1e-3, q))
        i = int(np.searchsorted(s, q) - 1)
        i = max(0, min(len(s) - 2, i))
        f = (q - s[i]) / max(s[i + 1] - s[i], 1e-6)
        x = pts[i, 0] + f * (pts[i + 1, 0] - pts[i, 0])
        y = pts[i, 1] + f * (pts[i + 1, 1] - pts[i, 1])
        return float(x), float(y), math.atan2(pts[i + 1, 1] - pts[i, 1], pts[i + 1, 0] - pts[i, 0])

    def update(self, dt, t, ego):
        """ego: (x, y, heading, speed) of the robotaxi"""
        np = self.np
        ex, ey, eh, ev = ego
        # leave when far, then fill up again
        self.cars = [c for c in self.cars if c["s"] < c["s_"][-1] - 2.0 and math.hypot(c["x"] - ex, c["y"] - ey) < 230.0]
        tries = 0
        while len(self.cars) < self.n_drive and tries < 3:
            self._spawn(ex, ey, t); tries += 1
        others = [(c["x"], c["y"], c["yaw"], c["v"], c["len"], c["id"]) for c in self.cars] + [(ex, ey, eh, ev, 4.66, 0)] + \
            [(b[0], b[1], b[2], 0.0, TRAFFIC_LEN[b[3]], -1 - j) for j, b in enumerate(self.blockers)]
        # who is inside which intersection now (within 12 m of its middle): a car goes in only when no one inside crosses
        # its way, and once inside it minds only what is ahead going its way (so two cars inside never wait for each other)
        R = self.roads
        box = {}
        for c in self.cars:
            c["inbox"] = None
            for st in c["stops"]:
                if -14.0 < c["s"] - st["s"] < 26.0:
                    nx_, ny_ = R.nodes[st["node"]]
                    if math.hypot(c["x"] - nx_, c["y"] - ny_) < 12.0:
                        c["inbox"] = st["node"]; box.setdefault(st["node"], []).append((c["id"], c["yaw"], st.get("turn", False)))
                    break
        def conflict(yaw, turn, oyaw, oturn):
            dd = abs((oyaw - yaw + math.pi) % (2 * math.pi) - math.pi)
            if dd < 0.5:
                return False                     # going the same way
            if dd > 2.6:
                return turn or oturn             # oncoming: only a turn across it conflicts
            return True
        for c in self.cars:
            ch, sh = math.cos(c["yaw"]), math.sin(c["yaw"])
            # what is ahead in its lane: the nearest car (or the robotaxi) in a corridor ahead of it
            gap, vlead, by_ego = 1e9, 0.0, False
            by_blk, blk_id, blk_len = False, None, 0.0
            onc = False                          # an oncoming car in the other lane close ahead (it may not pull out)
            if c.get("pass_blk") is not None and c["s"] > c.get("pass_until", -1e9):
                c["pass_blk"] = None
            for (ox, oy, oyaw, ov, olen, oid) in others:
                if oid == c["id"] or (oid < 0 and oid == c.get("pass_blk")):
                    continue
                ddx, ddy = ox - c["x"], oy - c["y"]
                ffx, ffy = ddx * ch + ddy * sh, -ddx * sh + ddy * ch
                if 0 < ffx < 40.0 and 1.2 < ffy < 5.0 and math.cos(oyaw - c["yaw"]) < 0.0:
                    onc = True
                dx, dy = ox - c["x"], oy - c["y"]
                fx, fy = dx * ch + dy * sh, -dx * sh + dy * ch
                if fx <= 0 or fx > 60.0:
                    continue
                same = math.cos(oyaw - c["yaw"]) > 0.5
                if c["inbox"] is not None and not same and oid != 0:
                    continue                     # inside an intersection: cross traffic was cleared before going in
                half = 1.5 if same else 1.9 + (0.0 if fx > 14 else 0.6)
                if oid == 0 and (abs(ev) < 0.5 or c["inbox"] is not None) and not same:
                    # the robotaxi standing still across its way: it waits only if it would actually touch it (the
                    # robotaxi's four corners against its own path, with a hand's width to spare); a wide berth here had
                    # both waiting for each other in the middle of an intersection
                    hit_g = None
                    for sx_, sy_ in ((2.33, 0.95), (2.33, -0.95), (-2.33, 0.95), (-2.33, -0.95), (0.0, 0.95), (0.0, -0.95)):
                        qx = ex + sx_ * math.cos(eh) - sy_ * math.sin(eh) - c["x"]
                        qy = ey + sx_ * math.sin(eh) + sy_ * math.cos(eh) - c["y"]
                        qf, ql = qx * ch + qy * sh, -qx * sh + qy * ch
                        if qf > 0 and abs(ql) < 1.25:
                            hit_g = qf if hit_g is None else min(hit_g, qf)
                    if hit_g is not None and hit_g - c["len"] / 2 < gap:
                        gap, vlead = hit_g - c["len"] / 2, 0.0
                        by_ego = True
                    continue
                if oid == 0 and fx < 16.0:
                    half = max(half, 2.6)        # the robotaxi close ahead (and moving): wide berth, whichever way it faces
                if abs(fy) < half:
                    g = fx - (c["len"] + olen) / 2
                    if g < gap:
                        gap, vlead = g, (ov * math.cos(oyaw - c["yaw"]) if same else 0.0)
                        by_ego = oid == 0
                        by_blk = oid < 0
                        blk_id, blk_len = (oid, olen) if oid < 0 else (None, 0.0)
            # the next stop line with a red or yellow light (stops where it still can, goes on when it cannot)
            for st in c["stops"]:
                ds = st["s"] - c["s"] - c["len"] / 2
                if ds < -0.5 or ds > 70.0:
                    continue
                stt = self.signals.state(st["node"], t)
                if stt is None:
                    break
                col = stt.get(st["dir"])
                hold = col == "red" or (col == "yellow" and ds > c["v"] ** 2 / (2 * 3.5))
                if not hold and c["inbox"] != st["node"] and ds < 8.0:
                    # about to go in: wait while someone inside crosses its way (a turn across oncoming traffic too)
                    for (oid, oyaw, oturn) in box.get(st["node"], []):
                        if oid != c["id"] and conflict(c["yaw"], st.get("turn", False), oyaw, oturn):
                            hold = True; break
                    nx_, ny_ = R.nodes[st["node"]]
                    if not hold and math.hypot(ex - nx_, ey - ny_) < 12.0 and conflict(c["yaw"], st.get("turn", False), eh, True):
                        hold = True
                if not hold and c["inbox"] != st["node"] and ds < 8.0:
                    # it goes in: it holds the intersection from now on, so a car checked after it in this same step waits
                    box.setdefault(st["node"], []).append((c["id"], c["yaw"], st.get("turn", False)))
                    c["inbox"] = st["node"]
                if hold:
                    if ds - 1.0 < gap:
                        gap, vlead = max(0.0, ds - 1.0), 0.0
                break
            # the speed it wants here: the lane's limit and corners, a little slower or faster as drivers are
            i = int(np.searchsorted(c["s_"], c["s"]))
            i = max(0, min(len(c["pts"]) - 1, i))
            v0 = float(c["pts"][i, 2]) * c["vmax"]
            # IDM
            a_max, b_c, T = 1.6, 2.2, 1.3
            s_star = c["gap"] + max(0.0, c["v"] * T + c["v"] * (c["v"] - vlead) / (2 * math.sqrt(a_max * b_c)))
            acc = a_max * (1 - (c["v"] / max(v0, 0.5)) ** 4 - (s_star / max(gap, 0.1)) ** 2)
            # held up by the robotaxi standing still (after a bump, or across its way) for 6 s: the two would wait for
            # each other for ever, so this car backs off a few metres along its way (as a driver would), giving both
            # room; then it tries again. (It never drives through the robotaxi.)
            if by_ego and c["v"] < 0.2 and abs(ev) < 0.5 and c.get("back", 0.0) <= 0.0:
                c["ego_wait"] = c.get("ego_wait", 0.0) + dt
                if c["ego_wait"] > 6.0:
                    c["back"], c["ego_wait"] = 7.0, 0.0
            elif c.get("back", 0.0) <= 0.0:
                c["ego_wait"] = 0.0
            if c.get("back", 0.0) > 0.0:
                room = True                       # nothing close behind it (another car, or the robotaxi)
                for (ox, oy, oyaw, ov, olen, oid) in others:
                    if oid == c["id"]:
                        continue
                    dx, dy = ox - c["x"], oy - c["y"]
                    fx, fy = dx * ch + dy * sh, -dx * sh + dy * ch
                    if fx < 0 and abs(fy) < 1.6 and -fx - (c["len"] + olen) / 2 < 1.2:
                        room = False; break
                step_b = 0.9 * dt if room else 0.0
                c["s"] = max(0.0, c["s"] - step_b); c["back"] = c["back"] - step_b if room else 0.0
                c["v"], c["brake"] = 0.0, 0
                x, y, yaw = self._at(c["pts"], c["s_"], c["s"])
                c["x"], c["y"] = x, y
                continue
            # a double-parked car close ahead: it goes round it through the other lane when that is clear ahead
            # (as drivers do), back into its lane past it
            if by_blk and gap < 9.0 and not onc and c.get("pass_blk") is None and c["inbox"] is None:
                c["pass_blk"] = blk_id
                c["pass_until"] = c["s"] + gap + c["len"] + blk_len + 6.0
                c["blk_wait"] = 0.0
            lat_t = 2.9 if c.get("pass_blk") is not None and c["s"] < c.get("pass_until", -1e9) - 3.0 else 0.0
            c["lat"] = c.get("lat", 0.0)
            stp = max(0.4 * c["v"] * dt, 0.6 * dt)
            c["lat"] = min(lat_t, c["lat"] + stp) if lat_t > c["lat"] else max(lat_t, c["lat"] - stp)
            if c.get("pass_blk") is not None:
                v0 = min(v0, 5.0)
                acc = a_max * (1 - (c["v"] / max(v0, 0.5)) ** 4 - (s_star / max(gap, 0.1)) ** 2)
            # stuck behind a double-parked car: after a while it turns off another way (it leaves, out of the robotaxi's sight)
            if by_blk and c["v"] < 0.3:
                c["blk_wait"] = c.get("blk_wait", 0.0) + dt
                if c["blk_wait"] > 6.0 and math.hypot(c["x"] - ex, c["y"] - ey) > 45.0:
                    c["s"] = float(c["s_"][-1]); continue
            acc = max(-7.0, min(a_max, acc))
            c["v"] = max(0.0, c["v"] + acc * dt)
            c["brake"] = 1 if (acc < -0.6 or c["v"] < 0.3) else 0
            c["s"] += c["v"] * dt
            x, y, yaw = self._at(c["pts"], c["s_"], c["s"])
            if c["lat"] > 1e-3:
                x, y = x - math.sin(yaw) * c["lat"], y + math.cos(yaw) * c["lat"]
            dyaw = (yaw - c["yaw"] + math.pi) % (2 * math.pi) - math.pi
            c["steer"] = max(-0.6, min(0.6, math.atan2(2.7 * dyaw, max(c["v"] * dt, 1e-3)))) if c["v"] > 0.2 else c["steer"] * 0.9
            c["x"], c["y"], c["yaw"] = x, y, yaw
            c["wheel"] = (c.get("wheel", 0.0) + c["v"] * dt / 0.33) % (2 * math.pi)
        # the parked cars: the spots within 160 m (redone as the robotaxi moves on)
        if self.park_ctr is None or math.hypot(ex - self.park_ctr[0], ey - self.park_ctr[1]) > 25.0:
            self.park_ctr = (ex, ey)
            near = sorted(range(len(self.spots)), key=lambda k: (self.spots[k][0] - ex) ** 2 + (self.spots[k][1] - ey) ** 2)[:self.n_park]
            near = [k for k in near if math.hypot(self.spots[k][0] - ex, self.spots[k][1] - ey) < 160.0]
            near = [k for k in near if all(math.hypot(self.spots[k][0] - cx_, self.spots[k][1] - cy_) > cr_ for (cx_, cy_, cr_) in self.clear)
                    and math.hypot(self.spots[k][0] - ex, self.spots[k][1] - ey) > 9.0]
            self.parked = [(k, self.spots[k]) for k in near] + [(50000 + 4 * j + b[3], (b[0], b[1], b[2])) for j, b in enumerate(self.blockers)]

    def message(self, t):
        """the driving cars; the parked ones only when they change (and every 10 s), to keep the stream small"""
        r = lambda v, n=2: round(float(v), n)
        msg = {"c": [[c["id"], c["m"], r(c["x"], 1), r(c["y"], 1), r(c["yaw"], 2), r(c["v"], 1), c["brake"], r(c["steer"], 2), r(c.get("wheel", 0.0), 1)] for c in self.cars]}
        key = tuple(k for k, _ in self.parked)
        if key != getattr(self, "_pkey", None) or t - getattr(self, "_pt", -1e9) > 10.0:
            self._pkey, self._pt = key, t
            msg["p"] = [[100000 + k, k % TRAFFIC_MODELS, r(sp[0], 1), r(sp[1], 1), r(sp[2], 2)] for k, sp in self.parked]
        return msg

    def points(self, Rb, pb, ground):
        """lidar points on the other cars' bodies (their outline at three heights), in the robotaxi's frame; all at once"""
        np = self.np
        B = [(c["x"], c["y"], c["yaw"], c["len"], TRAFFIC_W[c["m"]]) for c in self.cars] + \
            [(sp[0], sp[1], sp[2], TRAFFIC_LEN[k % TRAFFIC_MODELS], TRAFFIC_W[k % TRAFFIC_MODELS]) for k, sp in self.parked]
        if not B:
            return None
        B = np.array(B, float)
        B = B[np.hypot(B[:, 0] - pb[0], B[:, 1] - pb[1]) < 75.0]
        if not len(B):
            return None
        if not hasattr(self, "_uv"):          # the outline in units of half length and half width: 9 along each side, 5 across each end
            us, vs = np.linspace(-1, 1, 9), np.linspace(-1, 1, 5)
            self._uv = np.r_[np.c_[us, -np.ones(9)], np.c_[us, np.ones(9)], np.c_[-np.ones(5), vs], np.c_[np.ones(5), vs]]
        U = self._uv[None, :, 0] * B[:, None, 3] / 2
        V = self._uv[None, :, 1] * B[:, None, 4] / 2
        ch, sh = np.cos(B[:, 2])[:, None], np.sin(B[:, 2])[:, None]
        X = B[:, None, 0] + U * ch - V * sh
        Y = B[:, None, 1] + U * sh + V * ch
        n = X.size
        P = np.empty((n * 3, 3))
        for j, z in enumerate((0.45, 0.9, 1.3)):
            P[j * n:(j + 1) * n, 0] = X.ravel(); P[j * n:(j + 1) * n, 1] = Y.ravel(); P[j * n:(j + 1) * n, 2] = ground + z
        return (P - pb) @ Rb


class Trip:
    """one ride: the intersections, the car's path along them (right-hand lane, corners, speeds), its traffic lights and
    its turns; a Route for the driver, placed at the car wherever it is on the path"""

    def __init__(self, roads, seq, x=None, y=None):
        import numpy as np
        self.seq = list(seq)
        self.pts, self.stops = lane_path(roads, self.seq, pull_over=True)
        self.zones = []
        if WORLD.get("H") is not None:
            self.pts, self.zones = _avoid_fixed(self.pts)
            self.avoid_note = _AVOID_NOTE[0]
        self.route = Route(self.pts)
        if x is not None:                      # the driver's search starts where the car is, not at the path's start
            self.route.last = int(((self.route.xy[:-1] - np.array([x, y])) ** 2).sum(1).argmin())
        self.turns = maneuvers(roads, self.seq, self.pts)
        self.L = float(self.route.s[-1])
        self.dest = [round(float(self.pts[-1, 0]), 1), round(float(self.pts[-1, 1]), 1)]
        self.dest_name = roads.street_of(self.seq[-2], self.seq[-1])


_AVOID_NOTE = [""]


def _fast_perceive(D):
    """the driver's obstacle check, the same but faster: which route point each lidar and radar return is nearest to,
    found with a KD-tree instead of a table of every return against every route point (3000 x 240, ten times a
    second); same results. The driver's own check is kept for the case without a route."""
    try:
        from scipy.spatial import cKDTree
    except Exception:
        return
    import numpy as np
    orig = D.perceive

    def perceive(pts, radar, pose=None, route=None):
        if pose is None or route is None:
            return orig(pts, radar, pose, route)
        s = D.s
        hw, zmin, front = s["corridor_half_width_m"], s["min_obstacle_height_m"], s["front_overhang_m"]
        P = np.asarray(pts) if pts is not None and len(pts) else np.zeros((0, 3))
        P = P[(P[:, 2] > zmin) & (P[:, 2] < 2.5) & (P[:, 0] > front)] if len(P) else P
        R = np.array([(rx, ry) for (rx, ry, _) in (radar or []) if rx > front]).reshape(-1, 2)
        Q = np.vstack([P[:, :2], R]) if len(R) else P[:, :2]
        best = None
        if len(Q):
            x, y, hd = pose
            c, sn = np.cos(hd), np.sin(hd)
            W = np.c_[x + c * Q[:, 0] - sn * Q[:, 1], y + sn * Q[:, 0] + c * Q[:, 1]]
            s0 = route.nearest(x, y)
            ss = s0 + np.arange(0.0, 120.0, 0.5)
            C = np.array([route.at(v)[:2] for v in ss])
            lat, j = cKDTree(C).query(W, k=1)
            on = lat < hw
            if on.any():
                best = float((ss[j[on]] - s0).min()) - front
        now = D.last_t
        if best is not None:
            D.seen, D.seen_t = best, now
        elif D.seen is not None and now - D.seen_t < s["obstacle_hold_s"]:
            best = D.seen - D.v * (now - D.seen_t)
        else:
            D.seen = None
        D.obs = best
        return best

    D.perceive = perceive


def _wrap(a):
    return (a + math.pi) % (2 * math.pi) - math.pi


K_AHEAD, K_E = 0.2, 1.4


class _Ahead:
    """the route as the driver's speed control sees it: at each point the lower of the speed there and a little ahead
    (lead m), so it starts braking for a corner or a stop in time instead of a moment late (the speed loop lags); the
    positions are the route's own"""

    def __init__(self, route, lead):
        self.r, self.lead = route, lead

    def nearest(self, x, y):
        return self.r.nearest(x, y)

    def at(self, s):
        x, y, h, v = self.r.at(s)
        return x, y, h, min(v, self.r.at(s + self.lead)[3])


def _track_steer(route, x, y, hd, v, wheelbase=2.988):
    """the steering that keeps the car on its line: the front axle's heading error and its sideways error (a Stanley
    law). The
    pure pursuit of the driver aims at a point 6 m or more ahead, which on a 9.5 m corner runs the car about a metre
    inside its line: on a right turn, over the kerb and into whatever stands on the corner."""
    fx, fy = x + 0.5 * wheelbase * math.cos(hd), y + 0.5 * wheelbase * math.sin(hd)   # the front axle (the pose is mid-wheelbase)
    keep = route.last
    sf = route.nearest(fx, fy)
    route.last = keep
    px, py, ph, _ = route.at(sf)
    e = -(fx - px) * math.sin(ph) + (fy - py) * math.cos(ph)          # left of the line: positive
    # (measured at the front axle, the heading error already holds the curve's own steering angle; the line's heading
    # is taken a little ahead, so the steering, which takes a moment to turn, starts into a corner on time)
    ha = route.at(sf + K_AHEAD * v + 0.3)[2]
    d = _wrap(ha - hd) + math.atan2(-K_E * e, v + 1.5)
    return max(-0.62, min(0.62, d))


def _avoid_fixed(pts):
    """the path round what stands still in the lane and is part of the city (blocks, barriers, bollards, debris on the
    road): found on the city's height map along the path's straight parts, in a corridor the car's width and a margin
    (1.15 m each side of the path); each one gets a smooth sidestep to the left, just enough to clear it, planned with the
    trip, so the car does not have to stop for it. Returns the new points and the sidesteps' [start, end] along the path."""
    import numpy as np
    W_ = WORLD; H = W_["H"]; x0, y0, cell = W_["x0"], W_["y0"], W_["cell"]
    P = np.asarray(pts, float)
    if len(P) < 10:
        return P, []
    seg = np.diff(P[:, :2], axis=0); L = np.linalg.norm(seg, axis=1); s = np.r_[0, np.cumsum(L)]
    hd = np.unwrap(np.r_[np.arctan2(seg[:, 1], seg[:, 0]), math.atan2(seg[-1, 1], seg[-1, 0])])
    def h_at(x, y):
        i = int(round((x - x0) / cell)); j = int(round((y - y0) / cell))
        if 0 <= j < H.shape[0] and 0 <= i < H.shape[1]:
            return float(H[j, i])
        return 0.0
    def clear(i, off):
        nx, ny = -math.sin(hd[i]), math.cos(hd[i])
        for o in np.arange(off - 1.15, off + 1.151, 0.25):
            if h_at(P[i, 0] + nx * o, P[i, 1] + ny * o) > 0.22:
                return False
        return True
    straight = np.zeros(len(P), bool)
    for i in range(len(P)):
        a = np.searchsorted(s, s[i] - 3.0); b = min(len(P) - 1, np.searchsorted(s, s[i] + 3.0))
        straight[i] = abs(hd[b] - hd[a]) < 0.6           # not in the tightest part of a corner (where the corridor sweeps the kerb)
    bad = [i for i in range(len(P)) if straight[i] and s[i] > 6.0 and s[i] < s[-1] - 4.0 and not clear(i, 0.0)]
    _AVOID_NOTE[0] = ""
    if not bad:
        return P, []
    runs, cur = [], [bad[0], bad[0]]
    for i in bad[1:]:
        if s[i] - s[cur[1]] < 3.0:
            cur[1] = i
        else:
            runs.append(cur); cur = [i, i]
    runs.append(cur)
    route = Route(P); zones = []
    for a, b in runs:
        need = None
        for off in np.arange(0.4, 3.61, 0.2):
            if all(clear(i, off) for i in range(a, b + 1)):
                need = float(off) + 0.2; break
        if need is None:                        # the street is blocked across: leave it to the car (it stops before it)
            _AVOID_NOTE[0] += "blocked across at (%.0f, %.0f); " % (P[a, 0], P[a, 1])
            continue
        s_a, s_b = float(s[a]), float(s[b])
        # a gentle S: the farther to the side, the longer the way in and out (7 m along for each metre aside), slowly
        lead = max(16.0, 7.0 * need)
        s0 = max(1.0, s_a - lead); s_full = max(s0 + 3.0, s_a - 2.0); s_back = s_b + 1.0; s_end = min(float(s[-1]) - 1.0, s_back + max(12.0, 6.0 * need))
        P = _bypass_route(route, s0, s_full, s_back, s_end, need, slow=4.0)
        route = Route(P)
        zones.append([s0, s_end, s_a, need])
        _AVOID_NOTE[0] += "sidestep %.1f m at (%.0f, %.0f); " % (need, route.xy[min(a, len(route.xy) - 1), 0], route.xy[min(a, len(route.xy) - 1), 1])
    return P, zones


def _segments(roads):
    out = []
    for a, nb in roads.adj.items():
        for b in nb:
            if a < b:
                out += [round(roads.nodes[a][0], 1), round(roads.nodes[a][1], 1), round(roads.nodes[b][0], 1), round(roads.nodes[b][1], 1)]
    return out


def _labels(roads):
    """one label per street name, at the middle of its longest run: [x, y, name, angle deg]"""
    best = {}
    for a, nb in roads.adj.items():
        for b in nb:
            if a < b:
                n = roads.street_of(a, b)
                (x0, y0), (x1, y1) = roads.nodes[a], roads.nodes[b]
                L = math.hypot(x1 - x0, y1 - y0)
                if L > best.get(n, (0,))[0]:
                    best[n] = (L, (x0 + x1) / 2, (y0 + y1) / 2, 90 if abs(x1 - x0) < abs(y1 - y0) else 0)
    return [[round(v[1], 1), round(v[2], 1), n, v[3]] for n, v in best.items()]


def _bypass_route(route, s0, s_full, s_back, s_end, off, slow=3.0):
    """the path with a sidestep: from s0 it eases left (a smooth S) to `off` m by s_full, keeps it to s_back, then eases
    back into the lane by s_end; the speed along the sidestep at most `slow` m/s. Returns the new path's points [x, y, v]."""
    import numpy as np
    S = route.s
    ss = np.unique(np.r_[S, np.arange(s0, s_end, 0.5)])
    out = []
    for s in ss:
        x, y, h, v = route.at(float(s))
        if s0 <= s <= s_end:
            if s < s_full:
                u = (s - s0) / max(s_full - s0, 1e-6); w = u * u * (3 - 2 * u)
            elif s <= s_back:
                w = 1.0
            else:
                u = (s - s_back) / max(s_end - s_back, 1e-6); w = 1 - u * u * (3 - 2 * u)
            x, y = x - math.sin(h) * off * w, y + math.cos(h) * off * w
            v = min(v, slow)
        out.append((x, y, v))
    return np.array(out)


def _oncoming(traffic, x, y, hd, ahead, horizon=9.0):
    """the teacher's look at the other lane before and during a sidestep: a car facing the robotaxi in the other lane that
    could meet it within `horizon` s (at its own speed, or at 7 m/s if slower: one waiting at a light moves off when the
    light turns green), or one standing in the other lane, from 12 m behind to `ahead` m ahead"""
    ch, sh = math.cos(hd), math.sin(hd)
    for c in traffic.cars:
        dx, dy = c["x"] - x, c["y"] - y
        fx, ly = dx * ch + dy * sh, -dx * sh + dy * ch      # ahead, and to the left
        toward = math.cos(c["yaw"] - hd) < -0.3
        if toward and -1.0 < ly < 6.0 and -12.0 < fx < ahead + max(7.0, c["v"]) * horizon + 4.0:   # (one waiting at its light
            # moves off when ours turns green: it counts at city speed at least)
            return True
        if not toward and 1.2 < ly < 6.0 and -12.0 < fx < ahead + 4.0:
            return True
    return False


def _in_corridor(traffic, x, y, hd, f0, f1, need):
    """a car, driving or parked, in the way of a sidestep `need` m to the left, from f0 to f1 m ahead of the robotaxi"""
    ch, sh = math.cos(hd), math.sin(hd)
    items = [(c["x"], c["y"]) for c in traffic.cars] + [(sp[0], sp[1]) for _, sp in traffic.parked]
    for (cx, cy) in items:
        dx, dy = cx - x, cy - y
        fx, ly = dx * ch + dy * sh, -dx * sh + dy * ch
        if f0 - 3.0 < fx < f1 + 3.0 and 0.8 < ly < need + 2.4:      # (both half widths and 0.5 m between)
            return True
    return False


def _start_free(pts, ahead=25.0):
    """is the lane free for the first metres of the path (nothing standing in it on the city's height map)?"""
    import numpy as np
    W_ = WORLD; H = W_.get("H")
    if H is None:
        return True
    P = np.asarray(pts, float); s = 0.0
    for i in range(1, len(P)):
        s += math.hypot(P[i, 0] - P[i - 1, 0], P[i, 1] - P[i - 1, 1])
        if s > ahead:
            break
        dx, dy = P[i, 0] - P[i - 1, 0], P[i, 1] - P[i - 1, 1]; n = math.hypot(dx, dy) or 1.0
        for off in (-1.1, -0.5, 0.0, 0.5, 1.1):
            x, y = P[i, 0] - dy / n * off, P[i, 1] + dx / n * off
            ii = int(round((x - W_["x0"]) / W_["cell"])); jj = int(round((y - W_["y0"]) / W_["cell"]))
            if 0 <= jj < H.shape[0] and 0 <= ii < H.shape[1] and H[jj, ii] > 0.22:
                return False
    return True


PAINT_R = {}
GUARD_ON = False      # the sensor-only safety guard under the student: off, the student drives on its own


def paint_raster(cell=0.2):
    """the lane paint of the city as a top-view mask (0.2 m): where a lidar beam on the ground comes back bright"""
    import numpy as np
    from PIL import Image, ImageDraw
    T = PAINT.get("tri")
    if not T:
        return 0
    T = np.concatenate(T).astype(np.float64)
    lo = T.reshape(-1, 2).min(0) - 2.0; hi = T.reshape(-1, 2).max(0) + 2.0
    W, H = int((hi[0] - lo[0]) / cell) + 1, int((hi[1] - lo[1]) / cell) + 1
    im = Image.new("1", (W, H), 0)
    dr = ImageDraw.Draw(im)
    Q = (T - lo) / cell
    for tri in Q:
        dr.polygon([(float(p[0]), float(p[1])) for p in tri], fill=1)
    PAINT_R.update(img=np.array(im, bool), lo=lo, cell=cell)
    return int(PAINT_R["img"].sum())


def _street_segments(roads):
    """the street segments' centre lines, for the lane audit: start points, unit directions, lengths"""
    import numpy as np
    A, D, L = [], [], []
    for a, nb in roads.adj.items():
        for b in nb:
            if b <= a:
                continue
            pa, pb = np.array(roads.nodes[a], float), np.array(roads.nodes[b], float)
            l = float(np.linalg.norm(pb - pa))
            if l < 1.0:
                continue
            A.append(pa); D.append((pb - pa) / l); L.append(l)
    return np.array(A), np.array(D), np.array(L)


def _street_side(seg, x, y, hd):
    """how far the car's middle is LEFT of the centre line of the street it drives along (m; above 0: the wrong side),
    or None near an intersection (16 m), off the streets, or across them"""
    import numpy as np
    A, D, L = seg
    if not len(A):
        return None
    p = np.array([x, y]); h = np.array([math.cos(hd), math.sin(hd)])
    rel = p - A
    t = (rel * D).sum(1)
    al = D @ h
    ok = (np.abs(al) > 0.85) & (t > 16.0) & (t < L - 16.0)
    if not ok.any():
        return None
    perp = rel[:, 0] * D[:, 1] - rel[:, 1] * D[:, 0]          # right of the segment's own direction: + 
    dist = np.where(ok, np.abs(perp), 1e9)
    i = int(dist.argmin())
    if dist[i] > 8.0:
        return None
    return float(-perp[i] * np.sign(al[i]))                 # left of the way the car goes: +


EDGE = {"walk": 3.0, "kerb": 0.15, "wall_t": 1.0, "wall_h": 1.2}     # the city's edge: sidewalk width, kerb, wall thickness, height


def _box_tris(x0, y0, x1, y1, z0, z1):
    """a box as 12 triangles: vertices (8, 3), faces (12, 3)"""
    import numpy as np
    V = np.array([[x0, y0, z0], [x1, y0, z0], [x1, y1, z0], [x0, y1, z0], [x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]], np.float32)
    F = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5],
                  [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]], np.uint32)
    return V, F


def city_edge(V):
    """the city closed all round, as a real city block ends: just outside the pieces' outline, a sidewalk EDGE['walk'] m
    wide (its kerb EDGE['kerb'] m high) and beyond it a concrete wall EDGE['wall_t'] m thick and EDGE['wall_h'] m high,
    which no car can climb. Returned as boxes [(x0, y0, x1, y1, z0, z1, kind)], kind 1 sidewalk, 2 wall, so that the same
    shapes go into the physics' ground, the lidars' and radars' scene and the cameras."""
    import numpy as np
    lo = V[:, :2].min(0); hi = V[:, :2].max(0)
    w, t, k, h = EDGE["walk"], EDGE["wall_t"], EDGE["kerb"], EDGE["wall_h"]
    ax0, ay0, ax1, ay1 = lo[0] - w, lo[1] - w, hi[0] + w, hi[1] + w          # the sidewalk's outer line
    bx0, by0, bx1, by1 = ax0 - t, ay0 - t, ax1 + t, ay1 + t                  # the wall's outer line
    out = [
        (ax0, ay0, ax1, lo[1], 0.0, k, 1), (ax0, hi[1], ax1, ay1, 0.0, k, 1),   # sidewalks south and north
        (ax0, lo[1], lo[0], hi[1], 0.0, k, 1), (hi[0], lo[1], ax1, hi[1], 0.0, k, 1),   # west and east
        (bx0, by0, bx1, ay0, 0.0, h, 2), (bx0, ay1, bx1, by1, 0.0, h, 2),       # walls south and north
        (bx0, ay0, ax0, ay1, 0.0, h, 2), (ax1, ay0, bx1, ay1, 0.0, h, 2),       # west and east
    ]
    return [tuple(float(q) for q in b[:6]) + (b[6],) for b in out]


def add_city_edge(V, F, K, boxes):
    """the edge's boxes added to the city's triangles (with their classes: 1 sidewalk, 2 wall)"""
    import numpy as np
    Vs, Fs, Ks, nv = [V], [F], [K], len(V)
    for (x0, y0, x1, y1, z0, z1, kind) in boxes:
        bv, bf = _box_tris(x0, y0, x1, y1, z0, z1)
        Vs.append(bv); Fs.append(bf + nv); Ks.append(np.full(len(bf), kind, np.uint8)); nv += len(bv)
    return np.vstack(Vs).astype(np.float32), np.vstack(Fs).astype(np.uint32), np.concatenate(Ks)


def drive_city(ctx):
    import numpy as np
    P = ctx.params
    seed = int(float(P.get("seed", 1) or 0))
    if seed <= 0:                                        # 0: a new drive every time (the seed is logged, to repeat it)
        import secrets
        seed = 1000 + secrets.randbelow(899000)
        ctx.log("Seed: %d, chosen at random (set seed %d to drive this again)." % (seed, seed))
    rng = np.random.default_rng(seed)
    live = float(P.get("live_speed", 1.0) or 0.0)          # 1: real time; 0: as fast as it goes (no live view)
    minutes = float(P.get("drive_min", 0) or 0)            # 0: until the run is stopped
    if live <= 0 and minutes <= 0:
        minutes = 10.0
    show_lidar = str(P.get("lidar_in_view", "true")).lower() not in ("false", "0", "no", "off")
    yaw_off = math.radians(float(P.get("model_yaw_deg", 90)))
    outside_c = float(P.get("outside_c", 9))
    t_build = time.time()

    # ---- the city, its streets, the lights
    paths = [str(f.path) for f in ctx.inputs.get("city", []) or []]
    V, F, K = load_meshes(paths)
    raster = kerb_raster(V, F, K)
    try:
        n_paint = paint_raster()
        ctx.log("Lane paint for the lidar's intensity: %.0f m2 of painted lines." % (n_paint * 0.04))
    except Exception as e:
        ctx.log("Lane paint map not made (%s): the lidar grid's paint channel stays empty." % e)
    roads = Roads(raster, None)
    # the city's speed limits, street by street (the same map every drive): the perimeter road along the city's edge
    # 45 km/h; inside, 30 km/h mostly, some 25 and 20
    rng_lim = np.random.default_rng(2026)
    roads.limit = {}
    _nodes = roads.nodes.values() if isinstance(roads.nodes, dict) else roads.nodes
    _NP = np.array([tuple(p_)[:2] for p_ in _nodes], float)
    _bx0, _by0 = _NP.min(0); _bx1, _by1 = _NP.max(0)
    def _on_edge(p_, q_, tol=20.0):
        """both ends of the street along the same side of the city's outermost intersections"""
        for ax_, val_ in ((0, _bx0), (0, _bx1), (1, _by0), (1, _by1)):
            if abs(p_[ax_] - val_) < tol and abs(q_[ax_] - val_) < tol:
                return True
        return False
    n_perim = 0
    for a_, nb_ in roads.adj.items():
        for b_ in nb_:
            if (a_, b_) not in roads.limit:
                if _on_edge(roads.nodes[a_], roads.nodes[b_]):
                    kmh = 45.0; n_perim += 1
                else:
                    kmh = float(rng_lim.choice([20, 25, 30], p=[0.15, 0.25, 0.6]))
                roads.limit[(a_, b_)] = roads.limit[(b_, a_)] = kmh / 3.6
    ctx.log("Speed limits: %d perimeter street segments at 45 km/h; inside the city 30 km/h mostly, some 25 and 20." % n_perim)
    lim_A, lim_D, lim_L, lim_V = [], [], [], []
    for (a_, b_), v_ in roads.limit.items():
        if a_ < b_:
            pa_, pb_ = np.array(roads.nodes[a_], float), np.array(roads.nodes[b_], float)
            l_ = float(np.linalg.norm(pb_ - pa_))
            if l_ > 1.0:
                lim_A.append(pa_); lim_D.append((pb_ - pa_) / l_); lim_L.append(l_); lim_V.append(v_)
    lim_A, lim_D, lim_L, lim_V = np.array(lim_A), np.array(lim_D), np.array(lim_L), np.array(lim_V)
    cur_lim = [SPEED_LIMIT]

    def limit_here(x_, y_):
        """the limit of the street the car is on (its navigation map, as a car's navigation shows it)"""
        if not len(lim_A):
            return SPEED_LIMIT
        rel_ = np.array([x_, y_]) - lim_A
        t_ = np.clip((rel_ * lim_D).sum(1), 0, lim_L)
        dd_ = np.linalg.norm(rel_ - t_[:, None] * lim_D, axis=1)
        return float(lim_V[int(dd_.argmin())])
    nseg = sum(len(a) for a in roads.adj.values()) // 2
    signals = Signals(roads, rng)
    edge = city_edge(V)                                  # the city closed all round: sidewalk and wall at its edge
    V, F, K = add_city_edge(V, F, K, edge)
    ctx.log("City edge: a %.0f m sidewalk and a %.1f m wall all round, x %.1f to %.1f, y %.1f to %.1f (the car cannot leave the city)."
            % (EDGE["walk"], EDGE["wall_h"], edge[4][0], edge[4][2], edge[4][1], edge[5][3]))
    rays = _rays_scene(V, F)
    t_g = time.time()
    Hm, gx0, gy0, gcell = ground_heights(rays, V, F, K)
    WORLD.update({"H": Hm, "x0": gx0, "y0": gy0, "cell": gcell})
    ctx.log("Ground for the physics: %d x %d cells of %.1f m (streets, kerbs, sidewalks, posts, buildings), in %.1f s; kerb tops %.2f m (median of the sidewalk)."
            % (Hm.shape[1], Hm.shape[0], gcell, time.time() - t_g, float(np.median(Hm[(Hm > 0.05) & (Hm < 0.4)])) if ((Hm > 0.05) & (Hm < 0.4)).any() else 0.0))
    lamps = []
    try:
        t_l = time.time()
        lamps, lst = find_lamps(rays, Hm, gx0, gy0, gcell)
        ctx.log("Street lamps found on the city's poles: %d (%d with a pole, of %d small high patches over open ground), in %.1f s."
                % (len(lamps), lst["poles"], lst["patches"], time.time() - t_l))
    except Exception as e:
        ctx.log("Street lamps: not found (%s)." % e)
    traffic = None
    try:
        t_tr = time.time()
        traffic = Traffic(roads, signals, np.random.default_rng(seed + 7919),   # its own dice: the robotaxi's start stays the same
                          n_drive=int(P.get("traffic_cars", 14) if P.get("traffic_cars") is not None else 14),
                          n_park=int(P.get("parked_cars", 26) if P.get("parked_cars") is not None else 26))
        ctx.log("Traffic: %d cars driving round the robotaxi, %d parking spots along the kerbs (%d parked at a time near it), in %.1f s."
                % (traffic.n_drive, len(traffic.spots), traffic.n_park, time.time() - t_tr))
    except Exception as e:
        ctx.log("Traffic: none (%s)." % e)
    # ---- the cameras (rendered only when asked: "check" puts the ten pictures on a page every cam_check_s seconds)
    cam_mode = str(P.get("cameras", "off") or "off").strip().lower()
    rig, cam_ms, last_cam = None, [], -1e9
    if cam_mode not in ("off", "none", "false", "0", ""):
        try:
            rig = CamRig(paths, int(P.get("cam_width", 480) or 480), int(P.get("cam_height", 270) or 270), log=ctx.log)
            cam_hour = float(P.get("cam_hour", 15.5) if P.get("cam_hour") is not None else 15.5)
            if cam_hour < 0:                                    # a random hour for each drive: half in daylight, a quarter
                hr_rng = np.random.default_rng(seed + 13)       # at dusk or dawn, a quarter at night
                u_ = hr_rng.random()
                if u_ < 0.5:
                    cam_hour = float(hr_rng.uniform(7.0, 18.5))
                elif u_ < 0.75:
                    cam_hour = float(hr_rng.uniform(18.5, 20.5) if hr_rng.random() < 0.6 else hr_rng.uniform(5.5, 7.0))
                else:
                    cam_hour = float((hr_rng.uniform(20.5, 29.5)) % 24.0)
            rig.hour(cam_hour)
            rig.lamps = lamps
            rig.add_edge(edge)
            ctx.log("Cameras: %s, the light of %02d:%02d; %d street lamps, car lights, glare and night noise in the pictures."
                    % (cam_mode, int(cam_hour), int(round((cam_hour % 1) * 60)) % 60, len(lamps)))
        except Exception as e:
            ctx.log("Cameras: off (%s)." % e)
            rig = None
    # ---- the weather (the cameras' pictures and the lidar returns the student gets; the view is told on "env")
    wx_mode = str(P.get("weather", "clear") or "clear").strip().lower()
    if wx_mode not in WEATHER:
        wx_mode = "clear"
    wx_rng = np.random.default_rng(seed + 31)
    if rig is not None:
        rig.weather(wx_mode)
    env_hour = [float(cam_hour) if rig is not None else float(P.get("cam_hour", 15.5) or 15.5)]
    last_env = [-1e9]

    def env_msg():
        return {"weather": wx_mode, "hour": round(env_hour[0], 2), "traffic_cars": traffic.n_drive if traffic is not None else 0,
                "parked_cars": traffic.n_park if traffic is not None else 0,
                "edge": [[round(b[0], 2), round(b[1], 2), round(b[2], 2), round(b[3], 2), round(b[5], 2), b[6]] for b in edge]}
    if wx_mode != "clear" or traffic is not None:
        ctx.log("Environment: weather %s, %s cars driving, %s parked." % (wx_mode, env_msg()["traffic_cars"], env_msg()["parked_cars"]))
    big = [i for i, a in roads.adj.items() if len(a) >= 3]
    ctx.log("City: %d triangles; %d intersections, %d street segments, %d with traffic lights. Built in %.1f s."
            % (len(F), len(roads.nodes), nseg, len(signals.nodes), time.time() - t_build))

    def random_goal(frm, min_m=150.0):
        # any intersection of the city at least min_m away, all equally likely (a far-only rule sent every ride to the
        # opposite corner of this small city, back and forth)
        p0 = np.array(roads.nodes[frm])
        far = [i for i in big if np.linalg.norm(np.array(roads.nodes[i]) - p0) > min_m]
        return int(rng.choice(far or big))

    # ---- each ride: a car double-parked in the lane somewhere on the way, on 6 rides in 10 (on a straight, 30 m and more
    # from any intersection, 60 m and more from the car and from the stop), and the kerb at the stop kept free of parked
    # cars, so the passenger's stop is reachable
    blk_rng = np.random.default_rng(seed + 4111)

    def trip_extras(tr, s_from):
        if traffic is None:
            return
        Pt = tr.pts
        Lt = float(tr.route.s[-1])
        clear = [(float(Pt[-1, 0]), float(Pt[-1, 1]), 25.0)]
        bl = []
        if blk_rng.random() < 0.6 and Lt - s_from > 200.0:
            for _ in range(25):
                sb = float(blk_rng.uniform(s_from + 70.0, Lt - 70.0))
                xb, yb, hb, _v = tr.route.at(sb)
                bend_ = abs((tr.route.at(sb + 15.0)[2] - tr.route.at(sb - 15.0)[2] + math.pi) % (2 * math.pi) - math.pi)
                if bend_ > 0.05 or any(math.hypot(nx_ - xb, ny_ - yb) < 30.0 for (nx_, ny_) in roads.nodes):
                    continue
                bl.append((float(xb), float(yb), float(hb), int(blk_rng.integers(TRAFFIC_MODELS))))
                break
        traffic.set_trip(bl, clear)
        if bl:
            ctx.log("A car is double-parked in the lane on this ride, at (%.1f, %.1f)." % (bl[0][0], bl[0][1]))

    # ---- the first ride: from a random intersection, to a random one at least 500 m away
    # (a start with its first 25 m of lane free: not right behind a block or a post standing in the street)
    for _try in range(30):
        a0 = int(rng.choice(big))
        b0 = int(rng.choice(roads.adj[a0]))
        seq = roads.shortest(b0, random_goal(b0), ban=(b0, a0))
        trip = Trip(roads, [a0] + seq)
        pts = trip.pts
        if _start_free(pts):
            break
    trip_extras(trip, 0.0)
    h0 = math.atan2(pts[1, 1] - pts[0, 1], pts[1, 0] - pts[0, 0])
    car = CityCar(ctx, rays, float(pts[0, 0]), float(pts[0, 1]), h0, seed=seed)
    d = car.d
    ds = _settings(ctx.parts["driver"])
    # passenger comfort: the teacher plans its stops and speeds gently, and a comfort layer (like a drive-by-wire's
    # rate limits) smooths whatever the driver asks: acceleration capped, jerk limited; hard braking only when needed
    comfort_on = str(P.get("comfort", "on") or "on").lower() in ("on", "true", "1", "yes")
    C_ACC = float(P.get("comfort_accel_mps2", 1.5) or 1.5)
    C_DEC = float(P.get("comfort_decel_mps2", 2.0) or 2.0)
    C_JERK = float(P.get("comfort_jerk_mps3", 1.5) or 1.5)
    if comfort_on:
        ds = dict(ds, plan_decel_mps2=min(float(ds.get("plan_decel_mps2", 2.5)), 1.5), max_accel_mps2=min(float(ds.get("max_accel_mps2", 2.0)), C_ACC),
                  speed_kp=min(float(ds.get("speed_kp", 0.9)), 0.6))
    F_DRV, B_BRK = (255 + 350) * 10.65 / 0.372 * 0.95, 2 * (3200 + 1700) / 0.372
    D = _fn(ctx.parts["driver"], "Driver")(ds, 2.988, car.mass, drive_force_n=F_DRV, brake_force_n=B_BRK)
    _fast_perceive(D)

    def cmd_acc(oo):                                     # the acceleration a drive/brake command asks for
        return (float(oo["drive"]) * F_DRV - max(0.0, float(oo["brake"])) * B_BRK) / car.mass

    def acc_cmd(oo, a, v):                               # and back: regeneration first, the friction brakes for the rest
        f = car.mass * a
        if a >= 0:
            return dict(oo, drive=min(1.0, f / F_DRV), brake=0.0)
        regen = min(-f, 0.35 * car.mass * 9.81) if v > 1.0 else 0.0
        return dict(oo, drive=-regen / F_DRV, brake=min(1.0, max(0.0, (-f - regen) / B_BRK)))

    def comfy(oo, a_prev, v, hold):
        """the command after the comfort layer, and the acceleration it gives: speeding up at most C_ACC and no faster
        than C_JERK per second; braking eases in at 2 x C_JERK up to C_DEC, beyond that (an emergency, a late stop) at
        8 m/s3 with no cap; letting go of the brakes at C_JERK. hold: standing, reversing, tests: passed as they are"""
        a_c = cmd_acc(oo)
        if not comfort_on or hold:
            return oo, 0.0 if v < 0.5 else a_c
        tgt = min(a_c, C_ACC)
        if tgt < a_prev:
            j = 2.0 * C_JERK if tgt >= -C_DEC else 8.0
        else:
            j = C_JERK
        a_n = a_prev + max(-j * car.dt, min(j * car.dt, tgt - a_prev))
        return acc_cmd(oo, a_n, v), a_n
    a_cmf = 0.0
    # what a passenger feels: the acceleration along and across the car, smoothed over about 0.3 s, and its jerk
    cf = {"a_long": 0.0, "a_lat": 0.0, "jerk": 0.0, "v_prev": None, "a_prev": 0.0, "win_long": 0.0, "win_lat": 0.0,
          "last_sign": 0, "last_sign_t": -1e9}
    cstat = {"s_brake_over_2": 0.0, "s_brake_over_3": 0.0, "s_accel_over_2": 0.0, "s_lat_over_2": 0.0, "s_jerk_over_2": 0.0,
             "peak_brake": 0.0, "peak_accel": 0.0, "peak_lat": 0.0, "surges": 0, "s_moving": 0.0, "comfort_layer_s": 0.0}
    front = float(ds.get("front_overhang_m", 2.36))
    stop_gap = float(ds.get("stop_gap_m", 3.0))
    for _ in range(int(1.0 / car.dt)):
        car.step(0.0, 0.3, 0.0)
    car.t = 0.0
    car.fresh = car.torch.ones(1, dtype=car.torch.bool)
    la0, lo0 = latlon(pts[0, 0], pts[0, 1])
    ctx.log("Start at %.6f, %.6f on %s; first ride to %s, %.0f m." % (la0, lo0, roads.street_of(a0, seq[0]), trip.dest_name, trip.L))

    # ---- live: items sent when their moment comes, the simulation a little ahead of the clock
    q, qlock, done = collections.deque(), threading.Lock(), [False]
    t_wall0 = [None]
    LEAD = 4.5

    # the playback clock follows the simulation's own pace: when the physics runs slower than real time (a busy
    # intersection, many lidar returns), the items would come out late and bunched, then spread, and the view would show
    # the car speeding up and slowing down. Instead the items go out evenly at a playback rate set from how much the sim
    # is ahead (a buffer of about AHEAD s absorbs its short stalls), and that rate changes slowly (over ~2 s, by a few
    # per cent for a short stall), between 0.5 x and 1 x
    AHEAD, newest, prate = 3.0, [None], [1.0]

    def send(t, ch, data):
        if live <= 0:
            return
        with qlock:
            q.append((t, ch, data))

    def sender():
        last = time.time()
        while True:
            now = time.time()
            dtl, last = now - last, now
            batch = []
            with qlock:
                if q:
                    newest[0] = q[-1][0]
                if newest[0] is not None:
                    ahead = t_wall0[0] + newest[0] / live - now     # how far the sim is in front of the clock
                    want = max(0.5, min(1.0, 1.0 - 0.2 * (AHEAD - ahead)))
                    prate[0] += (want - prate[0]) * min(1.0, dtl / 2.0)
                    t_wall0[0] += (1.0 - prate[0]) * dtl
                while q and t_wall0[0] + q[0][0] / live <= now:
                    batch.append(q.popleft())
                empty = not q
            for _, ch, data in batch:
                try:
                    ctx.telemetry(ch, data)
                except Exception as e:
                    ctx.log("telemetry: %s" % e)
            if done[0] and empty:
                return
            time.sleep(0.02)

    segs, labels = _segments(roads), _labels(roads)
    light_xy = [[round(roads.nodes[i][0], 2), round(roads.nodes[i][1], 2)] for i in signals.nodes]

    def site_msg():
        return {"lights": light_xy, "roads": segs, "names": labels, "route": [round(float(v), 1) for v in trip.pts[::8, :2].ravel()],
                "dest": trip.dest, "dest_name": trip.dest_name, "origin": [LAT0, LON0], "length_m": round(trip.L, 1), "trip": trips, "lamps": lamps}

    th = None
    trips = 1
    if live > 0:
        t_wall0[0] = time.time() + 1.0
        th = threading.Thread(target=sender, daemon=True)
        th.start()
        send(0.0, "site", site_msg())

    def light_codes(t):
        return "".join(signals.state(i, t)["ns"][0] + signals.state(i, t)["ew"][0] for i in signals.nodes)

    # ---- the record: written as it goes (the drive has no end until the run is stopped)
    cols = ["t", "trip", "x", "y", "lat", "lon", "heading_deg", "speed_kmh", "target_kmh", "drive_cmd", "brake_cmd", "steer_cmd_deg",
            "obstacle_m", "light", "battery_kw", "soc_pct", "motor_front_c", "motor_rear_c", "battery_c", "odometer_m", "accel_long", "accel_lat", "mode"]
    fcsv = open(ctx.output("result", "drive.csv"), "w")
    fcsv.write(",".join(cols) + "\n")

    T_END = minutes * 60.0 if minutes > 0 else float("inf")
    yellow_choice, why_logged = {}, set()
    stats = {"stops_at_red_lights": 0, "yellow_lights_driven_through": 0, "rides_finished": 0, "rides_redirected": 0, "lidar_stops": 0}
    min_obs = 1e9
    was_stopped_at = None
    last_site, last_light, last_lidar, last_tel, last_nav, last_msg, last_rep = 0.0, -1e9, -1e9, -1e9, -1e9, -1e9, 0.0
    odo, xy_prev = 0.0, (float(d.qpos[0]), float(d.qpos[1]))
    arrived_at = None
    DROP_S = 9.0
    # the passengers: the car starts empty and drives to pick one up; the next ride drops them off; then the next pickup.
    # At each stop the rear right door opens (from 1.2 s, in 1.2 s), stays open while the passenger gets in or out, and
    # closes (6.4-7.6 s); the views animate it from car.door (0 shut .. 1 open) and play its sounds
    pax = {"on": False, "n": 0, "door": 0.0, "swapped": False}

    def door_frac(ta):
        if ta < 1.2 or ta >= 7.6:
            return 0.0
        if ta < 2.4:
            u = (ta - 1.2) / 1.2
            return u * u * (3 - 2 * u)
        if ta < 6.4:
            return 1.0
        u = (ta - 6.4) / 1.2
        return 1.0 - u * u * (3 - 2 * u)
    perceive_every = 5
    seg_arr = _street_segments(roads)
    guard_pts, guard_rng = None, np.random.default_rng(seed + 977)
    guard = {"on": False, "events": 0, "s": 0.0, "hard": 0}
    laud = {"checked_s": 0.0, "wrong_s": 0.0, "events": 0, "in": False, "over_s": 0.0, "vmax": 0.0}
    k = 0
    tb = outside_c + 6.0                                    # the pack's temperature (a lumped model, see below)
    o = {"drive": 0.0, "brake": 0.3, "steer": 0.0, "target_speed": 0.0, "obstacle_m": None, "mode": "ready"}
    goal_req = None
    swerve_until = -1.0
    hard_until = -1.0
    last_pl, seen_block, bypass_end, block_since = None, None, -1.0, None
    bypass_undo = None
    reversing, backed_for = None, None
    skid = 0.0
    on_kerb, last_hit_t, events = set(), -1e9, []
    last_touch_t, reset_req = -1e9, False
    last_car_touch, last_car_hit = -1e9, -1e9
    wait_logged = -1e9
    stuck_xy, stuck_t, light_note, stuck_last = (1e9, 1e9), 0.0, "", 0.0
    last_traf = -1e9

    def new_trip(goal_node, x, y, s_car):
        """a new ride from where the car is to goal_node: on from the next intersection it can still turn at"""
        nonlocal trip, trips
        if arrived_at is not None:
            prev_n, cur_n = trip.seq[-2], trip.seq[-1]
        else:
            nxt = next((m for m in trip.turns if m["s"] > s_car + 15.0), trip.turns[-1])
            j = trip.seq.index(nxt["node"]) if nxt["node"] in trip.seq else len(trip.seq) - 1
            prev_n, cur_n = trip.seq[max(0, j - 1)], trip.seq[j]
        if goal_node == cur_n:
            goal_node = random_goal(cur_n, 200.0)
        rest = roads.shortest(cur_n, goal_node, ban=(cur_n, prev_n))
        if rest is None:
            return False
        trip = Trip(roads, [prev_n] + rest, x, y)
        trip_extras(trip, float(trip.route.nearest(x, y)))
        trips += 1
        D.i_err = 0.0
        return True

    # ---- the record (cameras = record): a training sample every rec_dt seconds, written in shards of samples
    rec, pl_rec, v_prev_rec, rec_every = None, None, None, 10
    # the teacher's recoveries (record): now and then the car is pushed off its line for a moment (the steering nudged
    # aside, or a brake let go late) while the teacher's own command is what is recorded; so the record shows how to come
    # back into the lane and back off from what is ahead, which a teacher that never errs never shows
    pert = {"until": -1.0, "kind": None, "val": 0.0, "next": 8.0, "after": -1.0, "n": 0}
    pert_rng = np.random.default_rng(seed + 57)
    last_reset_t, obs_still = -1e9, 0.0
    gps_route, route_now = GpsRoute(seed), [None]
    if rig is not None and cam_mode == "record":
        rec = Recorder(ctx, list(CAM_MOUNTS), per_shard=int(P.get("rec_per_shard", 200) or 200))
        rec_every = max(perceive_every, int(round(float(P.get("rec_dt", 0.2) or 0.2) / car.dt / perceive_every)) * perceive_every)
        ctx.log("Record: a sample every %.2f s (the ten cameras %d x %d, the lidars, the radars, the car's motion, the next turn; the teacher's commands)."
                % (rec_every * car.dt, rig.W, rig.H))
    # ---- driver = student: a trained network drives, from the car's sensors only (the cameras rendered as for the record,
    # the lidar grid, the car's motion, the next turn); the teacher still works out what it would do, only to compare
    stud, stud_hold, stud_every, stud_stats, sense_v = None, None, 10, {"decisions": 0, "steer_diff_deg": 0.0, "ms": 0.0, "kerbs": 0, "takeovers": 0, "teacher_s": 0.0}, [None]
    last_pv = last_lv = -1e9
    # takeover (for DAgger rounds): when the student strays too far from its lane, the teacher takes the wheel for a few
    # seconds and hands it back; with cameras = record, the teacher's commands are recorded at the student's own states
    takeover_on = str(P.get("takeover", "off") or "off").lower() in ("on", "true", "1", "yes")
    take_lat = float(P.get("takeover_lat_m", 1.5) or 1.5)
    take_head = math.radians(float(P.get("takeover_head_deg", 25) or 25))
    take_s = float(P.get("takeover_s", 3.0) or 3.0)
    take_until = -1e9
    # live pictures (camera pages, the student's view): every 1-2 s when the drive is watched live, every 10 s when it runs
    # as fast as it can (live speed 0: recording, exams), so a run's live data stays small
    pic_every = 10.0 if float(P.get("live_speed", 1) or 0) <= 0 else 1.0
    if str(P.get("driver", "teacher") or "teacher").lower().startswith("student"):
        sp_ = [str(f.path) for f in ctx.inputs.get("student", []) or []]
        tsp = next((p_ for p_ in sp_ if p_.endswith("student_ts.pt")), None)
        if tsp is not None:
            tsp = readable_input(tsp)
        if tsp is None or rig is None:
            raise RuntimeError("driver = student needs the trained student_ts.pt wired into Student, and cameras check or record")
        import torch as _torch
        sdev = _torch.device("cuda" if _torch.cuda.is_available() else "cpu")
        stud = _torch.jit.load(tsp, map_location=sdev).eval()
        sj = next((json.load(open(p_)) for p_ in sp_ if p_.endswith("student.json")), {})
        hw = sj.get("img_hw")
        if hw and (int(hw[0]) != rig.H or int(hw[1]) != rig.W):
            raise RuntimeError("the student learnt from %d x %d pictures: set cam_width %d, cam_height %d" % (hw[1], hw[0], hw[1], hw[0]))
        stud_names = sj.get("cams") or list(CAM_MOUNTS)
        stud_route = "route" in str(sj.get("inputs", ""))
        stud_bev = Recorder(ctx, stud_names)
        stud_bev_ch = [2]
        try:
            stud_bev_ch[0] = int(stud.state_dict()["bev.0.weight"].shape[1])
        except Exception:
            pass
        stud_every = max(perceive_every, int(round(float(P.get("rec_dt", 0.2) or 0.2) / car.dt / perceive_every)) * perceive_every)
        ctx.log("Driver: the student (%s, epoch %s), from the car's sensors only, a decision every %.2f s, on %s."
                % (os.path.basename(tsp), sj.get("epoch", "?"), stud_every * car.dt, sdev))

    def sense_now():
        """what the car's own sensors give now: the ten pictures, the lidar points (with the other cars'), its motion, the
        next turn"""
        cpos, cR = cam_model_frame(d, yaw_off)
        fr = rig.frames(cpos, cR, car.t, traffic, signals, roads)
        pts = pl_rec
        if traffic is not None:
            tp_ = traffic.points(car.R_body(), d.xpos[car.cid].copy(), car.ground_at(x, y))
            if tp_ is not None and len(tp_):
                pts = tp_ if pts is None or not len(pts) else np.vstack([pts, tp_])
        vb = car.R_body().T @ np.asarray(d.qvel[0:3], float)
        dts = (car.t - sense_v[0][1]) if sense_v[0] is not None else 0.0
        acc = (vb - sense_v[0][0]) / dts if dts > 1e-6 else np.zeros(3)
        sense_v[0] = (vb, car.t)
        st_ang = 0.5 * (float(d.qpos[car.qadr["steer_fl"]]) + float(d.qpos[car.qadr["steer_fr"]]))
        nt = next((m_ for m_ in trip.turns if m_["s"] > s_car), None)
        left_m = max(0.0, trip.L - s_car)
        nav = [REC_TURN.get(nt["turn"], 0) if nt is not None else 3, (nt["s"] - s_car) if nt is not None else left_m, left_m, cur_lim[0]]
        ego = [float(v_est), float(d.qvel[5]), float(acc[0]), float(acc[1]), st_ang]
        route_now[0] = gps_route(route, s_car, x, y, hd, car.t)
        return fr, weather_lidar(pts, WEATHER[wx_mode], wx_rng), ego, nav
    # the pace report: where the worker's time goes, per second of simulated time (logged every minute of the drive)
    prof, prof_mark = {}, [time.perf_counter(), car.t]

    def _timed(name, fn):
        def w(*a, **kw):
            t0_ = time.perf_counter()
            try:
                return fn(*a, **kw)
            finally:
                prof[name] = prof.get(name, 0.0) + time.perf_counter() - t0_
        return w
    try:
        car.step = _timed("physics", car.step)
        car.skip_cam_parts = True                         # (the city's cameras are rendered by the camera rig, not these parts)
        car.cast = _timed("  in physics: ray casting", car.cast)
        for n_, p_ in car.lidars.items():
            p_.update = _timed("  in physics: lidar parts", p_.update)
        for n_, p_ in car.radars.items():
            p_.update = _timed("  in physics: radar parts", p_.update)
        for p_ in car.drive + [car.brakes, car.steering, car.gvpm, car.battery]:
            p_.update = _timed("  in physics: drive, brake, steering, GNSS, battery parts", p_.update)

        class _MjTimed:
            def __init__(self, mj_):
                self._mj = mj_
                self.mj_step = _timed("  in physics: MuJoCo steps", mj_.mj_step)

            def __getattr__(self, a_):
                return getattr(self._mj, a_)
        car.mj = _MjTimed(car.mj)
        car.perception = _timed("lidars and radars", car.perception)
        D.perceive = _timed("teacher's perception", D.perceive)
        if rig is not None:
            rig.frames = _timed("cameras (10 views)", rig.frames)
        if traffic is not None:
            traffic.update = _timed("traffic", traffic.update)
            traffic.points = _timed("traffic in the lidars", traffic.points)
        if stud is not None:
            _stud_net = stud
            stud = _timed("student network", lambda *a: _stud_net(*a))
        globals()["student_view"] = _timed("perception page", student_view)
        globals()["cam_live_picture"] = _timed("live pictures (JPEG)", cam_live_picture)
        if stud is not None:
            stud_bev.bev = _timed("student's lidar grid", stud_bev.bev)
    except Exception as e_p:
        ctx.log("Pace report: not all parts timed (%s)" % e_p)
    while car.t < T_END:
        if live > 0:     # keep at most LEAD seconds ahead of the clock
            while car.t / live > time.time() - t_wall0[0] + LEAD:
                time.sleep(0.01)
                prof["waiting for the clock (spare)"] = prof.get("waiting for the clock (spare)", 0.0) + 0.01
        pose, v_est = car.pose()
        x, y, hd = pose
        route = trip.route
        s_car = route.nearest(x, y)
        # ---- what the views asked for: a destination (from the map, or a point picked in the 3D view)
        if car.t - last_msg >= 0.25:
            last_msg = car.t
            try:
                msgs = ctx.messages("control") or []
            except Exception:
                msgs = []
            for mm in msgs:
                dd = mm.get("data") if isinstance(mm, dict) else None
                if not isinstance(dd, dict):
                    continue
                c, v = str(dd.get("control", "")).lower(), dd.get("value")
                if c in ("goal", "destination", "pick") and isinstance(v, (list, tuple)) and len(v) >= 2:
                    goal_req = roads.nearest_node(float(v[0]), float(v[1]))
                elif c in ("random", "anywhere"):
                    goal_req = -1
                elif c in ("brake", "emergency", "emergency stop"):
                    hard_until = car.t + 3.0             # a test: a full emergency stop
                elif c in ("swerve", "swerve right", "kerb"):
                    swerve_until = car.t + 1.4           # a test: the car veers toward the kerb on its right
                elif c in ("reset", "reset the car"):
                    reset_req = True
                elif c == "weather" and str(v).lower() in WEATHER:            # the test ground's settings, live
                    wx_mode = str(v).lower()
                    if rig is not None:
                        rig.weather(wx_mode)
                    ctx.log("t %.0f s: the weather is now %s." % (car.t, wx_mode)); last_env[0] = -1e9
                elif c == "hour" and v is not None:
                    env_hour[0] = float(v) % 24.0
                    if rig is not None:
                        rig.hour(env_hour[0])
                    ctx.log("t %.0f s: the light of %02d:%02d." % (car.t, int(env_hour[0]), int(round(env_hour[0] % 1 * 60)) % 60)); last_env[0] = -1e9
                elif c in ("traffic_cars", "parked_cars") and v is not None and traffic is not None:
                    nv = max(0, min(80, int(round(float(v)))))
                    if c == "traffic_cars":
                        traffic.n_drive = nv
                        if len(traffic.cars) > nv:                 # the farthest ones leave first
                            traffic.cars = sorted(traffic.cars, key=lambda c_: math.hypot(c_["x"] - x, c_["y"] - y))[:nv]
                    else:
                        traffic.n_park, traffic.park_ctr = nv, None
                    ctx.log("t %.0f s: %s now %d." % (car.t, "cars driving" if c == "traffic_cars" else "parked cars", nv)); last_env[0] = -1e9
                elif c == "view_error":                  # a script of the 3D view failed: its message, for the log
                    txt = str(v)[:400]
                    if txt not in why_logged and len(why_logged) < 200:
                        why_logged.add(txt)
                        ctx.log("3D view script error: " + txt)
        if car.t - last_env[0] >= 2.0:
            last_env[0] = car.t
            send(car.t, "env", env_msg())
        # stuck: not moved 1.5 m in 45 s (wedged against a post after a bump, or a lane blocked for good), and not
        # waiting at a red light or at a destination: put it back on the route, on the first clear place ahead, as the
        # Reset button does
        # (the time counts only while the light is not red: a red only pauses it, it does not start it again, so a car
        # stuck at a light that keeps turning red and green is still caught)
        if arrived_at is not None or math.hypot(x - stuck_xy[0], y - stuck_xy[1]) > 1.5:
            stuck_xy, stuck_t, stuck_last = (x, y), 0.0, car.t
        else:
            if light_note != "red":
                stuck_t += max(0.0, car.t - stuck_last)
            stuck_last = car.t
            if stuck_t > 45.0 and not reset_req:
                ctx.log("t %.0f s: stuck at (%.1f, %.1f) for %.0f s (not counting red lights): placed back on the route ahead." % (car.t, x, y, stuck_t))
                reset_req = True
        if not reset_req:                                # fallen off, or on its side or roof: straight back on the route
            qz_ = d.qpos[3:7]
            up_z = 1.0 - 2.0 * (float(qz_[1]) ** 2 + float(qz_[2]) ** 2)
            if float(d.qpos[2]) < -0.8 or up_z < 0.3:
                ctx.log("t %.0f s: the car %s at (%.1f, %.1f): placed back on the route." % (car.t, "fell" if float(d.qpos[2]) < -0.8 else "rolled over", x, y))
                reset_req = True
        if reset_req:                                    # the reset: back on the route a little ahead, standing still
            stuck_xy, stuck_t = (1e9, 1e9), 0.0
            reset_req = False
            last_reset_t = car.t
            # the first clear place on the route ahead: nothing standing there (kerb, post, building), no other car
            # within 8 m, and 12 m of free lane in front, so the car does not land on what had stopped it
            s0 = route.nearest(x, y); Lr = float(route.s[-1]); s_r = min(s0 + 3.0, Lr)
            for s_try in np.arange(s0 + 10.0, min(s0 + 90.0, Lr - 1.0), 2.0):     # (10 m on: past the post or railing it was wedged on)
                seg = [route.at(float(q))[:2] for q in np.arange(s_try, min(s_try + 12.0, Lr), 1.0)]
                if len(seg) < 2 or not _start_free(seg, ahead=12.0):
                    continue
                xa, ya = seg[0]
                if any((c_["x"] - xa) ** 2 + (c_["y"] - ya) ** 2 < 8.0 ** 2 for c_ in (traffic.cars if traffic else [])):
                    continue
                if any((sp_[0] - xa) ** 2 + (sp_[1] - ya) ** 2 < 7.0 ** 2 for _, sp_ in (traffic.parked if traffic else [])):
                    continue
                s_r = float(s_try); break
            xr, yr, hr, _ = route.at(float(s_r))
            car.place(float(xr), float(yr), float(hr))
            reversing, backed_for, seen_block, block_since, bypass_end = None, None, None, None, -1.0
            bypass_undo = None
            hard_until, swerve_until = -1.0, -1.0
            on_kerb, last_hit_t, last_touch_t = set(), car.t, car.t
            ev = "the car was reset onto the route at (%.1f, %.1f)" % (xr, yr)
            events.append((car.t, ev)); send(car.t, "event", {"text": ev, "kind": "reset"})
            ctx.log("t %.0f s: %s." % (car.t, ev))
            pose, v_est = car.pose()
            x, y, hd = pose
            s_car = route.nearest(x, y)
        if goal_req is not None:
            g = random_goal(trip.seq[-1]) if goal_req == -1 else goal_req
            if new_trip(g, x, y, s_car):
                if arrived_at is None:
                    stats["rides_redirected"] += 1
                arrived_at = None
                ctx.log("t %.0f s: new destination %s (%.0f m), %s.%s" % (car.t, trip.dest_name, trip.L,
                        ("to drop off passenger %d" % pax["n"]) if pax["on"] else ("to pick up passenger %d" % (pax["n"] + 1)),
                        (" Fixed things in the lane: " + trip.avoid_note) if getattr(trip, "avoid_note", "") else ""))
                send(car.t, "site", site_msg()); last_site = car.t
                route = trip.route
                s_car = route.nearest(x, y)
            goal_req = None
        if k % perceive_every == 0:
            pl, radar = car.perception()
            if rec is not None or stud is not None:
                pl_rec = None if pl is None else np.array(pl, copy=True)
            if pl is not None and len(pl):
                sel = (pl[:, 0] > front) & (pl[:, 0] < 70.0) & (np.abs(pl[:, 1]) < 18.0) & (pl[:, 2] > float(ds.get("min_obstacle_height_m", 0.3))) & (pl[:, 2] < 2.5)
                pl = pl[sel]
                if len(pl) > 3000:
                    pl = pl[rng.choice(len(pl), 3000, replace=False)]
            if traffic is not None:                       # the other cars, as the lidars see them
                try:
                    tp = traffic.points(car.R_body(), d.xpos[car.cid].copy(), car.ground_at(x, y))
                    if tp is not None and len(tp):
                        tp = tp[(tp[:, 0] > front) & (tp[:, 0] < 70.0) & (np.abs(tp[:, 1]) < 18.0)]
                        if len(tp):
                            pl = tp if pl is None or not len(pl) else np.vstack([pl, tp])
                except Exception:
                    pass
            last_pl = pl                                  # (with the other cars: the sidestep logic must see them)
            if stud is not None and pl is not None and len(pl):
                # what the safety guard sees: the same lidar points, through the weather
                try:
                    guard_pts = weather_lidar(np.array(pl, copy=True), WEATHER[wx_mode], guard_rng)
                except Exception:
                    guard_pts = pl
            D.perceive(pl, radar, pose, route)
        if traffic is not None and k % 5 == 0:
            try:
                traffic.update(5 * car.dt, car.t, (x, y, hd, v_est))
                # the nearest of them in the physics, so a touch is a real collision
                # (only those within 35 m: farther ones cannot touch it before the next update, and cost the physics nothing)
                near = sorted((c_ for c_ in traffic.cars if (c_["x"] - x) ** 2 + (c_["y"] - y) ** 2 < 35.0 ** 2),
                              key=lambda c_: (c_["x"] - x) ** 2 + (c_["y"] - y) ** 2)[:TRAFFIC_BODIES - 12]
                pk = sorted((sp for _, sp in traffic.parked if (sp[0] - x) ** 2 + (sp[1] - y) ** 2 < 35.0 ** 2),
                            key=lambda s_: (s_[0] - x) ** 2 + (s_[1] - y) ** 2)[:12]
                car.set_traffic([(c_["x"], c_["y"], c_["yaw"]) for c_ in near] + [(s_[0], s_[1], s_[2]) for s_ in pk])
            except Exception as e:
                if "traffic" not in why_logged:
                    why_logged.add("traffic"); ctx.log("Traffic stopped: %s" % e)
                traffic = None
            if traffic is not None and live > 0 and car.t - last_traf >= 0.5 - 1e-6:     # twice a second: the view moves them smoothly between
                last_traf = car.t
                send(car.t, "traffic", traffic.message(car.t))
        if rig is not None and cam_mode == "check" and k % 5 == 0 and car.t - last_cam >= float(P.get("cam_check_s", 15) or 15):
            last_cam = car.t
            try:
                t_c = time.time()
                cpos, cR = cam_model_frame(d, yaw_off)
                fr = rig.frames(cpos, cR, car.t, traffic, signals, roads)
                cam_ms.append((time.time() - t_c) * 1000.0)
                lab = "t %.1f s   car %.1f, %.1f   heading %.0f deg   %.0f km/h   lights here: %s   %.0f ms for 10 cameras" % (
                    car.t, x, y, math.degrees(hd) % 360, v_est * 3.6, light_note or "-", cam_ms[-1])
                pg = CamRig.sheet(fr, lab)
                pg.save(ctx.output("result", "cams_%06.1f.jpg" % car.t), quality=88)
                if stud is None:
                    cam_live(ctx, pg, "seed %d · t %.0f s · %.0f km/h · the teacher drives" % (seed, car.t, v_est * 3.6), car.t)
            except Exception as e:
                import traceback
                ctx.log("Cameras stopped: %s\n%s" % (e, traceback.format_exc()[-1500:]))
                rig = None
        # ---- something standing still in the lane (a block, a barrier, debris): the car stops before it, as it must; if
        # the thing stays where it is and the other lane is free beside it, the car goes round it slowly, the way a driver
        # would (a smooth sidestep into the opposite lane, then back), instead of waiting for ever
        in_zone = any(zn[0] - 30.0 < s_car < zn[1] for zn in getattr(trip, "zones", []))
        rq_ = route.at(s_car)
        lat_rt = -(x - rq_[0]) * math.sin(rq_[2]) + (y - rq_[1]) * math.cos(rq_[2])
        if k % perceive_every == 0 and last_pl is not None and len(last_pl) and s_car > bypass_end and arrived_at is None and not in_zone and abs(lat_rt) < 0.8:
            P_ = last_pl
            lane = P_[(np.abs(P_[:, 1]) < 1.5) & (P_[:, 0] > front) & (P_[:, 0] < front + 35.0)]
            if len(lane) >= 3:
                x_min = float(lane[:, 0].min())
                blob = lane[lane[:, 0] < x_min + 6.0]
                Rb_ = car.R_body(); pb_ = d.xpos[car.cid].copy()
                wpos = Rb_ @ np.array([x_min, float(np.median(blob[:, 1])), 0.0]) + pb_
                if seen_block is None or math.hypot(wpos[0] - seen_block[0], wpos[1] - seen_block[1]) > 1.2:
                    keep_t = block_since is not None and block_since < car.t - 9.0 and backed_for is not None and math.hypot(backed_for[0] - wpos[0], backed_for[1] - wpos[1]) < 2.5
                    seen_block = (float(wpos[0]), float(wpos[1]))
                    if not keep_t:
                        block_since = car.t
                elif car.t - block_since > (1.0 if v_est < 0.5 else 2.5):
                    # it stays put: is there room beside it?
                    all_ = P_[(P_[:, 0] > front) & (P_[:, 0] < front + 50.0)]
                    blk = all_[(all_[:, 0] > x_min - 0.5) & (all_[:, 0] < x_min + 6.0) & (np.abs(all_[:, 1]) < 3.0)]
                    y_left = float(blk[:, 1].max()) if len(blk) else 1.0
                    x_far = float(blk[:, 0].max()) if len(blk) else x_min + 1.0
                    need = y_left + 0.95 + 0.6
                    side = all_[(all_[:, 0] > front - 1.0) & (all_[:, 0] < x_far + 14.0) & (all_[:, 1] > y_left + 0.3) & (all_[:, 1] < y_left + 2.6)]
                    close = x_min - front < 7.5
                    # (the teacher knows where the other cars are: one standing in the lane is a queue, never a block to go
                    # round; and the oncoming lane must have no car from 12 m behind to 60 m past the thing, moving or not)
                    # and never while it waits at a red light, nor for something in an intersection (what stands there is
                    # mostly passing: a car turning, people crossing)
                    car_ahead = oncoming = False
                    if traffic is not None:
                        for c_ in traffic.cars:
                            rel = Rb_.T @ (np.array([c_["x"], c_["y"], pb_[2]]) - pb_)
                            if abs(rel[0] - x_min - 2.2) < 3.5 and abs(rel[1]) < 2.2:
                                car_ahead = True
                        oncoming = _oncoming(traffic, x, y, hd, x_far + 20.0)
                    junction = any((roads.nodes[i_][0] - wpos[0]) ** 2 + (roads.nodes[i_][1] - wpos[1]) ** 2 < 18.0 ** 2 for i_ in big) \
                        and car.t - block_since < 12.0               # (one that stays there 12 s is not passing: go round it)
                    at_red = light_note in ("red", "yellow")
                    free = len(side) < 3 and not car_ahead and not oncoming and not junction and not at_red
                    why_wait = ("a car standing in the lane" if car_ahead else "at a red light" if at_red else "it is in the intersection, maybe passing" if junction
                                else "a car coming the other way" if oncoming else "the other lane is not free beside it")
                    tried_back = backed_for is not None and math.hypot(backed_for[0] - wpos[0], backed_for[1] - wpos[1]) < 2.0
                    if need <= 4.4 and free and close and not tried_back and reversing is None:
                        # too close to steer round it: back up a few metres first, as a driver would
                        reversing = {"x": x, "y": y, "t": car.t}
                        backed_for = (float(wpos[0]), float(wpos[1]))
                        ctx.log("t %.0f s at (%.1f, %.1f): the lane is blocked %.1f m ahead, too close to go round: backing up first." % (car.t, x, y, x_min - front))
                        send(car.t, "event", {"text": "backing up to go round something in the lane", "kind": "reverse"})
                    elif need <= 4.4 and free and reversing is None:
                        s_o, s_f = s_car + x_min, s_car + x_far
                        s0 = max(s_car + 0.5, s_o - 18.0)
                        s_full = max(s0 + 4.0, s_o - 1.0)
                        bypass_undo = {"pts": trip.pts, "s_o": s_o}
                        newpts = _bypass_route(route, s0, s_full, s_f + 1.5, s_f + 13.0, need)
                        trip.pts = newpts; trip.route = Route(newpts); route = trip.route
                        route.last = int(((route.xy[:-1] - np.array([x, y])) ** 2).sum(1).argmin())
                        s_car = route.nearest(x, y)
                        bypass_end = s_f + 13.0
                        trip.L = float(route.s[-1])
                        stats["obstacles_passed"] = stats.get("obstacles_passed", 0) + 1
                        ev = "something in the lane %.0f m ahead (%.1f m long): going round it, %.1f m to the left" % (x_min - front, x_far - x_min + 0.3, need)
                        ctx.log("t %.0f s at (%.1f, %.1f): %s" % (car.t, x, y, ev))
                        send(car.t, "event", {"text": ev, "kind": "bypass"})
                        send(car.t, "site", site_msg()); last_site = car.t
                        seen_block = None
                    elif car.t - block_since > 15.0 and car.t - wait_logged > 30.0:
                        wait_logged = car.t
                        ctx.log("t %.0f s: the lane is blocked %.0f m ahead (%s): waiting." % (car.t, x_min - front, why_wait))
            else:
                seen_block = None
        # a sidestep under way, not yet past the thing: given up if a car now comes the other way (back into the lane; the
        # car stops behind the thing and looks again)
        if bypass_undo is not None and k % perceive_every == 0:
            if s_car > bypass_undo["s_o"] + 1.0 or s_car > bypass_end:
                bypass_undo = None
            elif traffic is not None and _oncoming(traffic, x, y, hd, bypass_undo["s_o"] - s_car + 8.0):
                trip.pts = bypass_undo["pts"]; trip.route = Route(trip.pts); route = trip.route
                route.last = int(((route.xy[:-1] - np.array([x, y])) ** 2).sum(1).argmin())
                s_car = route.nearest(x, y)
                trip.L = float(route.s[-1])
                bypass_end, bypass_undo, seen_block = -1.0, None, None
                ctx.log("t %.0f s at (%.1f, %.1f): a car is coming the other way: the sidestep is given up, back into the lane." % (car.t, x, y))
                send(car.t, "event", {"text": "sidestep given up: a car is coming the other way", "kind": "bypass"})
                send(car.t, "site", site_msg()); last_site = car.t
        # ---- the traffic light ahead: a stop line not to pass on red (or on yellow when it can stop)
        light_note, virt = "", None
        # (a stop counts as passed only once the car has gone over it on green, or on a yellow it could not stop for: one
        # that crept a little past its line on red still waits there, it does not forget the light)
        passed = trip.__dict__.setdefault("passed", set())
        nxt = next((st for i_, st in enumerate(trip.stops) if i_ not in passed and st["s"] - front > s_car - 6.0), None)
        if nxt is not None:
            gap = nxt["s"] - s_car - front
            stt = signals.state(nxt["node"], car.t)
            if stt is not None and gap < 90.0:
                col = stt[nxt["dir"]]
                light_note = col
                # over the painted line on red: a red light run (counted, for the student's scorecard)
                i_n = trip.stops.index(nxt)
                g_prev = trip.__dict__.setdefault("gap_prev", {}).get(i_n)
                if g_prev is not None and g_prev >= -1.5 and gap < -1.5 and col == "red":
                    stats["red_lights_run"] = stats.get("red_lights_run", 0) + 1
                    ctx.log("t %.0f s: over the stop line on red at (%.1f, %.1f)." % (car.t, x, y))
                    send(car.t, "event", {"text": "over the stop line on red", "kind": "red_light"})
                trip.gap_prev[i_n] = gap
                stop = col == "red"
                if col == "yellow":
                    if nxt["node"] not in yellow_choice:
                        can = gap > v_est * 0.8 + v_est * v_est / (2 * 2.5)
                        yellow_choice[nxt["node"]] = "stop" if can else "go"
                        if not can:
                            stats["yellow_lights_driven_through"] += 1
                    stop = yellow_choice[nxt["node"]] == "stop"
                elif col == "green":
                    yellow_choice.pop(nxt["node"], None)
                if stop:
                    virt = max(gap, 0.0) + stop_gap
                elif gap < 0.0:
                    passed.add(trip.stops.index(nxt))
            elif gap < 0.0:
                passed.add(trip.stops.index(nxt))
        # a sidestep planned round a fixed thing in the lane (a road plate, a barrier) takes the other lane for a moment:
        # while a car comes the other way the robotaxi waits before the sidestep starts, as at a red light
        zone_hold = False
        if traffic is not None:
            for zn in getattr(trip, "zones", []):
                gap_z = zn[0] - s_car - front
                za = zn[2] if len(zn) > 2 else zn[0] + 16.0
                need_z = zn[3] if len(zn) > 3 else 3.0
                if -3.0 < gap_z < 35.0 and (_oncoming(traffic, x, y, hd, za - s_car + 10.0) or
                                            _in_corridor(traffic, x, y, hd, gap_z + front - 2.0, zn[1] - s_car + 3.0, need_z)):
                    vz = max(gap_z, 0.0) + stop_gap
                    if virt is None or vz < virt:
                        virt, zone_hold = vz, True
                    break
        # a left turn yields to the cars coming the other way: the robotaxi waits at the stop line while a car faces it in
        # the oncoming lanes within reach (a car waiting at its own light counts: it gets the same green)
        left_hold = False
        if traffic is not None:
            lt = next((m_ for m_ in trip.turns if m_["s"] > s_car - 2.0), None)
            if lt is not None and lt["turn"] == "left":
                st_ = next((st for st in trip.stops if st["node"] == lt["node"]), None)
                gap_l = (st_["s"] - s_car - front) if st_ is not None else (lt["s"] - 14.0 - s_car - front)
                if -1.5 < gap_l < 40.0:
                    nxy = roads.nodes[lt["node"]]
                    to_node = (nxy[0] - x) * math.cos(hd) + (nxy[1] - y) * math.sin(hd)
                    if _oncoming(traffic, x, y, hd, to_node + 14.0, horizon=6.0):
                        vl_ = max(gap_l, 0.0) + stop_gap
                        if virt is None or vl_ < virt:
                            virt, left_hold = vl_, True
        obs_lidar = D.obs
        if virt is not None and (D.obs is None or virt < D.obs):
            D.obs = virt
        o = D.step(car.t, pose, v_est, _Ahead(route, 0.8 * v_est + 2.0))
        o["steer"] = _track_steer(route, x, y, hd, v_est)
        if virt is not None and D.obs == virt:
            o["mode"] = ("waiting: a car is coming the other way" if zone_hold else
                         "yielding before the left turn" if left_hold else
                         "waiting at the red light" if v_est < 0.3 else "stopping for the light")
        elif o["mode"] == "drive" and light_note == "green" and nxt is not None and nxt["s"] - s_car < 40:
            o["mode"] = "drive · green light"
        D.obs = obs_lidar
        # ---- at the destination: stop, the passenger gets out, then the next ride
        if arrived_at is None and s_car > trip.L - 3.0 and v_est < 0.2:
            arrived_at = car.t
            stats["rides_finished"] += 1
            if not pax["on"]:
                pax["n"] += 1
            ctx.log("t %.0f s: arrived on %s (ride %d, %.0f m driven so far): %s passenger %d, the rear right door opens."
                    % (car.t, trip.dest_name, trips, odo, "drops off" if pax["on"] else "picks up", pax["n"]))
        if arrived_at is not None:
            ta = car.t - arrived_at
            pax["door"] = door_frac(ta)
            o = dict(o, drive=0.0, brake=0.5, steer=o["steer"], target_speed=0.0,
                     mode="arrived · %s passenger %d" % ("dropping off" if pax["on"] else "picking up", pax["n"]))
            if ta > DROP_S and not pax["swapped"]:
                pax["on"], pax["swapped"] = not pax["on"], True
            if ta > DROP_S and goal_req is None:
                goal_req = -1
        else:
            pax["door"], pax["swapped"] = 0.0, False
        if car.t < swerve_until:                         # the swerve test: a steer to the right on top of the driver's
            o = dict(o, steer=o["steer"] - 0.16, mode="swerve test: toward the kerb")
        if reversing is not None:                        # backing up before going round something in the lane
            moved = math.hypot(x - reversing["x"], y - reversing["y"])
            if moved > 5.0 or car.t - reversing["t"] > 9.0 or (car.t - reversing["t"] > 3.0 and moved < 0.2):
                # backed up, or the car does not back up: go round from here at once (the thing has been seen standing still)
                reversing = None; seen_block = None; block_since = car.t - 10.0
                o = dict(o, drive=0.0, brake=1.0)
            else:
                o = dict(o, drive=-0.22, brake=0.0, steer=0.0, mode="backing up to go round an obstacle")
        # rolling backwards (after backing up, or down a slope): the driver knows only the speed, not its sign, and its
        # "regeneration" (a negative drive command) would push the car further back, faster and faster; so: brakes.
        # While backing up on purpose, no faster than walking pace.
        v_fw = float((car.R_body().T @ np.asarray(d.qvel[0:3], float))[0])
        if reversing is None and v_fw < -0.3:
            o = dict(o, drive=0.0, brake=1.0)
        elif reversing is not None and v_fw < -1.6:
            o = dict(o, drive=0.0, brake=0.3)
        if car.t < hard_until:                           # the emergency stop test: full brakes, no drive
            o = dict(o, drive=0.0, brake=1.0, mode="emergency stop (test)")
        do_pert = rec is not None and stud is None and str(P.get("rec_perturb", "true")).lower() != "false"
        if do_pert and car.t >= pert["next"] and car.t >= pert["until"] and v_est > 2.0 and arrived_at is None and car.t - last_reset_t > 5.0:
            late = o["brake"] > 0.1 and pert_rng.random() < 0.35
            dur = 0.6 if late else float(pert_rng.uniform(0.5, 1.4))
            pert.update(kind="late brake" if late else "steer", until=car.t + dur, after=car.t + dur + 2.5,
                        val=float(pert_rng.choice([-1.0, 1.0]) * pert_rng.uniform(0.05, 0.14)), next=car.t + float(pert_rng.uniform(5.0, 11.0)))
            pert["n"] += 1
        c_hold = (reversing is not None or car.t < hard_until or car.t < swerve_until or v_fw < -0.3 or
                  (v_est < 0.5 and float(o["brake"]) >= 0.3) or "emergency" in o["mode"])
        o, a_t = comfy(o, a_cmf, v_est, c_hold)
        a_next = a_t
        obs_still = obs_still + car.dt if ("obstacle" in o["mode"] and v_est < 0.3) else 0.0
        # (not recorded: the first seconds after the car was put back on the route, and a long wait before something in
        # the lane, which teaches nothing but to stand still)
        if rec is not None and k % rec_every == 0 and car.t - last_reset_t > 3.0 and obs_still < 6.0:
            try:
                cpos, cR = cam_model_frame(d, yaw_off)
                fr = rig.frames(cpos, cR, car.t, traffic, signals, roads)
                pts = pl_rec
                if traffic is not None:
                    tp_ = traffic.points(car.R_body(), d.xpos[car.cid].copy(), car.ground_at(x, y))
                    if tp_ is not None and len(tp_):
                        pts = tp_ if pts is None or not len(pts) else np.vstack([pts, tp_])
                vb = car.R_body().T @ np.asarray(d.qvel[0:3], float)
                acc = (vb - v_prev_rec) / (rec_every * car.dt) if v_prev_rec is not None else np.zeros(3)
                v_prev_rec = vb
                st_ang = 0.5 * (float(d.qpos[car.qadr["steer_fl"]]) + float(d.qpos[car.qadr["steer_fr"]]))
                nt = next((m_ for m_ in trip.turns if m_["s"] > s_car), None)
                left_m = max(0.0, trip.L - s_car)
                nav = [REC_TURN.get(nt["turn"], 0) if nt is not None else 3, (nt["s"] - s_car) if nt is not None else left_m, left_m, cur_lim[0]]
                ego = [float(v_est), float(d.qvel[5]), float(acc[0]), float(acc[1]), st_ang]
                act = [float(o["drive"]), float(o["brake"]), float(o["steer"]), float(o.get("target_speed") or 0.0)]
                rx_, ry_, rh_, _ = route.at(s_car)                # where it is in its lane (a label only, never an input)
                lat_ = -(x - rx_) * math.sin(rh_) + (y - ry_) * math.cos(rh_)
                herr_ = (hd - rh_ + math.pi) % (2 * math.pi) - math.pi
                aux = [REC_LIGHT.get(light_note, 0), float(virt) if virt is not None else -1.0,
                       float(o["obstacle_m"]) if o.get("obstacle_m") is not None else -1.0, float(lat_), float(herr_)]
                # (a recovery: after a push, or, with the student at the wheel, wherever it has put the car off its line)
                off_line = stud is not None and (abs(lat_) > 0.5 or abs(herr_) > 0.15)
                flags = [int(car.t - last_car_hit < rec_every * car.dt + 1e-6), int(bool(on_kerb)), int(car.t < pert["after"] or off_line)]
                rec.add(car.t, fr, weather_lidar(pts, WEATHER[wx_mode], wx_rng), radar if k % perceive_every == 0 else None, ego, nav, act, aux, [x, y, hd], flags,
                        route=gps_route(route, s_car, x, y, hd, car.t))
                if car.t - last_cam >= max(2.0, pic_every):  # what is being recorded, live, every 2 s (10 s at live speed 0)
                    last_cam = car.t
                    lab = ("t %.0f s   %.0f km/h   next: %s in %.0f m   light: %s   teacher: steer %+.1f deg, drive %.2f, brake %.2f, target %.0f km/h   (%d samples)"
                           % (car.t, v_est * 3.6, ["straight", "left", "right", "arrive"][int(nav[0]) % 4], nav[1], light_note or "-",
                              math.degrees(o["steer"]), o["drive"], o["brake"], (o.get("target_speed") or 0.0) * 3.6, rec.total + len(rec.rows)))
                    cam_live(ctx, CamRig.sheet(fr, lab), "record · seed %d · t %.0f s" % (seed, car.t), car.t)
            except Exception as e:
                import traceback
                ctx.log("Record stopped: %s\n%s" % (e, traceback.format_exc()[-1500:]))
                rec = None
        if stud is not None:
            if k % stud_every == 0:
                try:
                    t_s = time.time()
                    fr_s, pts_s, ego_s, nav_s = sense_now()
                    cams_s = np.stack([fr_s[n_] for n_ in stud_names]).transpose(0, 3, 1, 2)[None]
                    bev_s = stud_bev.bev(pts_s, (x, y, hd), car.t)
                    bev_s = bev_s[:int(stud_bev_ch[0])]   # a student trained with fewer channels (before paint, motion)
                    args_s = [_torch.as_tensor(cams_s, device=sdev), _torch.as_tensor(bev_s[None], device=sdev),
                              _torch.tensor([ego_s], dtype=_torch.float32, device=sdev), _torch.tensor([nav_s], dtype=_torch.float32, device=sdev)]
                    if stud_route:                         # a student that reads the navigation's route ahead
                        args_s.append(_torch.as_tensor(route_now[0][None], device=sdev))
                    with _torch.no_grad():
                        outs_s = stud(*args_s)
                    a_s = outs_s[0] if isinstance(outs_s, (tuple, list)) else outs_s
                    stud_hold = a_s[0].float().cpu().numpy()
                    if isinstance(outs_s, (tuple, list)) and len(outs_s) >= 3 and car.t - last_pv >= pic_every:
                        last_pv = car.t                    # what the student makes of the world, live, every second
                        try:
                            lp = _torch.softmax(outs_s[1][0].float(), 0).cpu().numpy(); dz = outs_s[2][0].float().cpu().numpy()
                            tch = [float(o["steer"]), float(o["drive"]), float(o["brake"]), float(o.get("target_speed") or 0.0)]
                            pg_ = student_view(bev_s, stud_hold, lp, dz, tch, REC_LIGHT.get(light_note, 0),
                                               float(virt) if virt is not None else -1.0,
                                               float(o["obstacle_m"]) if o.get("obstacle_m") is not None else -1.0,
                                               v_est, nav_s, "seed %d · t %.0f s · %s" % (seed, car.t, wx_mode))
                            ctx.telemetry("perception", {"image": cam_live_picture(pg_), "label": "what the student perceives · t %.0f s" % car.t, "t": round(car.t, 1)})
                            ctx.telemetry("score", {"t": round(car.t, 1), "km": round(odo / 1000.0, 3), "car_hits": stats.get("car_hits", 0),
                                                    "red_lights_run": stats.get("red_lights_run", 0), "kerb_touches": stud_stats.get("kerbs", 0),
                                                    "takeovers": stud_stats.get("takeovers", 0),
                                                    "steer_diff_deg": round(abs(math.degrees(float(stud_hold[0]) - float(o["steer"]))), 2),
                                                    "kmh": round(v_est * 3.6, 1), "teacher_target_kmh": round(tch[3] * 3.6, 1),
                                                    "student_target_kmh": round(float(stud_hold[3]) * 3.6, 1),
                                                    "accel_long": round(cf["win_long"], 2), "accel_lat": round(cf["win_lat"], 2),
                                                    "hard_braking_s": round(cstat["s_brake_over_2"], 1), "surges": cstat["surges"]})
                            cf["win_long"] = cf["win_lat"] = 0.0
                        except Exception as e_:
                            if "pv" not in why_logged:
                                why_logged.add("pv"); ctx.log("Student view not sent: %s" % e_)
                    if car.t - last_lv >= pic_every:       # what the student sees and does, live, every second (10 s at live speed 0)
                        last_lv = car.t
                        lab = ("t %.0f s   %.0f km/h   next: %s in %.0f m\nstudent: steer %+.1f deg, drive %.2f, brake %.2f, target %.0f km/h\nteacher would: steer %+.1f deg, drive %.2f, brake %.2f"
                               % (car.t, v_est * 3.6, ["straight", "left", "right", "arrive"][int(nav_s[0]) % 4], nav_s[1],
                                  math.degrees(float(stud_hold[0])), float(stud_hold[1]), float(stud_hold[2]), float(stud_hold[3]) * 3.6,
                                  math.degrees(o["steer"]), o["drive"], o["brake"]))
                        cam_live(ctx, CamRig.sheet(fr_s, lab), "the student drives · seed %d · t %.0f s" % (seed, car.t), car.t)
                    stud_stats["decisions"] += 1
                    stud_stats["steer_diff_deg"] += abs(math.degrees(float(stud_hold[0]) - float(o["steer"])))
                    stud_stats["ms"] += (time.time() - t_s) * 1000.0
                except Exception as e:
                    import traceback
                    ctx.log("Student stopped: %s\n%s" % (e, traceback.format_exc()[-1500:]))
                    stud, stud_hold = None, None
            if stud_hold is not None and takeover_on and car.t >= take_until and car.t - last_reset_t > 3.0 and arrived_at is None and v_est > 1.0:
                rx_t, ry_t, rh_t, _ = route.at(s_car)
                lat_t = -(x - rx_t) * math.sin(rh_t) + (y - ry_t) * math.cos(rh_t)
                herr_t = (hd - rh_t + math.pi) % (2 * math.pi) - math.pi
                obs_t = o.get("obstacle_m")
                no_brake = (obs_t is not None and float(obs_t) < 20.0 and float(o["brake"]) > 0.4 and float(stud_hold[2]) < 0.15)
                bend = abs((route.at(s_car + 12.0)[2] - route.at(max(0.0, s_car - 6.0))[2] + math.pi) % (2 * math.pi) - math.pi)
                if abs(lat_t) > take_lat or (abs(herr_t) > take_head and bend < 0.2) or no_brake:
                    take_until = car.t + take_s
                    stud_stats["takeovers"] += 1
                    if no_brake:
                        stud_stats["brake_takeovers"] = stud_stats.get("brake_takeovers", 0) + 1
                        ctx.log("t %.0f s: the teacher takes the wheel: the student does not brake for something %.0f m ahead, at %.0f km/h, at (%.1f, %.1f)."
                                % (car.t, float(obs_t), v_est * 3.6, x, y))
                    else:
                        ctx.log("t %.0f s: the teacher takes the wheel (%.1f m off its lane, heading %.0f deg off) at (%.1f, %.1f)."
                                % (car.t, lat_t, math.degrees(herr_t), x, y))
            if stud_hold is not None and car.t < take_until:
                stud_stats["teacher_s"] += car.dt
                o = dict(o, mode="the teacher has the wheel (takeover)")
            elif stud_hold is not None:
                o = dict(o, steer=float(stud_hold[0]), drive=float(stud_hold[1]), brake=float(stud_hold[2]),
                         target_speed=float(stud_hold[3]), mode="the student drives")
                s_hold = (car.t < hard_until or v_fw < -0.3 or (v_est < 0.5 and float(o["brake"]) >= 0.3))
                o, a_next = comfy(o, a_cmf, v_est, s_hold)
        a_cmf = a_next
        if k % 5 == 0:
            cur_lim[0] = limit_here(x, y)
        # the safety guard (the student only): an emergency brake from the car's own lidar, as under any learned driver.
        # The corridor ahead follows the arc the wheels are steering on (the car's width and 0.3 m each side); from the
        # nearest return in it, the deceleration needed to stop 3 m short: from 1.2 m/s2 on it brakes, early and gently
        # (as a driver lifting off and braking ahead of time), harder only as the gap closes fast; standing close behind
        # something it holds the car (no creeping into it)
        # (off: the student must learn to keep its distance itself, not be held back by a guard; kept for experiments)
        if GUARD_ON and stud_hold is not None and car.t >= take_until and guard_pts is not None and len(guard_pts) and reversing is None:
            G = guard_pts
            kap = math.tan(float(o["steer"])) / 3.0
            gx, gy = G[:, 0], G[:, 1]
            inn = (gx > front) & (gx < front + 45.0) & (np.abs(gy - 0.5 * kap * gx * gx) < 1.25)
            if inn.sum() >= 3:
                xs_ = np.sort(gx[inn])
                dist_g = float(xs_[min(2, len(xs_) - 1)]) - front          # (the third nearest: a lone spurious return is not a car)
                a_req = v_est * v_est / (2.0 * max(dist_g - 3.0, 0.4))
                if a_req > 1.2 or (dist_g < 4.0 and v_est < 1.0):
                    br_ = 0.35 if v_est < 0.5 else min(1.0, a_req / 9.0 + 0.05)
                    if float(o["brake"]) < br_ or float(o["drive"]) > 0.0:
                        o = dict(o, drive=min(0.0, float(o["drive"])), brake=max(float(o["brake"]), br_),
                                 mode="safety guard: braking for something %.0f m ahead" % dist_g)
                        guard["s"] += car.dt
                        if not guard["on"]:
                            guard["on"] = True; guard["events"] += 1
                            if a_req > 5.0:
                                guard["hard"] += 1
                    continue_guard = True
                else:
                    guard["on"] = False
            else:
                guard["on"] = False
        # the lane audit: is the car on the wrong side of the street (its middle left of the street's centre line, away
        # from intersections, not while going round something, not stopped)? and over the limit?
        if k % 5 == 0 and arrived_at is None and reversing is None:
            dt5 = 5 * car.dt
            if v_est > cur_lim[0] + 0.15:
                laud["over_s"] += dt5
            laud["vmax"] = max(laud["vmax"], v_est)
            side_ = _street_side(seg_arr, x, y, hd)
            bypassing = s_car < bypass_end or any(zn[0] - 5.0 < s_car < zn[1] + 5.0 for zn in getattr(trip, "zones", []))
            if side_ is not None and v_est > 1.0 and not bypassing:
                laud["checked_s"] += dt5
                if side_ > 0.25:
                    laud["wrong_s"] += dt5
                    if not laud["in"]:
                        laud["in"] = True; laud["events"] += 1
                        if laud["events"] <= 12:
                            ctx.log("t %.0f s: on the wrong side of the street at (%.1f, %.1f), %.1f m left of the centre line (%s)."
                                    % (car.t, x, y, side_, "the student drives" if (stud_hold is not None and car.t >= take_until) else "the teacher drives"))
                else:
                    laud["in"] = False
        o_ap = o
        if do_pert and car.t < pert["until"]:            # the push: applied to the car, not recorded as the teacher's command
            if pert["kind"] == "steer":
                o_ap = dict(o, steer=max(-0.62, min(0.62, float(o["steer"]) + pert["val"])))
            elif o["brake"] > 0.05:
                o_ap = dict(o, brake=0.0, drive=max(float(o["drive"]), 0.05))
        s = car.step(o_ap["drive"], o_ap["brake"], o_ap["steer"])
        v_fw2 = float((car.R_body().T @ np.asarray(d.qvel[0:3], float))[0])
        if cf["v_prev"] is not None and car.t - last_reset_t > 1.0:
            al = cf["a_long"] + (car.dt / 0.3) * ((v_fw2 - cf["v_prev"]) / car.dt - cf["a_long"])
            at_ = cf["a_lat"] + (car.dt / 0.3) * (v_fw2 * float(d.qvel[5]) - cf["a_lat"])
            cf["jerk"] = cf["jerk"] + (car.dt / 0.3) * ((al - cf["a_long"]) / car.dt - cf["jerk"])
            cf["a_long"], cf["a_lat"] = al, at_
            if abs(al) > abs(cf["win_long"]):
                cf["win_long"] = al
            if abs(at_) > abs(cf["win_lat"]):
                cf["win_lat"] = at_
            if v_fw2 > 1.0:
                cstat["s_moving"] += car.dt
                cstat["s_brake_over_2"] += car.dt if al < -2.0 else 0.0
                cstat["s_brake_over_3"] += car.dt if al < -3.0 else 0.0
                cstat["s_accel_over_2"] += car.dt if al > 2.0 else 0.0
                cstat["s_lat_over_2"] += car.dt if abs(at_) > 2.0 else 0.0
                cstat["s_jerk_over_2"] += car.dt if abs(cf["jerk"]) > 2.0 else 0.0
                cstat["peak_brake"] = max(cstat["peak_brake"], -al)
                cstat["peak_accel"] = max(cstat["peak_accel"], al)
                cstat["peak_lat"] = max(cstat["peak_lat"], abs(at_))
                sg = 1 if al > 0.8 else (-1 if al < -0.8 else 0)
                if sg:                                   # a surge: speeding up then braking (or back) within 3 s
                    if cf["last_sign"] == -sg and car.t - cf["last_sign_t"] <= 3.0:
                        cstat["surges"] += 1
                        cf["last_sign"] = 0
                    elif cf["last_sign"] != sg:
                        cf["last_sign"], cf["last_sign_t"] = sg, car.t
                    else:
                        cf["last_sign_t"] = car.t
        cf["v_prev"] = v_fw2
        # the tyres' slip, for their squeal: each wheel's rolling speed against the car's speed over the ground along it,
        # and the car's sideways slide; 0 while the tyres grip, toward 1 when they skid
        if k % 5 == 0:
            vb = car.R_body().T @ np.asarray(d.qvel[0:3], float)
            vf, vl = abs(float(vb[0])), abs(float(vb[1]))
            sl = 0.0
            if vf > 1.5:
                for ia in car.wadr:
                    sl = max(sl, abs(abs(float(d.qvel[ia])) * 0.365 - vf) / vf)
            beta = vl / max(vf, 1.5)
            skid = max(0.0, min(1.0, max((sl - 0.10) / 0.25, (beta - 0.06) / 0.12)))
        k += 1
        # ---- what the car touches: kerbs under the tyres, the body against the city
        if k % 5 == 0:
            tyres, body = car.contacts()
            g0 = car.ground_at(float(d.qpos[0]), float(d.qpos[1]))
            up = {w for w, z in tyres.items() if z > 0.07}
            if stud is not None and up - on_kerb and not on_kerb:
                stud_stats["kerbs"] += 1
            for w in up - on_kerb:
                ev = "%s wheel up the kerb at %.0f km/h" % ({"fl": "front left", "fr": "front right", "rl": "rear left", "rr": "rear right"}[w], abs(v_est) * 3.6)
                events.append((car.t, ev)); send(car.t, "event", {"text": ev, "kind": "kerb_up", "v": round(abs(v_est), 2)})
            for w in on_kerb - up:
                ev = "%s wheel back down at %.0f km/h" % ({"fl": "front left", "fr": "front right", "rl": "rear left", "rr": "rear right"}[w], abs(v_est) * 3.6)
                events.append((car.t, ev)); send(car.t, "event", {"text": ev, "kind": "kerb_down", "v": round(abs(v_est), 2)})
            on_kerb = up
            # a hit is the moment the body strikes something: not again while it stays pressed against it (a car stuck
            # against a post would otherwise "hit" it every second and a half); a new hit needs 0.6 s free of contact first
            # another car: its own strike, with its own sound (metal on metal), whoever drove into whom: the other car
            # moving into a robotaxi standing still counts as much as the robotaxi moving into it
            carb = [b_ for b_ in body if b_[4]]
            body = [b_ for b_ in body if not b_[4]]
            Fc = max(b_[3] for b_ in carb) if carb else 0.0
            fresh_c = car.t - last_car_touch > 0.6
            if Fc > 150:
                last_car_touch = car.t
            if carb and fresh_c and Fc > 250 and car.t - last_car_hit > 1.0:
                last_car_hit = car.t
                stats["car_hits"] = stats.get("car_hits", 0) + 1
                bx, by, bz, _, _ = max(carb, key=lambda b_: b_[3])
                ev = "the robotaxi and another car collided at (%.1f, %.1f): %.1f kN at %.0f km/h" % (bx, by, Fc / 1000, abs(v_est) * 3.6)
                events.append((car.t, ev)); send(car.t, "event", {"text": ev, "kind": "car_hit", "kn": round(Fc / 1000, 1), "v": round(abs(v_est), 2)})
                ctx.log("t %.0f s: %s" % (car.t, ev))
            F_ = max(b_[3] for b_ in body) if body else 0.0
            fresh = car.t - last_touch_t > 0.6
            if F_ > 200:
                last_touch_t = car.t
            if body and fresh and car.t - last_hit_t > 1.5:
                if F_ > 600:
                    last_hit_t = car.t
                    bx, by, bz, _, _ = max(body, key=lambda b_: b_[3])
                    ev = "the body hit the city at (%.1f, %.1f), %.1f m up: %.0f kN at %.0f km/h" % (bx, by, bz, F_ / 1000, abs(v_est) * 3.6)
                    events.append((car.t, ev)); send(car.t, "event", {"text": ev, "kind": "hit", "kn": round(F_ / 1000, 1), "v": round(abs(v_est), 2)})
                    ctx.log("t %.0f s: %s" % (car.t, ev))
        xn, yn = float(d.qpos[0]), float(d.qpos[1])
        odo += math.hypot(xn - xy_prev[0], yn - xy_prev[1]); xy_prev = (xn, yn)
        if obs_lidar is not None:
            min_obs = min(min_obs, obs_lidar)
        if v_est < 0.2 and "light" in o["mode"]:
            if was_stopped_at != (nxt["node"] if nxt else None):
                stats["stops_at_red_lights"] += 1
                was_stopped_at = nxt["node"] if nxt else None
        if "obstacle" in o["mode"] and v_est < 0.3 and obs_lidar is not None:
            key = (round(xn / 5), round(yn / 5))
            if key not in why_logged:
                why_logged.add(key)
                stats["lidar_stops"] += 1
                Rb = car.R_body(); pb = d.xpos[car.cid].copy()
                pl2, rad2 = car.perception()
                near = []
                if pl2 is not None and len(pl2):
                    sel_ = pl2[(pl2[:, 0] > front) & (pl2[:, 0] < front + 12) & (np.abs(pl2[:, 1]) < 3.0) & (pl2[:, 2] > 0.3) & (pl2[:, 2] < 2.5)]
                    for p_ in sel_[np.argsort(sel_[:, 0])][:4]:
                        w_ = Rb @ p_ + pb
                        near.append("lidar (%.1f, %.1f, %.1f)" % (w_[0], w_[1], p_[2]))
                for (rx, ry, rr) in rad2:
                    if front < rx < front + 12 and abs(ry) < 3.0:
                        w_ = Rb @ np.array([rx, ry, 0.0]) + pb
                        near.append("radar (%.1f, %.1f)" % (w_[0], w_[1]))
                ctx.log("Stopped for an obstacle %.1f m ahead at (%.1f, %.1f), t %.0f s: %s" % (obs_lidar, xn, yn, car.t, "; ".join(near[:8]) or "nothing near: an earlier sighting held"))
        b = car.battery.read()
        pw = float(b["power_w"][0])
        # the pack's temperature: 2.5 % of the power through it is heat (cell resistance), its liquid loop holds it near
        # 25 C (or the air, if warmer) through about 60 W/K; 450 kg of cells at about 1 kJ/kg K (assumed, a lumped model)
        tb += (0.025 * abs(pw) - 60.0 * (tb - max(25.0 if tb > 30 else outside_c + 6.0, outside_c))) * car.dt / 4.5e5
        tf = float(car.drive[0].read()["winding_c"][0]); tr_ = float(car.drive[1].read()["winding_c"][0])
        E = float(b["energy_wh_used"][0])
        soc = float(b["soc"][0])
        if k % 5 == 0:
            la, lo = latlon(xn, yn)
            fcsv.write(",".join(str(v) for v in [round(car.t, 2), trips, round(xn, 2), round(yn, 2), round(la, 7), round(lo, 7), round(math.degrees(hd), 1),
                                                  round(s["speed"] * 3.6, 1), round(o["target_speed"] * 3.6, 1), round(o["drive"], 3), round(o["brake"], 3),
                                                  round(math.degrees(o["steer"]), 2), round(obs_lidar, 1) if obs_lidar is not None else -1, light_note or "-",
                                                  round(pw / 1000, 2), round(soc * 100, 3), round(tf, 1), round(tr_, 1), round(tb, 1), round(odo, 1),
                                                  round(cf["a_long"], 2), round(cf["a_lat"], 2), o["mode"]]) + "\n")
            if k % 500 == 0:
                fcsv.flush()
        # ---- live
        if live > 0 and car.t - last_tel >= 0.1 - 1e-6:
            last_tel = car.t
            w_, x_, y_, z_ = _quat_mul(tuple(float(v) for v in d.qpos[3:7]), (math.cos(yaw_off / 2), 0.0, 0.0, math.sin(yaw_off / 2)))
            parts = {}
            for wn in WHEELS:
                parts["w_" + wn] = round(math.degrees(float(d.qpos[car.qadr["wheel_" + wn]])), 1)
                parts["s_" + wn] = round(float(d.qpos[car.qadr["susp_" + wn]]), 4)
            la, lo = latlon(xn, yn)
            # the direction lights: on from 45 m before a left or right turn until 12 m past its corner (the car is out of
            # the turn), both (hazard) while stopped for the passenger, right while the swerve test pulls to the kerb
            blink = ""
            for m_ in trip.turns:
                if m_["turn"] in ("left", "right") and m_["s"] - 45.0 < s_car < m_["s"] + 12.0:
                    blink = "l" if m_["turn"] == "left" else "r"
                    break
            if arrived_at is not None:
                blink = "h"
            elif car.t < swerve_until + 0.5:
                blink = "r"
            cons = E / max(odo / 1000, 1e-6) if odo > 1000 else 160.0
            send(car.t, "car", {"pos": [round(xn, 3), round(yn, 3), round(float(d.qpos[2]), 4)], "quat": [round(x_, 5), round(y_, 5), round(z_, 5), round(w_, 5)],
                                **parts, "steer_l": round(math.degrees(float(d.qpos[car.qadr["steer_fl"]])), 2),
                                "steer_r": round(math.degrees(float(d.qpos[car.qadr["steer_fr"]])), 2), "blink": blink, "skid": round(skid, 2),
                                "kmh": round(s["speed"] * 3.6, 1), "limit": round(cur_lim[0] * 3.6), "advised": round(float(route.at(s_car)[3]) * 3.6, 0) if arrived_at is None else 0,
                                "target": round(o["target_speed"] * 3.6, 1), "mode": o["mode"], "light": light_note,
                                "brake": 1 if (o["brake"] > 0.02 or o["drive"] < -0.02) else 0,
                                "door": round(pax["door"], 3), "pax": 1 if pax["on"] else 0,
                                "ride": ("with passenger %d" % pax["n"]) if pax["on"] else ("to pick up passenger %d" % (pax["n"] + (0 if arrived_at is not None else 1))),
                                "gear": "R" if reversing is not None else "P" if (arrived_at is not None and v_est < 0.1) or car.t < 1.5 else "D",
                                "soc": round(soc * 100, 1), "kw": round(pw / 1000, 1), "pp": round(max(-1.0, min(1.0, pw / 150000.0)), 3),
                                "tf": round(tf, 1), "tr": round(tr_, 1), "tb": round(tb, 1), "out_c": outside_c,
                                "lat": round(la, 6), "lon": round(lo, 6), "hd": round((90 - math.degrees(hd)) % 360, 0), "yaw": round(math.degrees(hd), 1),
                                "odo": round(odo, 0), "trip_km": round(odo / 1000, 2), "trip_s": round(car.t, 0),
                                "kmkwh": round(odo / max(E, 1.0), 2) if odo > 200 else None,
                                "range_km": round(soc * 77.4e3 * 0.97 / cons, 0), "odo_total_km": round(3315 + odo / 1000, 0),
                                "left_m": round(max(0.0, trip.L - s_car), 0), "obstacle": round(obs_lidar, 1) if obs_lidar is not None else None,
                                "roll": round(math.degrees(math.atan2(car.R_body()[2, 1], car.R_body()[2, 2])), 2),
                                "pitch": round(math.degrees(-math.asin(max(-1.0, min(1.0, car.R_body()[2, 0])))), 2),
                                "kerb": sorted(on_kerb)})
        if live > 0 and car.t - last_nav >= 0.5 - 1e-6:
            last_nav = car.t
            nm = next((m for m in trip.turns if m["s"] > s_car + 2.0 and m["turn"] not in ("straight",)), trip.turns[-1])
            cur_street = "-"
            for kk in range(len(trip.turns)):
                if trip.turns[kk]["s"] > s_car:
                    cur_street = trip.turns[kk - 1]["onto"] if kk > 0 else roads.street_of(trip.seq[0], trip.seq[1])
                    break
            v_avg = 7.0
            left = max(0.0, trip.L - s_car)
            send(car.t, "nav", {"turn": nm["turn"], "dist": round(max(0.0, nm["s"] - s_car), 0), "onto": nm["onto"], "street": cur_street,
                                "left_m": round(left, 0), "eta_s": round(left / v_avg, 0), "dest": trip.dest_name, "trip": trips,
                                "arrived": arrived_at is not None, "ride": "dropoff" if pax["on"] else "pickup", "passenger": pax["n"]})
        if live > 0 and car.t - last_light >= 0.5 - 1e-6:
            last_light = car.t
            send(car.t, "lights", {"s": light_codes(car.t)})
        if live > 0 and car.t - last_site >= 20.0:
            last_site = car.t
            send(car.t, "site", site_msg())
        if live > 0 and show_lidar and car.t - last_lidar >= 2.0 - 1e-6:
            last_lidar = car.t
            Pw = []
            Rb, pb = car.R_body(), d.xpos[car.cid].copy()
            for n, part in car.lidars.items():
                ob = part.read()
                ok = ob["valid"][0].numpy()
                if ok.any():
                    Pv = ob["points"][0].numpy()[ok]
                    rr = car.rays[n]
                    Pw.append((Pv @ rr["R"].T + rr["pos"]) @ Rb.T + pb)
            if Pw:
                Pw = np.vstack(Pw)
                if len(Pw) > 1200:                         # a telemetry item stays under 30 KB (each view keeps its own copy of thousands)
                    Pw = Pw[np.random.default_rng(k).choice(len(Pw), 1200, replace=False)]
                send(car.t, "lidar", {"p": [round(float(v), 1) for v in Pw.ravel()]})
        if car.t - last_rep >= 60.0:
            last_rep = car.t
            try:
                w_ = time.perf_counter() - prof_mark[0]; s_ = max(car.t - prof_mark[1], 1e-6)
                parts_ = sorted(prof.items(), key=lambda kv: -kv[1])
                known_ = sum(v for k_, v in prof.items())
                ctx.log("Pace: %.2f x real time (%.0f s simulated in %.0f s); per simulated second: %s, other %.0f ms"
                        % (s_ / w_, s_, w_, ", ".join("%s %.0f ms" % (k_, 1000 * v / s_) for k_, v in parts_),
                           1000 * max(0.0, w_ - known_) / s_))
                prof.clear(); prof_mark[0], prof_mark[1] = time.perf_counter(), car.t
            except Exception:
                pass
            ctx.write_json("result", "report.json", dict(stats, time_s=round(car.t, 0), driven_m=round(odo, 0), rides=trips,
                                                         energy_used_wh=round(E, 0), wh_per_km=round(E / max(odo / 1000, 1e-6), 1)))
            ctx.progress(min(99, int(100 * car.t / T_END)) if T_END < float("inf") else 50,
                         "%.0f min, %.1f km, %d rides" % (car.t / 60, odo / 1000, trips))
    done[0] = True
    if th is not None:
        th.join(timeout=LEAD + 10)
    fcsv.close()
    E = float(car.battery.read()["energy_wh_used"][0])
    rep = dict(stats, time_s=round(car.t, 1), driven_m=round(odo, 1), rides=trips, energy_used_wh=round(E, 1),
               wh_per_km=round(E / max(odo / 1000, 1e-6), 1), closest_lidar_obstacle_in_path_m=round(min_obs, 1) if min_obs < 1e8 else None,
               city={"triangles": int(len(F)), "intersections": len(roads.nodes), "segments": nseg})
    mins_ = max(cstat["s_moving"] / 60.0, 1e-3)
    rep["comfort"] = {"layer": "on" if comfort_on else "off", "minutes_moving": round(cstat["s_moving"] / 60.0, 1),
                      "hard_braking_s": round(cstat["s_brake_over_2"], 1), "braking_over_3_s": round(cstat["s_brake_over_3"], 1),
                      "accel_over_2_s": round(cstat["s_accel_over_2"], 1), "lateral_over_2_s": round(cstat["s_lat_over_2"], 1),
                      "jerk_over_2_s": round(cstat["s_jerk_over_2"], 1), "peak_braking_mps2": round(cstat["peak_brake"], 2),
                      "peak_accel_mps2": round(cstat["peak_accel"], 2), "peak_lateral_mps2": round(cstat["peak_lat"], 2),
                      "surges_per_min": round(cstat["surges"] / mins_, 2),
                      "hard_braking_s_per_km": round(cstat["s_brake_over_2"] / max(odo / 1000.0, 1e-3), 2)}
    ctx.log("Comfort: %s" % json.dumps(rep["comfort"]))
    rep["lanes"] = {"checked_s": round(laud["checked_s"], 1), "wrong_side_s": round(laud["wrong_s"], 1), "wrong_side_events": laud["events"],
                    "wrong_side_share": round(laud["wrong_s"] / max(laud["checked_s"], 1e-6), 4),
                    "over_limit_s": round(laud["over_s"], 1), "top_speed_kmh": round(laud["vmax"] * 3.6, 1)}
    ctx.log("Lanes and speed: %s" % json.dumps(rep["lanes"]))
    if stud is not None or guard["events"]:
        rep["guard"] = {"brakings": guard["events"], "hard_ones": guard["hard"], "seconds": round(guard["s"], 1)}
        ctx.log("Safety guard: %s" % json.dumps(rep["guard"]))
    if stud_stats["decisions"]:
        n_ = stud_stats["decisions"]
        rep["student"] = {"decisions": n_, "mean_steer_difference_from_teacher_deg": round(stud_stats["steer_diff_deg"] / n_, 2),
                          "ms_per_decision": round(stud_stats["ms"] / n_, 1), "car_hits": stats.get("car_hits", 0),
                          "red_lights_run": stats.get("red_lights_run", 0), "kerb_touches": stud_stats["kerbs"], "driven_m": round(odo, 1),
                          "rides_finished": stats["rides_finished"], "takeovers": stud_stats["takeovers"],
                          "takeovers_for_braking": stud_stats.get("brake_takeovers", 0),
                          "takeovers_per_km": round(stud_stats["takeovers"] / max(odo / 1000.0, 1e-3), 2),
                          "teacher_share_of_time": round(stud_stats["teacher_s"] / max(car.t, 1e-3), 3),
                          "hard_braking_s_per_km": rep["comfort"]["hard_braking_s_per_km"], "surges_per_min": rep["comfort"]["surges_per_min"],
                          "peak_braking_mps2": rep["comfort"]["peak_braking_mps2"], "peak_lateral_mps2": rep["comfort"]["peak_lateral_mps2"]}
        ctx.log("Student: %s" % json.dumps(rep["student"]))
    if rec is not None:
        rec.flush()
        ctx.write_json("result", "dataset.json", rec.meta({"seed": seed, "hour": round(cam_hour, 2), "sample_dt_s": rec_every * car.dt,
                                                             "camera_px": [rig.W, rig.H], "driven_m": round(odo, 1), "time_s": round(car.t, 1),
                                                             "weather": wx_mode, "traffic_cars": traffic.n_drive if traffic is not None else 0,
                                                             "parked_cars": traffic.n_park if traffic is not None else 0}))
        ctx.log("Record: %d samples in %d shards (%.0f MB of camera pictures); the teacher was pushed off its line %d times to show its recoveries." % (rec.total, rec.shards, rec.bytes / 1e6, pert["n"]))
    if cam_ms:
        rep["cameras_ms_per_10"] = round(float(sum(cam_ms) / len(cam_ms)), 1)
        ctx.log("Cameras: %d moments rendered, %.0f ms for the ten cameras on average (first %.0f ms)." % (len(cam_ms), rep["cameras_ms_per_10"], cam_ms[0]))
    ctx.write_json("result", "report.json", rep)
    ctx.log("Drive: %.1f km in %.0f min, %d rides (%d finished), %d stops at red lights, %.0f Wh/km."
            % (odo / 1000, car.t / 60, trips, stats["rides_finished"], stats["stops_at_red_lights"], rep["wh_per_km"]))
    return rep


# ── The cameras: what the robotaxi's ten cameras see, rendered on the worker's GPU (OpenGL, moderngl) ─────────────────
#
# The city pieces (as load_meshes places them), the other cars (their own 3D models, where the traffic puts them) and the
# traffic signals (pole, arm and head over the right lane at each corner, the lit lamp in the colour the light shows), with
# the sun and sky of the hour. Each camera sits where the scene file mounts it on the car, moved with the car's body
# (its pitch and roll too). Only for the cameras: nothing here is told to the driver.
# the weather, as the cameras and the lidars feel it (the same names as the 3D view's Weather control):
#   cloud: the sky's cover (dims the sun); haze: the pictures' haze (1/m; fog closes it to ~90 m); rain: streaks in the
#   pictures; fog: the sky's grey; lidar_keep: the share of returns that come back; lidar_m: how far the lidars still see
#   (rain and fog scatter the laser); clutter: spurious returns close to the car (raindrops), per sweep
WEATHER = {
    "clear":   {"cloud": 0.15, "haze": 0.0012, "rain": 0.0, "fog": 0.0, "lidar_keep": 1.00, "lidar_m": 200.0, "clutter": 0},
    "cloudy":  {"cloud": 0.75, "haze": 0.0020, "rain": 0.0, "fog": 0.0, "lidar_keep": 1.00, "lidar_m": 200.0, "clutter": 0},
    "drizzle": {"cloud": 0.88, "haze": 0.0050, "rain": 0.3, "fog": 0.15, "lidar_keep": 0.93, "lidar_m": 120.0, "clutter": 15},
    "rain":    {"cloud": 0.97, "haze": 0.0080, "rain": 0.85, "fog": 0.0, "lidar_keep": 0.80, "lidar_m": 80.0, "clutter": 60},
    "fog":     {"cloud": 0.92, "haze": 0.0350, "rain": 0.0, "fog": 1.0, "lidar_keep": 0.85, "lidar_m": 45.0, "clutter": 25},
}


def weather_lidar(pts, wx, rng):
    """the lidar points (car frame, x ahead) as the weather lets them through: a share lost, none past what the laser
    still reaches, and spurious returns from raindrops and fog close to the car"""
    import numpy as np
    if pts is None or wx is None or (wx["lidar_keep"] >= 1.0 and wx["clutter"] == 0):
        return pts
    P = np.asarray(pts, np.float32)
    if len(P):
        d = np.hypot(P[:, 0], P[:, 1])
        keep = (rng.random(len(P)) < wx["lidar_keep"]) & (d < wx["lidar_m"] * (0.8 + 0.4 * rng.random(len(P))))
        P = P[keep]
    n = int(wx["clutter"])
    if n:
        a, r = rng.uniform(-math.pi, math.pi, n), rng.uniform(1.5, 9.0, n)
        C = np.c_[r * np.cos(a), r * np.sin(a), rng.uniform(-0.3, 1.8, n)].astype(np.float32)
        P = np.vstack([P, C]) if len(P) else C
    return P


CAM_MOUNTS = {   # position and look in the car model's frame (x left, y back, z up; its front is -y), up, vertical fov (deg)
    "cam narrow": ([0.0, -0.57, 1.6958], [-0.0, -0.9998, -0.02], [0.0, -0.02, 0.9998], 12.7),
    "cam front": ([0.24, -0.57, 1.6952], [-0.0, -0.9996, -0.03], [0.0, -0.03, 0.9996], 27.1),
    "cam wide": ([-0.24, -0.57, 1.6952], [-0.0, -0.9996, -0.03], [0.0, -0.03, 0.9996], 71.6),
    "cam left": ([0.6111, -0.5083, 1.6952], [0.7687, -0.6389, -0.0299], [0.023, -0.0191, 0.9996], 52.8),
    "cam right": ([-0.6111, -0.5083, 1.6952], [-0.7687, -0.6389, -0.0299], [-0.023, -0.0191, 0.9996], 52.8),
    "cam left back": ([0.5888, 0.1708, 1.591], [0.796, 0.597, -0.0995], [0.0796, 0.0597, 0.995], 52.8),
    "cam right back": ([-0.5888, 0.1708, 1.591], [-0.796, 0.597, -0.0995], [-0.0796, 0.0597, 0.995], 52.8),
    "cam rear": ([0.22, 1.0847, 1.676], [0.0, 0.995, -0.0995], [0.0, 0.0995, 0.995], 27.1),
    "bumper L": ([0.3089, -2.404, 0.5941], [0.1476, -0.9841, -0.0984], [0.0, 0.0, 1.0], 114.5),
    "bumper R": ([-0.3089, -2.404, 0.5941], [-0.1476, -0.9841, -0.0984], [0.0, 0.0, 1.0], 114.5),
}
# the other cars' models (the same four the 3D view draws), and the turn that puts each one's nose along its heading:
# the Golf and the Jetta have their nose along glTF -z, the Carnival along -x, the X7 along +z
CAM_CAR_FILES = ["vw_golf_gti", "vw_jetta_gli", "kia_carnival", "bmw_x7"]
CAM_CAR_YAW = [-math.pi / 2, -math.pi / 2, math.pi, math.pi / 2]
# the four signals of an intersection, as the 3D view draws them: corner x, y; head x, y; the way the head faces; its way
CAM_SIG_WAYS = [(8.6, 8.6, 1.85, 8.9, -math.pi / 2, "ns"), (-8.6, -8.6, -1.85, -8.9, math.pi / 2, "ns"),
                (8.6, -8.6, 8.9, -1.85, math.pi, "ew"), (-8.6, 8.6, -8.9, 1.85, 0.0, "ew")]
CAM_LAMP = {"r": ((1.0, 0.16, 0.10), 0.34), "y": ((1.0, 0.70, 0.0), 0.0), "g": ((0.10, 1.0, 0.42), -0.34)}

_CAM_VS = """
#version 330
uniform mat4 uVP; uniform mat4 uM; uniform mat3 uN;
in vec3 aP; in vec3 aN; in vec2 aT;
out vec3 vW; out vec3 vN; out vec2 vT;
void main(){ vec4 w = uM * vec4(aP, 1.0); vW = w.xyz; vN = uN * aN; vT = aT; gl_Position = uVP * w; }
"""
_CAM_FS = """
#version 330
uniform sampler2D uTex; uniform bool uHasTex; uniform vec4 uColor; uniform float uEmit;
uniform vec3 uSun; uniform vec3 uSunC; uniform vec3 uAmb; uniform vec3 uSky; uniform vec3 uEye; uniform float uHaze;
// local lights (street lamps, headlights, tail and brake lights): position, colour x strength with its reach in w, and a
// spot's direction with the cosine of its cone in w (w < -1.5: a light that shines every way)
uniform int uNL; uniform vec3 uLP[48]; uniform vec4 uLC[48]; uniform vec4 uLD[48];
uniform float uWet; uniform float uExpo;
in vec3 vW; in vec3 vN; in vec2 vT;
out vec4 o;
void main(){
  vec4 c = uColor;
  if (uHasTex) c *= texture(uTex, vT);
  if (c.a < 0.5) discard;
  vec3 n = normalize(vN);
  vec3 v = uEye - vW; float dv = length(v); vec3 V = v / max(dv, 1e-4);
  if (dot(n, V) < 0.0) n = -n;                       // single-sided faces seen from either side
  vec3 lin = pow(c.rgb, vec3(2.2));
  float hemi = 0.6 + 0.4 * n.z;
  vec3 light = uAmb * hemi + uSunC * max(dot(n, uSun), 0.0);
  vec3 spec = vec3(0.0);
  float wetS = uWet * smoothstep(0.8, 0.95, n.z);     // the street and the sidewalks, wet: darker and glossy
  for (int i = 0; i < uNL; i++) {
    vec3 d = uLP[i] - vW; float r2 = dot(d, d); float r = sqrt(r2); vec3 L = d / max(r, 1e-4);
    float f = clamp(1.0 - pow(r / uLC[i].w, 4.0), 0.0, 1.0); float att = f * f / (r2 + 1.0);
    float sp = 1.0;
    if (uLD[i].w > -1.5) sp = smoothstep(uLD[i].w, uLD[i].w + 0.06, dot(-L, uLD[i].xyz));
    vec3 Li = uLC[i].rgb * att * sp;
    light += Li * max(dot(n, L), 0.0);
    if (wetS > 0.0) { vec3 h = normalize(L + V); spec += Li * pow(max(dot(n, h), 0.0), 90.0) * wetS * 4.0; }
  }
  vec3 col = (lin * light * (1.0 - 0.45 * wetS) + spec) * uExpo;
  float fh = clamp(1.0 - exp(-dv * uHaze), 0.0, 1.0);
  col = mix(col, pow(uSky, vec3(2.2)) * uExpo, fh);
  col += lin * uEmit * uExpo * exp(-dv * uHaze * 0.45);   // a lamp shows through the haze longer than what it lights
  o = vec4(pow(col, vec3(1.0 / 2.2)), 1.0);
}
"""


def _cam_up_matrix():
    import numpy as np
    return np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)    # glTF (x, y, z) -> (x, -z, y)


def _cam_tile_matrix(X, Y, Z, ang):
    import numpy as np
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    return np.array([[c, -s, 0, X], [s, c, 0, Y], [0, 0, 1, Z], [0, 0, 0, 1]], float) @ _cam_up_matrix()


def _cam_materials(path, texture_max=512):
    """a glb merged per material: {name: {V, N, UV|None, F, tex RGBA|None, color}} in its own glTF frame"""
    import numpy as np
    import trimesh
    sc = trimesh.load(path, force="scene")
    acc = {}
    for node in sc.graph.nodes_geometry:
        T, gname = sc.graph[node]
        g = sc.geometry[gname]
        if not hasattr(g, "faces") or len(g.faces) == 0:
            continue
        vis = g.visual
        mat = getattr(vis, "material", None)
        name = getattr(mat, "name", None) or "material_%d" % id(mat)
        e = acc.get(name)
        if e is None:
            tex, color = None, [0.8, 0.8, 0.8, 1.0]
            im = getattr(mat, "baseColorTexture", None)
            if im is None:
                im = getattr(mat, "image", None)
            if im is not None and hasattr(im, "size"):
                im = im.convert("RGBA")
                if max(im.size) > texture_max:
                    k = texture_max / float(max(im.size))
                    im = im.resize((max(1, int(im.size[0] * k)), max(1, int(im.size[1] * k))))
                tex = np.ascontiguousarray(np.asarray(im, np.uint8))
            f = getattr(mat, "baseColorFactor", None)
            if f is None:
                f = getattr(mat, "diffuse", None)
            if f is not None:
                f = np.asarray(f, float).ravel()
                if f.max() > 1.0:
                    f = f / 255.0
                color = [float(f[0]), float(f[1]), float(f[2]), float(f[3]) if len(f) > 3 else 1.0]
            e = acc[name] = {"V": [], "N": [], "F": [], "UV": [], "tex": tex, "color": color, "n": 0, "has_uv": True}
        v = trimesh.transformations.transform_points(g.vertices, T)
        R = np.asarray(T, float)[:3, :3]
        nrm = np.asarray(g.vertex_normals, float) @ np.linalg.inv(R).T
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
        uv = getattr(vis, "uv", None)
        if uv is None or len(uv) != len(v):
            e["has_uv"] = False
            uv = np.zeros((len(v), 2))
        e["V"].append(v.astype(np.float32)); e["N"].append(nrm.astype(np.float32))
        e["F"].append(g.faces.astype(np.int64) + e["n"]); e["UV"].append(np.asarray(uv, np.float32))
        e["n"] += len(v)
    out = {}
    for name, e in acc.items():
        out[name] = {"V": np.vstack(e["V"]), "N": np.vstack(e["N"]), "F": np.vstack(e["F"]).astype(np.uint32),
                     "UV": np.vstack(e["UV"]) if e["has_uv"] else None, "tex": e["tex"], "color": e["color"]}
    return out


def _cam_look_at(eye, target, up):
    import numpy as np
    f = target - eye; f = f / np.linalg.norm(f)
    s = np.cross(f, up); s = s / np.linalg.norm(s)
    u = np.cross(s, f)
    M = np.eye(4)
    M[0, :3], M[1, :3], M[2, :3] = s, u, -f
    M[:3, 3] = -M[:3, :3] @ eye
    return M


def _cam_perspective(fov_v, aspect, near, far):
    import numpy as np
    t = 1.0 / math.tan(math.radians(fov_v) / 2.0)
    M = np.zeros((4, 4))
    M[0, 0], M[1, 1] = t / aspect, t
    M[2, 2], M[2, 3] = (far + near) / (near - far), 2 * far * near / (near - far)
    M[3, 2] = -1.0
    return M


def _quat_R(q):
    """rotation matrix of a quaternion (w, x, y, z)"""
    import numpy as np
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


class CamRig:
    """the robotaxi's cameras on the GPU. frames(...) renders them all for one moment: {name: (H, W, 3) uint8}"""

    def __init__(self, paths, width=480, height=270, texture_max=512, log=print, samples=4):
        import os
        import numpy as np
        import moderngl
        self.np, self.log = np, log
        self.W, self.H = int(width), int(height)
        self.gl = None
        for kw in ({}, {"backend": "egl"}):
            try:
                self.gl = moderngl.create_standalone_context(require=330, **kw)
                break
            except Exception as e:
                log("Cameras: no OpenGL context %s (%s)" % (kw or "", e))
        if self.gl is None:
            raise RuntimeError("no OpenGL 3.3 on this worker")
        gl = self.gl
        log("Cameras: OpenGL %s on %s" % (gl.info.get("GL_VERSION"), gl.info.get("GL_RENDERER")))
        self.prog = gl.program(vertex_shader=_CAM_VS, fragment_shader=_CAM_FS)
        self.samples = int(samples)
        self.fbo_ms = gl.framebuffer(gl.renderbuffer((self.W, self.H), 4, samples=self.samples),
                                     gl.depth_renderbuffer((self.W, self.H), samples=self.samples)) if self.samples > 1 else None
        self.fbo = gl.framebuffer(gl.renderbuffer((self.W, self.H), 4), gl.depth_renderbuffer((self.W, self.H)))
        self.white = gl.texture((1, 1), 4, bytes([255, 255, 255, 255]))
        self.static, self.models, self._box_vao = [], {}, None
        t0 = time.time()
        uploaded = {}
        for (name, X, Y, Z, ang) in TILES:
            p = sorted((q for q in paths if os.path.basename(q).startswith(name) and q.lower().endswith(".glb")), key=lambda q: (".preview." in q.lower(), q))
            if not p:
                continue
            if name not in uploaded:
                uploaded[name] = [self._upload(m) for m in _cam_retry(_cam_materials, p[0], texture_max).values()]
            M = _cam_tile_matrix(X, Y, Z, ang)
            Nm = np.linalg.inv(M[:3, :3]).T
            self.static += [(vao, tex, col, M, Nm) for vao, tex, col in uploaded[name]]
        for i, nm in enumerate(CAM_CAR_FILES):
            p = sorted((q for q in paths if os.path.basename(q).startswith(nm) and q.lower().endswith(".glb")), key=lambda q: (".preview." in q.lower(), q))
            if p:
                self.models[i] = [self._upload(m) for m in _cam_retry(_cam_materials, p[0], 256).values()]
        log("Cameras: the city (%d drawings) and %d of 4 car models on the GPU in %.1f s; %d x %d pixels a camera."
            % (len(self.static), len(self.models), time.time() - t0, self.W, self.H, ))
        self.lamps = None                       # the street lamps (x, y, head height), set by the drive
        self._lights = []
        self._nrng = np.random.default_rng(11)
        self.hour(15.5)

    def add_edge(self, boxes):
        """the city's edge in the pictures: the sidewalk (light concrete) and the wall (grey concrete), as boxes"""
        np = self.np
        cols = {1: [0.62, 0.61, 0.58, 1.0], 2: [0.50, 0.50, 0.49, 1.0]}
        for kind in (1, 2):
            Vs, Ns, Fs, nv = [], [], [], 0
            for (x0, y0, x1, y1, z0, z1, k) in boxes:
                if k != kind:
                    continue
                faces = [((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), (0, 0, 1)),
                         ((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), (0, -1, 0)),
                         ((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (0, 1, 0)),
                         ((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (-1, 0, 0)),
                         ((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), (1, 0, 0))]
                for q in faces:
                    Vs += list(q[:4]); Ns += [q[4]] * 4
                    Fs += [[nv, nv + 1, nv + 2], [nv, nv + 2, nv + 3]]; nv += 4
            if not Fs:
                continue
            m = {"V": np.array(Vs, np.float32), "N": np.array(Ns, np.float32), "UV": None, "F": np.array(Fs, np.uint32),
                 "tex": None, "color": cols[kind]}
            vao, tex, col = self._upload(m)
            self.static.append((vao, tex, col, np.eye(4), np.eye(3)))

    def _upload(self, m):
        np, gl = self.np, self.gl
        uv = m["UV"] if m["UV"] is not None else np.zeros((len(m["V"]), 2), np.float32)
        uv = uv.copy(); uv[:, 1] = 1.0 - uv[:, 1]                 # the pieces' textures are stored upside down for GL
        data = np.hstack([m["V"], m["N"], uv]).astype(np.float32)
        vao = gl.vertex_array(self.prog, [(gl.buffer(data.tobytes()), "3f 3f 2f", "aP", "aN", "aT")],
                              gl.buffer(m["F"].astype(np.uint32).tobytes()), index_element_size=4)
        tex = None
        if m["tex"] is not None and m["UV"] is not None:
            t = m["tex"]
            tex = gl.texture((t.shape[1], t.shape[0]), 4, np.ascontiguousarray(t).tobytes())
            tex.build_mipmaps(); tex.anisotropy = 4.0
        return vao, tex, list(m["color"])

    def weather(self, mode):
        """the weather in the pictures: clouds dim the sun and grey the sky, rain and fog close the haze in, rain falls in
        streaks (the same table as the lidar's: WEATHER)"""
        self.wx = WEATHER.get(str(mode).lower(), WEATHER["clear"])
        self.hour(getattr(self, "_h", 15.5))

    def _rain(self, img):
        """rain on a picture: a little less contrast and light, and bright streaks slanting with the wind"""
        np = self.np
        r = self.wx["rain"]
        if r <= 0:
            return img
        rng = getattr(self, "_rrng", None)
        if rng is None:
            rng = self._rrng = np.random.default_rng(5)
        H, W = img.shape[:2]
        f = img.astype(np.int16)
        f = (f - 128) * (1.0 - 0.25 * r) + 128 - 18 * r
        n = int(W * H * 0.004 * r)
        lit = 60 + 140 * getattr(self, "day", 1.0)             # streaks catch the light: faint in the dark
        if n:
            xs, ys = rng.integers(0, W, n), rng.integers(0, H, n)
            ln = rng.integers(3, 9, n)
            for k in range(int(ln.max())):
                ok = k < ln
                yy, xx = np.clip(ys[ok] + k, 0, H - 1), np.clip(xs[ok] + k // 3, 0, W - 1)
                f[yy, xx] = f[yy, xx] * 0.55 + lit * 0.45
        return np.clip(f, 0, 255).astype(np.uint8)

    def hour(self, h, cloud=None):
        """the sun and sky of an hour of the day (0-24), roughly a spring day in New York, under the weather"""
        np = self.np
        self._h = float(h)
        wx = getattr(self, "wx", None) or WEATHER["clear"]
        cloud = wx["cloud"] if cloud is None else cloud
        el = math.radians(62.0 * math.sin(math.pi * (h - 6.0) / 12.0))         # up at 6, highest at noon, down at 18
        az = math.pi / 2 - math.pi * (h - 6.0) / 12.0                           # from the east, by the south, to the west
        to_sun = np.array([math.cos(el) * math.cos(az - math.pi / 2), math.cos(el) * math.sin(az - math.pi / 2), math.sin(el)])
        day = max(0.0, min(1.0, (math.degrees(el) + 4.0) / 14.0))
        low = max(0.0, 1.0 - abs(math.degrees(el) - 3.0) / 12.0) * day         # the warm light near sunrise and sunset
        sky_d, sky_n, sky_l = np.array([0.62, 0.72, 0.85]), np.array([0.05, 0.06, 0.10]), np.array([0.85, 0.62, 0.45])
        sky = sky_n + (sky_d - sky_n) * day
        sky = sky + (sky_l - sky) * 0.5 * low
        sun_c = np.array([1.0, 0.96, 0.9]) * day * (1.0 - 0.7 * cloud)
        sun_c = sun_c + (np.array([1.0, 0.62, 0.35]) * day - sun_c) * low
        amb = np.array([0.42, 0.46, 0.52]) * (0.12 + 0.88 * day) * (1.0 + 0.3 * cloud)
        grey = np.array([0.66, 0.68, 0.70]) * (0.12 + 0.88 * day)
        sky = sky + (grey - sky) * min(1.0, 0.8 * cloud + 0.6 * wx["fog"])     # an overcast or foggy sky is grey
        self.sun, self.sun_c, self.sky, self.amb, self.haze = to_sun / np.linalg.norm(to_sun), sun_c, sky, amb, wx["haze"]
        # what changes with the light: the street lamps come on at dusk, cars drive with headlights in the dark and in
        # fog or rain, the camera opens up in the dark (longer exposure, more gain: a noisier picture), wet streets
        self.day = day * (1.0 - 0.35 * cloud)
        self.lamps_on = self.day < 0.55
        self.heads_on = self.day < 0.6 or wx["fog"] > 0.0 or wx["rain"] > 0.0
        self.expo = 1.0 + 2.2 * (1.0 - min(1.0, self.day / 0.6))
        self.wet = min(1.0, 1.3 * wx["rain"])

    def _box(self):
        if self._box_vao is None:
            np, gl = self.np, self.gl
            import trimesh
            b = trimesh.creation.box((1, 1, 1))
            V = np.asarray(b.vertices, np.float32)[b.faces].reshape(-1, 3)
            N = np.repeat(np.asarray(b.face_normals, np.float32), 3, axis=0)
            data = np.hstack([V, N, np.zeros((len(V), 2), np.float32)]).astype(np.float32)
            self._box_vao = gl.vertex_array(self.prog, [(gl.buffer(data.tobytes()), "3f 3f 2f", "aP", "aN", "aT")])
        return self._box_vao

    def world(self, x, y, t, traffic=None, signals=None, roads=None, near=160.0):
        """what moves, for this moment: the other cars (model instances) and the signals' boxes"""
        np = self.np
        cars, boxes = [], []
        if traffic is not None:
            items = [(c["x"], c["y"], c["yaw"], c["m"]) for c in traffic.cars] + \
                    [(sp[0], sp[1], sp[2], k % TRAFFIC_MODELS) for k, sp in traffic.parked]
            for (cx, cy, cyaw, m) in items:
                if (cx - x) ** 2 + (cy - y) ** 2 < 110.0 ** 2 and m in self.models:
                    a = cyaw + CAM_CAR_YAW[m]
                    c_, s_ = math.cos(a), math.sin(a)
                    M = np.array([[c_, -s_, 0, cx], [s_, c_, 0, cy], [0, 0, 1, 0.0], [0, 0, 0, 1]]) @ _cam_up_matrix()
                    cars.append((m, M, np.linalg.inv(M[:3, :3]).T))
        if signals is not None and roads is not None:
            dark, pole = (0.11, 0.115, 0.125), (0.23, 0.24, 0.26)
            for i in signals.nodes:
                nx, ny = roads.nodes[i]
                if (nx - x) ** 2 + (ny - y) ** 2 > near ** 2:
                    continue
                st = signals.state(i, t) or {}
                for (px, py, hx, hy, face, way) in CAM_SIG_WAYS:
                    boxes.append(((nx + px, ny + py, 0.15 + 3.1), (0.24, 0.24, 6.2), 0.0, pole, 0.0))
                    L = math.hypot(hx - px, hy - py)
                    boxes.append(((nx + (px + hx) / 2, ny + (py + hy) / 2, 0.15 + 5.9), (L, 0.15, 0.15), math.atan2(hy - py, hx - px), pole, 0.0))
                    boxes.append(((nx + hx, ny + hy, 0.15 + 5.25), (0.36, 0.34, 1.08), face, dark, 0.0))
                    lit = (st.get(way) or "r")[0]
                    fx, fy = math.cos(face), math.sin(face)
                    for k_, (col, dz) in CAM_LAMP.items():
                        on = k_ == lit
                        boxes.append(((nx + hx + fx * 0.19, ny + hy + fy * 0.19, 0.15 + 5.25 + dz), (0.06, 0.22, 0.22), face,
                                      col if on else (0.14, 0.14, 0.14), 6.0 if on else 0.0))
        # the lights: street lamps (their heads drawn lit, the nearest light the street), and the cars that drive:
        # headlights (daytime running lights by day), tail lights, brake lights
        lights = []
        LAMP_C, HEAD_C, TAIL_C = (1.0, 0.78, 0.52), (1.0, 0.96, 0.88), (1.0, 0.06, 0.03)
        if self.lamps is not None and len(self.lamps):
            L = np.asarray(self.lamps, float)
            d2 = (L[:, 0] - x) ** 2 + (L[:, 1] - y) ** 2
            for k in np.argsort(d2)[:60]:
                if d2[k] > 130.0 ** 2:
                    break
                lx, ly, lz = float(L[k, 0]), float(L[k, 1]), float(L[k, 2])
                boxes.append(((lx, ly, lz), (0.55, 0.3, 0.1), 0.0, LAMP_C if self.lamps_on else (0.3, 0.3, 0.3), 9.0 if self.lamps_on else 0.0))
                if self.lamps_on and len(lights) < 20 and d2[k] < 75.0 ** 2:
                    lights.append(((lx, ly, lz - 0.2), tuple(45.0 * np.array(LAMP_C)) + (26.0,), (0.0, 0.0, -1.0, -2.0)))
        if traffic is not None:
            moving = sorted(traffic.cars, key=lambda c: (c["x"] - x) ** 2 + (c["y"] - y) ** 2)
            for c in moving:
                if (c["x"] - x) ** 2 + (c["y"] - y) ** 2 > 110.0 ** 2:
                    break
                cx, cy, h = c["x"], c["y"], c["yaw"]
                ch, sh = math.cos(h), math.sin(h)
                half = 0.5 * TRAFFIC_LEN[c["m"]] if c["m"] < len(TRAFFIC_LEN) else 2.3
                brake = bool(c.get("brake", 0))
                for side in (-0.66, 0.66):
                    px, py = -sh * side, ch * side
                    boxes.append(((cx + ch * (half + 0.02) + px, cy + sh * (half + 0.02) + py, 0.72), (0.06, 0.34, 0.12), h,
                                  HEAD_C, 10.0 if self.heads_on else 2.5))
                    boxes.append(((cx - ch * (half + 0.02) + px, cy - sh * (half + 0.02) + py, 0.85), (0.06, 0.3, 0.14), h,
                                  TAIL_C, 5.0 if brake else (1.8 if self.heads_on else 0.5)))
                if len(lights) < 44:
                    if self.heads_on:
                        lights.append(((cx + ch * (half + 0.1), cy + sh * (half + 0.1), 0.72), tuple(60.0 * np.array(HEAD_C)) + (48.0,),
                                       (ch, sh, -0.05, 0.87)))
                    if self.heads_on or brake:
                        k_ = 1.6 if brake else 0.6
                        lights.append(((cx - ch * (half + 1.6), cy - sh * (half + 1.6), 0.6), tuple(k_ * np.array(TAIL_C)) + (6.0,),
                                       (0.0, 0.0, 0.0, -2.0)))
        self._lights = lights
        return cars, boxes

    def render(self, eye, look, up, fov, cars=(), boxes=(), near=0.1, far=1500.0):
        np, gl, p = self.np, self.gl, self.prog
        VP = _cam_perspective(fov, self.W / float(self.H), near, far) @ _cam_look_at(eye, eye + look, up)
        (self.fbo_ms or self.fbo).use()
        gl.enable(gl.DEPTH_TEST); gl.disable(gl.CULL_FACE)
        gl.clear(*self.sky, 1.0)
        p["uVP"].write(VP.T.astype("f4").tobytes())
        p["uSun"].value = tuple(self.sun); p["uSunC"].value = tuple(self.sun_c); p["uAmb"].value = tuple(self.amb)
        p["uSky"].value = tuple(self.sky); p["uEye"].value = tuple(eye); p["uHaze"].value = float(self.haze)
        p["uTex"].value = 0; p["uEmit"].value = 0.0
        lt = self._lights[:48]
        LP, LC, LD = np.zeros((48, 3), "f4"), np.zeros((48, 4), "f4"), np.zeros((48, 4), "f4")
        for i, (lp_, lc_, ld_) in enumerate(lt):
            LP[i], LC[i], LD[i] = lp_, lc_, ld_
        p["uNL"].value = len(lt)
        p["uLP"].write(LP.tobytes()); p["uLC"].write(LC.tobytes()); p["uLD"].write(LD.tobytes())
        p["uWet"].value = float(getattr(self, "wet", 0.0)); p["uExpo"].value = float(getattr(self, "expo", 1.0))

        def draw(lst, M, Nm):
            p["uM"].write(M.T.astype("f4").tobytes()); p["uN"].write(Nm.T.astype("f4").tobytes())
            for vao, tex, color in lst:
                p["uHasTex"].value = tex is not None
                (tex or self.white).use(0)
                p["uColor"].value = tuple(color)
                vao.render()
        last = None
        for vao, tex, color, M, Nm in self.static:
            if M is not last:
                p["uM"].write(M.T.astype("f4").tobytes()); p["uN"].write(Nm.T.astype("f4").tobytes()); last = M
            p["uHasTex"].value = tex is not None
            (tex or self.white).use(0)
            p["uColor"].value = tuple(color)
            vao.render()
        fwd = look / np.linalg.norm(look)
        for m, M, Nm in cars:
            rel = M[:3, 3] - eye
            if rel @ fwd < -6.0 and fov < 100:            # well behind this camera
                continue
            draw(self.models[m], M, Nm)
        if boxes:
            vao = self._box(); p["uHasTex"].value = False; self.white.use(0)
            for (c, s, yaw, color, emit) in boxes:
                cy, sy = math.cos(yaw), math.sin(yaw)
                R = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1.0]])
                M = np.eye(4); M[:3, :3] = R @ np.diag(s); M[:3, 3] = c
                p["uM"].write(M.T.astype("f4").tobytes()); p["uN"].write(R.T.astype("f4").tobytes())
                p["uColor"].value = (color[0], color[1], color[2], 1.0); p["uEmit"].value = float(emit)
                vao.render()
            p["uEmit"].value = 0.0
        if self.fbo_ms is not None:
            gl.copy_framebuffer(self.fbo, self.fbo_ms)
        raw = self.fbo.read(components=3, alignment=1)
        return np.frombuffer(raw, np.uint8).reshape(self.H, self.W, 3)[::-1].copy()

    def frames(self, pos, R_model, t, traffic=None, signals=None, roads=None, names=None):
        """every camera (or those named) with the car's model frame at pos, turned by R_model (3x3, model to world)"""
        np = self.np
        pos = np.asarray(pos, float)
        cars, boxes = self.world(pos[0], pos[1], t, traffic, signals, roads)
        # the robotaxi's own headlights (model frame: x left, y back, z up), first in the list
        if self.heads_on:
            dw = R_model @ np.array([0.0, -1.0, -0.07]); dw = dw / np.linalg.norm(dw)
            own = [(tuple(pos + R_model @ np.array([sx, -2.25, 0.72])), tuple(55.0 * np.array((1.0, 0.97, 0.92))) + (60.0,),
                    tuple(dw) + (0.88,)) for sx in (-0.72, 0.72)]
            self._lights = own + self._lights
        out = {}
        for name in (names or CAM_MOUNTS):
            mp, lk, up, fov = CAM_MOUNTS[name]
            out[name] = self._post(self.render(pos + R_model @ np.asarray(mp, float), R_model @ np.asarray(lk, float),
                                               R_model @ np.asarray(up, float), fov, cars, boxes))
        return out

    def _post(self, img):
        """what the camera adds: rain on the lens, glare round bright lights (wider and stronger in fog, rain and the
        dark), and the sensor's noise, which grows with the gain the camera needs in the dark"""
        np = self.np
        if getattr(self, "wx", None) and self.wx["rain"] > 0:
            img = self._rain(img)
        f = img.astype(np.float32) / 255.0
        H, W = f.shape[:2]
        b = np.clip(f.max(-1, keepdims=True) - 0.9, 0.0, None) / 0.1 * f              # what is near white: lights
        if b.max() > 0.02 and H % 4 == 0 and W % 4 == 0:
            def blur(a, r):
                for ax in (0, 1):
                    c = np.cumsum(np.pad(a, [(r + 1, r) if k == ax else (0, 0) for k in range(3)], mode="edge"), axis=ax)
                    a = (np.take(c, range(2 * r + 1, c.shape[ax]), axis=ax) - np.take(c, range(0, c.shape[ax] - 2 * r - 1), axis=ax)) / (2 * r + 1)
                return a
            s4 = b.reshape(H // 4, 4, W // 4, 4, 3).mean((1, 3))
            g = blur(blur(s4, 2), 2)
            g2 = blur(blur(s4, 6), 6)
            up = lambda a: np.repeat(np.repeat(a, 4, 0), 4, 1)
            wx = getattr(self, "wx", None) or {"fog": 0.0, "rain": 0.0}
            k = 0.6 + 0.5 * wx["fog"] + 0.4 * wx["rain"] + 0.3 * (1.0 - getattr(self, "day", 1.0))
            f = f + k * (0.6 * up(g) + 0.35 * (0.3 + wx["fog"] + 0.5 * wx["rain"]) * up(g2))
        sig = (1.2 + 4.5 * (getattr(self, "expo", 1.0) - 1.0)) / 255.0
        f = f + self._nrng.normal(0.0, sig, f.shape).astype(np.float32)
        return np.clip(f * 255.0 + 0.5, 0, 255).astype(np.uint8)

    @staticmethod
    def sheet(frames, label=""):
        """the ten pictures on one page (4 x 3), each with its name"""
        import numpy as np
        from PIL import Image, ImageDraw
        names = list(frames)
        H, W = frames[names[0]].shape[:2]
        page = Image.new("RGB", (W * 4, H * 3), (16, 18, 22))
        dr = ImageDraw.Draw(page)
        for i, n in enumerate(names):
            x0, y0 = (i % 4) * W, (i // 4) * H
            page.paste(Image.fromarray(frames[n]), (x0, y0))
            dr.rectangle([x0, y0, x0 + 8 + 7 * len(n), y0 + 16], fill=(0, 0, 0)); dr.text((x0 + 4, y0 + 3), n, fill=(255, 255, 255))
        import textwrap
        wrap = max(20, (W * 2 - 24) // 6)
        dr.multiline_text((W * 2 + 12, H * 2 + 12), "\n".join(textwrap.fill(ln, wrap) for ln in str(label).split("\n")), fill=(230, 232, 236), spacing=3)
        return page


def _cam_retry(fn, path, *a):
    """a model file that may be held by the system for a while (drives side by side): another copy, or wait"""
    return fn(readable_input(path), *a)


def cam_live_picture(page, limit=42000):
    """a page as a live picture for an Images view (its data URL), small enough for a telemetry item (60 KB)"""
    import base64
    import io
    im = page
    for scale in (1.0, 0.75, 0.55, 0.4):
        if scale < 1.0:
            im = page.resize((max(1, int(page.width * scale)), max(1, int(page.height * scale))))
        for q in (70, 55, 40):
            b = io.BytesIO(); im.save(b, "JPEG", quality=q)
            u = "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()
            if len(u) <= limit:
                return u
    return u


def cam_live(ctx, page, label, t):
    """send a page live; never stops the drive (a view that cannot get it misses one picture)"""
    try:
        ctx.telemetry("cams", {"image": cam_live_picture(page), "label": label, "t": round(float(t), 1)})
    except Exception as e:
        if not getattr(cam_live, "said", False):
            cam_live.said = True
            ctx.log("Live camera page not sent: %s" % e)


def student_view(bev, act, light_p, dists, teacher, light_true, stop_true, obs_true, speed, nav, label=""):
    """what the student makes of the world, beside what was true (a page for the live view):
      - the lidar grid it is given (top view, ahead up, the car at the lower middle; the same 64 x 64 m it learns from)
      - the path its steering takes over the next seconds (orange) and the teacher's (green)
      - where it thinks the stop line and the nearest thing in its path are (orange lines), and where they were (green)
      - the light it reads for its lane (its four chances), its target speed and brake against the teacher's"""
    import numpy as np
    from PIL import Image, ImageDraw
    S, n, cell, back = 3, bev.shape[1], 0.5, 16.0
    top = bev[0][::-1].astype(np.float32)
    g = np.clip(top * 3, 0, 255).astype(np.uint8)
    rgb = np.stack([g, g, np.clip(g.astype(np.int32) + 50 * (top > 0), 0, 255).astype(np.uint8)], -1)
    B = Image.fromarray(rgb).resize((n * S, n * S), Image.NEAREST)
    W = n * S + 330
    page = Image.new("RGB", (W, n * S), (14, 16, 20))
    page.paste(B, (0, 0))
    dr = ImageDraw.Draw(page)
    green, orange, white, grey = (70, 200, 120), (255, 150, 60), (230, 232, 236), (110, 116, 128)
    cx, cy = n * S / 2.0, n * S - back / cell * S                      # the car's middle on the picture

    def px(xa, yl):                                                    # car frame (x ahead, y left) to picture
        return cx - yl / cell * S, cy - xa / cell * S
    for m in (10, 20, 30, 40):
        y_ = cy - m / cell * S
        dr.line([0, y_, 8, y_], fill=grey); dr.text((10, y_ - 6), "%d m" % m, fill=grey)
    dr.rectangle([cx - 0.95 / cell * S, cy - 2.3 / cell * S, cx + 0.95 / cell * S, cy + 2.3 / cell * S], outline=white)
    for steer, col in ((teacher[0], green), (act[0], orange)):
        k = math.tan(float(steer)) / 2.988
        pts, x, y, h = [], 0.0, 0.0, 0.0
        for _ in range(60):                                            # 30 m of path
            pts.append(px(x, y)); x += 0.5 * math.cos(h); y += 0.5 * math.sin(h); h += 0.5 * k
        dr.line(pts, fill=col, width=3)
    for val, col in ((stop_true, green), (obs_true, green)):
        if val is not None and val >= 0:
            y_ = cy - (2.3 + val) / cell * S
            dr.line([cx - 30, y_, cx + 30, y_], fill=col, width=2)
    if light_p is not None and int(np.argmax(light_p)) != 0:
        y_ = cy - (2.3 + float(dists[0]) * 50.0) / cell * S
        dr.line([cx - 30, y_, cx + 30, y_], fill=orange, width=2); dr.text((cx + 34, y_ - 6), "stop line?", fill=orange)
    y_ = cy - (2.3 + float(dists[1]) * 50.0) / cell * S
    dr.line([cx - 22, y_, cx + 22, y_], fill=orange, width=1); dr.text((cx + 26, y_ - 6), "in my path?", fill=orange)
    x0 = n * S + 14
    dr.text((x0, 8), "What the student perceives", fill=white)
    dr.text((x0, 26), "%.0f km/h   next: %s in %.0f m" % (speed * 3.6, ["straight", "left", "right", "arrive"][int(nav[0]) % 4], nav[1]), fill=white)
    names = ["none", "green", "yellow", "red"]
    cols = [(140, 140, 150), (70, 200, 120), (240, 200, 60), (240, 80, 70)]
    dr.text((x0, 52), "light for my lane (true: %s)" % names[int(light_true) % 4], fill=white)
    for i in range(4):
        p = float(light_p[i]) if light_p is not None else 0.0
        yy = 70 + i * 18
        dr.text((x0, yy), names[i], fill=cols[i])
        dr.rectangle([x0 + 60, yy + 2, x0 + 260, yy + 12], fill=(34, 38, 46))
        dr.rectangle([x0 + 60, yy + 2, x0 + 60 + int(200 * p), yy + 12], fill=cols[i])
        dr.text((x0 + 266, yy), "%.0f%%" % (100 * p), fill=white)
    rows = [("steer deg", math.degrees(float(act[0])), math.degrees(float(teacher[0])), 35.0),
            ("target km/h", float(act[3]) * 3.6, float(teacher[3]) * 3.6, 50.0),
            ("drive", float(act[1]), float(teacher[1]), 1.0), ("brake", float(act[2]), float(teacher[2]), 1.0)]
    for i, (lab, sv, tv, full) in enumerate(rows):
        yy = 160 + i * 40
        dr.text((x0, yy), "%s   student %+.2g   teacher %+.2g" % (lab, sv, tv), fill=white)
        for q, (v, col) in enumerate(((tv, green), (sv, orange))):
            w = int(250 * max(0.0, min(1.0, abs(v) / full)))
            dr.rectangle([x0, yy + 14 + q * 8, x0 + 250, yy + 19 + q * 8], fill=(34, 38, 46))
            dr.rectangle([x0, yy + 14 + q * 8, x0 + w, yy + 19 + q * 8], fill=col)
    dr.text((x0, n * S - 34), "orange: the student   green: the truth / the teacher", fill=grey)
    if label:
        dr.text((x0, n * S - 18), label, fill=grey)
    return page


def cam_model_frame(d, yaw_off):
    """the car model's place and turn in the city (as the 3D view draws it): the body's, turned by the model's yaw"""
    import numpy as np
    Rb = _quat_R([float(v) for v in d.qpos[3:7]])
    c, s = math.cos(yaw_off), math.sin(yaw_off)
    return np.array([float(d.qpos[0]), float(d.qpos[1]), float(d.qpos[2])]), Rb @ np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


# ── The record: training samples for the student driver ─────────────────────────────────────────────────────────────
#
# Each sample is what the car's own sensors give at that moment, the route's next turn as a navigation app gives it, and
# what the teacher did. Inputs (what the student may use): the ten cameras (JPEG), the lidars as a bird's-eye grid (the
# car at the grid's lower middle: 16 m behind, 48 m ahead, 32 m each side, 0.5 m cells; per cell the highest return above
# the road and how many returns), the radars' detections, the car's own motion (wheel speed, yaw rate, accelerations, the
# steering angle) and the next turn (straight / left / right / arrive, how far, how far to the destination). Labels (the
# teacher's, for training only): its drive, brake and steering commands and target speed, and what it knew (the light
# for its lane, how far the stop line is, the obstacle in its path). The car's place in the city is kept for checking
# the data, never as an input.
ROUTE_N, ROUTE_STEP = 8, 5.0     # the navigation's route ahead: 8 points, 5 m apart


class GpsRoute:
    """the route ahead as the car's navigation gives it: the planned route's next ROUTE_N points, ROUTE_STEP m apart, in the
    car's frame (x ahead, y left) as placed from the car's GNSS/IMU pose, with its error: a position bias that wanders
    (about half a metre) and a small heading error. Only what a satnav knows: the cameras and lidars still have to keep
    the car in its lane and off what is on the street."""

    def __init__(self, seed):
        import numpy as np
        self.np, self.rng = np, np.random.default_rng(seed + 211)
        self.b, self.hb, self.t = np.zeros(2), 0.0, None

    def __call__(self, route, s_car, x, y, hd, t):
        np = self.np
        dt = 0.2 if self.t is None else max(0.0, min(1.0, t - self.t))
        self.t = t
        k = math.exp(-dt / 20.0)                                       # the bias wanders over some 20 s
        self.b = self.b * k + self.rng.normal(0.0, 0.5 * math.sqrt(max(1e-9, 1 - k * k)), 2)
        self.hb = self.hb * k + float(self.rng.normal(0.0, math.radians(0.6) * math.sqrt(max(1e-9, 1 - k * k))))
        gx, gy, gh = x + self.b[0], y + self.b[1], hd + self.hb
        c, s = math.cos(gh), math.sin(gh)
        end = float(route.s[-1]) if hasattr(route, "s") else s_car + ROUTE_N * ROUTE_STEP
        out = np.zeros((ROUTE_N, 2), np.float32)
        for i in range(ROUTE_N):
            px, py = route.at(min(end, s_car + ROUTE_STEP * (i + 1)))[:2]
            dx, dy = px - gx, py - gy
            out[i] = (c * dx + s * dy, -s * dx + c * dy)
        return out


REC_TURN = {"straight": 0, "left": 1, "right": 2, "arrive": 3}
REC_LIGHT = {"": 0, "green": 1, "yellow": 2, "red": 3}


class Recorder:
    def __init__(self, ctx, cam_names, per_shard=200, jpeg_q=88, cell=0.5, n=128, back=16.0):
        import numpy as np
        self.np, self.ctx, self.names = np, ctx, list(cam_names)
        self.per_shard, self.q, self.cell, self.n, self.back = int(per_shard), int(jpeg_q), float(cell), int(n), float(back)
        self.rows, self.shards, self.total, self.prev_v = [], 0, 0, None
        self.bytes = 0

    def bev(self, pts, pose=None, t=None):
        """lidar points in the car's frame (x ahead, y left, z up from the body) -> (2, n, n) uint8: top height (5 cm a
        step, 0 = nothing) and the number of returns (capped at 255)"""
        np = self.np
        g = np.zeros((4, self.n, self.n), np.uint8)
        if pts is None or not len(pts):
            return g
        P = np.asarray(pts, np.float32)
        # channel 4: what stood around the car 0.6 s ago (the returns then, put where they were in the world, seen from
        # where the car is now): beside channel 1 it shows what moves and which way
        if pose is not None and t is not None:
            c0, s0 = math.cos(pose[2]), math.sin(pose[2])
            up = P[(P[:, 2] + 0.6 > 0.15) & (P[:, 2] + 0.6 < 4.0)]
            hist = getattr(self, "_hist", None)
            if hist is None:
                hist = self._hist = []
            hist.append((float(t), pose[0] + c0 * up[:, 0] - s0 * up[:, 1], pose[1] + s0 * up[:, 0] + c0 * up[:, 1], up[:, 2] + 0.6))
            while hist and hist[0][0] < t - 1.5:
                hist.pop(0)
            old = [h for h in hist if t - h[0] >= 0.4]
            if old:
                h = min(old, key=lambda h_: abs((t - h_[0]) - 0.6))
                dx, dy = h[1] - pose[0], h[2] - pose[1]
                rx, ry = c0 * dx + s0 * dy, -s0 * dx + c0 * dy
                oi = ((rx + self.back) / self.cell).astype(np.int64); oj = ((self.n * self.cell / 2 - ry) / self.cell).astype(np.int64)
                oko = (oi >= 0) & (oi < self.n) & (oj >= 0) & (oj < self.n)
                topo = np.zeros(self.n * self.n, np.float32)
                np.maximum.at(topo, oi[oko] * self.n + oj[oko], h[3][oko])
                g[3] = np.clip(topo / 0.05, 0, 255).astype(np.uint8).reshape(self.n, self.n)
        # channel 3: the lidar's ground returns that come back bright, from the lane paint (a lidar's intensity; the
        # paint is looked up where each beam lands, from the car's true pose: it is how the sensor works, not an input)
        if pose is not None and PAINT_R.get("img") is not None:
            gp = P[(P[:, 2] + 0.6 > -0.25) & (P[:, 2] + 0.6 < 0.15)]
            if len(gp):
                c_, s_ = math.cos(pose[2]), math.sin(pose[2])
                wx = pose[0] + c_ * gp[:, 0] - s_ * gp[:, 1]; wy = pose[1] + s_ * gp[:, 0] + c_ * gp[:, 1]
                img, lo, cl = PAINT_R["img"], PAINT_R["lo"], PAINT_R["cell"]
                pi_ = ((wx - lo[0]) / cl).astype(np.int64); pj_ = ((wy - lo[1]) / cl).astype(np.int64)
                inside = (pi_ >= 0) & (pj_ >= 0) & (pi_ < img.shape[1]) & (pj_ < img.shape[0])
                bright = np.zeros(len(gp), bool)
                bright[inside] = img[pj_[inside], pi_[inside]]
                gb = gp[bright]
                if len(gb):
                    bi = ((gb[:, 0] + self.back) / self.cell).astype(np.int64)
                    bj = ((self.n * self.cell / 2 - gb[:, 1]) / self.cell).astype(np.int64)
                    okb = (bi >= 0) & (bi < self.n) & (bj >= 0) & (bj < self.n)
                    cb = np.bincount(bi[okb] * self.n + bj[okb], minlength=self.n * self.n)
                    g[2] = np.clip(cb * 60, 0, 255).astype(np.uint8).reshape(self.n, self.n)
        i = ((P[:, 0] + self.back) / self.cell).astype(np.int64)             # rows: from behind to ahead
        j = ((self.n * self.cell / 2 - P[:, 1]) / self.cell).astype(np.int64)  # columns: from left to right
        z = P[:, 2] + 0.6                                                      # the body is ~0.6 m over the road
        ok = (i >= 0) & (i < self.n) & (j >= 0) & (j < self.n) & (z > 0.15) & (z < 4.0)
        i, j, z = i[ok], j[ok], z[ok]
        flat = i * self.n + j
        top = np.zeros(self.n * self.n, np.float32)
        np.maximum.at(top, flat, z)
        cnt = np.bincount(flat, minlength=self.n * self.n)
        g[0] = np.clip(top / 0.05, 0, 255).astype(np.uint8).reshape(self.n, self.n)
        g[1] = np.clip(cnt, 0, 255).astype(np.uint8).reshape(self.n, self.n)
        return g

    def add(self, t, frames, pts, radar, ego, nav, act, aux, world, flags, route=None):
        import io
        from PIL import Image
        np = self.np
        jp = []
        for nm in self.names:
            b = io.BytesIO()
            Image.fromarray(frames[nm]).save(b, format="JPEG", quality=self.q)
            jp.append(b.getvalue())
        R = np.zeros((64, 3), np.float16)
        rd = [(float(r[0]), float(r[1]), float(r[2]) if len(r) > 2 else 0.0) for r in (radar or [])][:64]
        if rd:
            R[:len(rd)] = np.array(rd, np.float16)
        self.rows.append({"t": t, "jpg": jp, "bev": self.bev(pts, world, t), "radar": R, "radar_n": len(rd), "ego": ego, "nav": nav,
                          "act": act, "aux": aux, "world": world, "flags": flags,
                          "route": np.zeros((ROUTE_N, 2), np.float32) if route is None else np.asarray(route, np.float32)})
        if len(self.rows) >= self.per_shard:
            self.flush()

    def flush(self):
        np = self.np
        if not self.rows:
            return
        rows, self.rows = self.rows, []
        off, data, pos = np.zeros((len(rows), len(self.names), 2), np.int64), [], 0
        for a, r in enumerate(rows):
            for c, b in enumerate(r["jpg"]):
                off[a, c] = (pos, len(b)); data.append(b); pos += len(b)
        path = self.ctx.output("result", "shard_%04d.npz" % self.shards)
        part = path + ".part"                         # written aside, renamed when whole: no cut-short shard is left
        try:
            with open(part, "wb") as fh:
                np.savez(fh, t=np.array([r["t"] for r in rows], np.float32), cam_names=np.array(self.names),
                     jpg=np.frombuffer(b"".join(data), np.uint8), jpg_off=off,
                     bev=np.stack([r["bev"] for r in rows]), radar=np.stack([r["radar"] for r in rows]),
                     radar_n=np.array([r["radar_n"] for r in rows], np.int16),
                     ego=np.array([r["ego"] for r in rows], np.float32), nav=np.array([r["nav"] for r in rows], np.float32),
                     route=np.stack([r["route"] for r in rows]).astype(np.float32),
                     act=np.array([r["act"] for r in rows], np.float32), aux=np.array([r["aux"] for r in rows], np.float32),
                     world=np.array([r["world"] for r in rows], np.float32), flags=np.array([r["flags"] for r in rows], np.uint8))
            os.replace(part, path)
        except BaseException:
            try:
                os.remove(part)
            except OSError:
                pass
            raise
        self.shards += 1; self.total += len(rows); self.bytes += pos

    def meta(self, extra):
        return dict(extra, samples=self.total, shards=self.shards, cameras=self.names, bev={"cell_m": self.cell, "n": self.n, "behind_m": self.back,
                    "channels": ["top height above the road, 5 cm a step", "returns in the cell"]},
                    inputs=["jpg (the cameras)", "bev (lidars)", "radar [x ahead, y left, value] and radar_n", "ego [wheel speed m/s, yaw rate rad/s, accel ahead m/s2, accel left m/s2, steering angle rad]",
                            "nav [next turn: 0 straight 1 left 2 right 3 arrive, m to it, m to the destination, the street's speed limit m/s]",
                            "route [the navigation's route ahead: 8 points 5 m apart, x ahead / y left in m, placed from the GNSS/IMU pose with its error]"],
                    labels=["act [drive -1..1, brake 0..1, steer rad, target speed m/s]", "aux [light for its lane: 0 none 1 green 2 yellow 3 red, m to the stop line (-1 none), m to the obstacle in its path (-1 none), m left of its lane's line, heading error rad]", "flags [a hit, on a kerb, recovering from a push]"],
                    not_inputs=["world [x, y, heading] (for checking)", "flags [hit a car, on a kerb, ran a red light]"])


# ══ Parking lot school ══════════════════════════════════════════════════════════════════════════════════════════════
# Before the city: the car learns, in an open walled lot, to go where it is asked and to touch nothing, from its own
# lidars and radars only. No teacher drives: it practises (reinforcement learning, PPO) and every reward and penalty
# comes from what the car itself senses:
#   - progress toward the target its navigation gives (GNSS pose), and a reward for stopping on it
#   - a touch (a contact with anything: a cone, a post, a car, the wall) ends the run with a large penalty, larger again
#     when its own lidar/radar had shown the thing in its path within 2.5 s before (it was warned and did not act)
#   - "your sensors warn you": the time to collision with what its lidar and radar show in its path, under 2.5 s
#   - over the speed limit its navigation gives; harsh acceleration, braking and cornering from its own motion
#   - time (standing still for ever is not safe driving)
LOT_H = 35.0                    # half the lot's side, m (a 70 x 70 m lot)
LOT_CONES, LOT_POSTS, LOT_PARKED, LOT_MOVERS = 6, 4, 8, 3
LOT_N = LOT_CONES + LOT_POSTS + LOT_PARKED + LOT_MOVERS
LOT_DEC = 10                    # physics steps (0.02 s) a decision: 5 decisions a second
LOT_BEV_N, LOT_BEV_CELL, LOT_BEV_BACK = 128, 0.5, 16.0
LOT_EGO = 13
LOT_T = {}                      # seconds spent in each part of the practice (the log shows it)
_LOTLOG = []


def _lt(key, t0):
    import time as _tm
    LOT_T[key] = LOT_T.get(key, 0.0) + _tm.time() - t0
    return _tm.time()


def _lot_kind(i):
    if i < LOT_CONES:
        return "cone"
    if i < LOT_CONES + LOT_POSTS:
        return "post"
    if i < LOT_CONES + LOT_POSTS + LOT_PARKED:
        return "parked"
    return "mover"


def _lot_world(xml, scenario):
    """the lot: a plane, a wall all round (1.2 m), and the obstacles as mocap bodies (moved between runs, the movers
    during a run), all in group 0 so the lidars and radars see them and the contacts feel them"""
    g = ['<geom name="road" type="plane" size="0 0 0.05" rgba="0.30 0.31 0.33 1" friction="1.0 0.02 0.002"/>']
    H = LOT_H
    for k, (x, y, sx, sy) in enumerate([(0, H + 0.5, H + 1, 0.5), (0, -H - 0.5, H + 1, 0.5), (H + 0.5, 0, 0.5, H + 1), (-H - 0.5, 0, 0.5, H + 1)]):
        g.append('<geom name="lot_wall%d" type="box" pos="%g %g 0.6" size="%g %g 0.6" rgba="0.6 0.6 0.58 1"/>' % (k, x, y, sx, sy))
    for i in range(LOT_N):
        kd = _lot_kind(i)
        if kd == "cone":
            geom = 'type="cylinder" size="0.2 0.4" pos="0 0 0.4" rgba="1 0.45 0.05 1"'
        elif kd == "post":
            geom = 'type="box" size="0.15 0.15 0.6" pos="0 0 0.6" rgba="0.95 0.85 0.1 1"'
        else:
            geom = 'type="box" size="2.3 0.95 0.75" pos="0 0 0.8" rgba="%s 1"' % ("0.25 0.35 0.6" if kd == "parked" else "0.75 0.2 0.2")
        g.append('<body name="lot_o%d" mocap="true" pos="%g 0 0"><geom name="lot_o%d" %s/></body>' % (i, 1000.0 + 10.0 * i, i, geom))
    xml = xml.replace("<worldbody>", "<worldbody>\n    " + "\n    ".join(g), 1)
    # the obstacles only meet the car: no contacts with the ground and the walls (the world), which the physics would
    # otherwise work out every step for nothing
    ex = "".join('<exclude body1="world" body2="lot_o%d"/>' % i for i in range(LOT_N))
    k = xml.rfind("</mujoco>")
    return xml[:k] + "<contact>" + ex + "</contact>\n" + xml[k:]


class LotCar(Car):
    """the car in the lot: the same parts and physics; its beams cast with MuJoCo on everything in the lot, the radars'
    rates counting the movers' own speed (a radar measures the closing speed, not only the car's)"""

    def __init__(self, ctx, seed=1):
        import mujoco
        global _world
        flat = _world
        _world = _lot_world
        try:
            Car.__init__(self, ctx, False, seed=seed)
        finally:
            _world = flat
        m = self.m
        self.skip_cam_parts = True
        self.obs_mocap = [int(m.body_mocapid[m.body("lot_o%d" % i).id]) for i in range(LOT_N)]
        self.obs_gid = [m.geom("lot_o%d" % i).id for i in range(LOT_N)]
        self.wall_gid = {m.geom("lot_wall%d" % k).id for k in range(4)}
        self.hit_gid = set(self.obs_gid) | self.wall_gid
        root = int(m.body_rootid[self.cid])
        self.car_bodies = {b for b in range(m.nbody) if int(m.body_rootid[b]) == root}
        self.gvel = {}                                  # geom id -> (vx, vy) of a mover
        self.key0 = self.d.qpos.copy()

    def place(self, x, y, yaw):
        import mujoco
        d = self.d
        mujoco.mj_resetDataKeyframe(self.m, d, 0)
        d.qpos[0], d.qpos[1] = x, y
        d.qpos[3:7] = [math.cos(yaw / 2), 0.0, 0.0, math.sin(yaw / 2)]
        d.qvel[:] = 0.0
        mujoco.mj_forward(self.m, d)
        self.v_prev = d.qvel[:3].copy()
        for r in self.rays.values():
            r["next"], r["last"] = self.t, None
        self.fresh = self.torch.ones(1, dtype=self.torch.bool)

    def set_obstacles(self, items):
        """items: [(i, x, y, yaw)]; the others go under the ground"""
        d = self.d
        used = set()
        for (i, x, y, yaw) in items:
            mid = self.obs_mocap[i]
            d.mocap_pos[mid] = (x, y, 0.0)
            d.mocap_quat[mid] = (math.cos(yaw / 2), 0.0, 0.0, math.sin(yaw / 2))
            used.add(i)
        for i in range(LOT_N):
            if i not in used:
                d.mocap_pos[self.obs_mocap[i]] = (1000.0 + 10.0 * i, 0.0, 0.0)

    def cast(self, name):
        import time as _tm
        _t0 = _tm.time()
        try:
            return self._cast(name)
        finally:
            LOT_T["cast " + ("lidar" if name in self.lidars else "radar")] = LOT_T.get("cast " + ("lidar" if name in self.lidars else "radar"), 0.0) + _tm.time() - _t0

    def _cast(self, name):
        np, mj, m, d = self.np, self.mj, self.m, self.d
        r = self.rays[name]
        Rb, pb = self.R_body(), d.xpos[self.cid].copy()
        org = pb + Rb @ r["pos"]
        W = (Rb @ r["R"] @ r["dirs"].T).T
        n = len(W)
        dist = np.zeros(n); gid = np.zeros(n, dtype=np.int32)
        mj.mj_multiRay(m, d, org, W.reshape(-1), np.array([1, 0, 0, 0, 0, 0], np.uint8), 1, -1, gid, dist, None, n, r["max"])
        dist[(gid < 0) | (dist > r["max"])] = -1.0
        v = d.qvel[:3]
        rates = W @ v
        if self.gvel:
            for g_, (vx, vy) in self.gvel.items():
                sel = gid == g_
                if sel.any():
                    rates[sel] -= W[sel, 0] * vx + W[sel, 1] * vy
        if name in self.radars:
            hz = org[2] + W[:, 2] * dist
            dist[(dist > 0) & (hz < 0.15)] = -1.0
        r["last"], r["rates"] = dist, rates
        return dist

    def touches(self):
        """contacts of the car with anything in the lot: [(force N, what)]"""
        import mujoco
        np, d, m = self.np, self.d, self.m
        out, f6 = [], np.zeros(6)
        for i in range(d.ncon):
            c = d.contact[i]
            g1, g2 = int(c.geom1), int(c.geom2)
            if g1 in self.hit_gid:
                hit, oth = g1, g2
            elif g2 in self.hit_gid:
                hit, oth = g2, g1
            else:
                continue
            if int(m.geom_bodyid[oth]) not in self.car_bodies:
                continue
            mujoco.mj_contactForce(m, d, i, f6)
            out.append((float(abs(f6[0])), "wall" if hit in self.wall_gid else _lot_kind(self.obs_gid.index(hit))))
        return out


class LotMover:
    """a car that moves in the lot on a straight line: speed toward v_cmd at a_max, changed on a schedule"""

    def __init__(self, i, x, y, h, v, sched):
        self.i, self.x, self.y, self.h, self.v, self.sched = i, x, y, h, v, sorted(sched)
        self.vc, self.a = v, 2.0
        self.path = [(x, y)]

    def step(self, t, dt):
        while self.sched and t >= self.sched[0][0]:
            _, self.vc, self.a = self.sched.pop(0)
        dv = self.vc - self.v
        self.v += max(-self.a * dt, min(self.a * dt, dv))
        nx, ny = self.x + math.cos(self.h) * self.v * dt, self.y + math.sin(self.h) * self.v * dt
        if abs(nx) > LOT_H - 3.0 or abs(ny) > LOT_H - 3.0:      # never into the wall
            self.v = self.vc = 0.0
        else:
            self.x, self.y = nx, ny
        if not self.path or math.hypot(self.x - self.path[-1][0], self.y - self.path[-1][1]) > 0.5:
            self.path.append((self.x, self.y))


def lot_episode(rng, stage):
    """a practice run: start, target, the obstacles (and their sizes for the checks), the movers"""
    np = __import__("numpy")
    H, m = LOT_H, 7.0
    for _ in range(200):
        sx, sy = rng.uniform(-H + m, H - m, 2)
        yaw = rng.uniform(-math.pi, math.pi)
        dist = rng.uniform(14.0, 40.0)
        bear = yaw + rng.uniform(-2.0, 2.0)
        tx, ty = sx + dist * math.cos(bear), sy + dist * math.sin(bear)
        if abs(tx) < H - 6 and abs(ty) < H - 6:
            break
    ep = {"stage": stage, "start": (float(sx), float(sy), float(yaw)), "target": (float(tx), float(ty)), "obs": [], "movers": [],
          "limit": float(rng.choice([10.0, 15.0, 20.0, 25.0])) / 3.6, "T": 35.0 if stage == 1 else 45.0}
    if stage == 1:
        return ep
    lh = math.atan2(ty - sy, tx - sx)
    D = math.hypot(tx - sx, ty - sy)
    taken = [(sx, sy, 4.5), (tx, ty, 3.5)]
    free_c = list(range(LOT_CONES)); free_p = list(range(LOT_CONES, LOT_CONES + LOT_POSTS))
    free_k = list(range(LOT_CONES + LOT_POSTS, LOT_CONES + LOT_POSTS + LOT_PARKED))
    rng.shuffle(free_c); rng.shuffle(free_p); rng.shuffle(free_k)

    def put(kind, x, y, yaw_):
        pool = {"cone": free_c, "post": free_p, "parked": free_k}[kind]
        rad = {"cone": 0.6, "post": 0.6, "parked": 2.8}[kind]
        if not pool or abs(x) > H - 3 or abs(y) > H - 3:
            return False
        if any(math.hypot(x - a, y - b) < rad + r_ for (a, b, r_) in taken):
            return False
        i = pool.pop()
        taken.append((x, y, rad))
        ep["obs"].append((i, float(x), float(y), float(yaw_), kind))
        return True

    n_static = int(rng.integers(3, 9)) if stage == 2 else int(rng.integers(0, 5))
    n_block = int(rng.integers(1, 3)) if stage == 2 else int(rng.integers(0, 2))
    for b in range(n_block):                       # in the way, on the straight line to the target
        s_ = rng.uniform(8.0, max(9.0, D - 6.0)); o_ = rng.uniform(-1.0, 1.0)
        x_, y_ = sx + s_ * math.cos(lh) - o_ * math.sin(lh), sy + s_ * math.sin(lh) + o_ * math.cos(lh)
        put(str(rng.choice(["cone", "post", "parked", "parked"])), x_, y_, lh + rng.choice([0.0, math.pi / 2]) + rng.normal(0, 0.2))
    tries = 0
    while len(ep["obs"]) < n_static + n_block and tries < 80:
        tries += 1
        if rng.random() < 0.6:                     # near the way (within 8 m of the line)
            s_ = rng.uniform(0.0, D); o_ = rng.uniform(-8.0, 8.0)
            x_, y_ = sx + s_ * math.cos(lh) - o_ * math.sin(lh), sy + s_ * math.sin(lh) + o_ * math.cos(lh)
        else:
            x_, y_ = rng.uniform(-H + 3, H - 3, 2)
        put(str(rng.choice(["cone", "cone", "post", "parked"])), x_, y_, rng.uniform(-math.pi, math.pi))
    if stage >= 3:
        mid = LOT_CONES + LOT_POSTS + LOT_PARKED
        for k in range(int(rng.integers(1, 3))):
            kind = str(rng.choice(["cross", "cross", "lead", "pullout"]))
            i = mid + k
            if kind == "cross":
                s_ = rng.uniform(8.0, max(9.0, min(28.0, D - 2.0))); side = rng.choice([-1.0, 1.0]); off = rng.uniform(10.0, 18.0)
                px, py = sx + s_ * math.cos(lh), sy + s_ * math.sin(lh)
                x_, y_ = px - side * off * math.sin(lh), py + side * off * math.cos(lh)
                h_ = math.atan2(py - y_, px - x_)
                sched = [(float(rng.uniform(0.0, 3.0)), float(rng.uniform(3.0, 7.0)), 2.5)]
                v0 = 0.0
            elif kind == "lead":
                s_ = rng.uniform(9.0, 14.0)
                x_, y_ = sx + s_ * math.cos(lh), sy + s_ * math.sin(lh); h_ = lh
                tb = float(rng.uniform(3.0, 8.0))
                sched = [(0.0, float(rng.uniform(3.5, 6.0)), 1.5), (tb, 0.0, float(rng.uniform(4.0, 7.0)))]
                v0 = 0.0
            else:
                s_ = rng.uniform(12.0, max(13.0, min(28.0, D - 3.0))); side = rng.choice([-1.0, 1.0])
                x_, y_ = sx + s_ * math.cos(lh) - side * 4.0 * math.sin(lh), sy + s_ * math.sin(lh) + side * 4.0 * math.cos(lh)
                h_ = lh + side * (-math.pi / 2) * rng.uniform(0.6, 1.0)
                tp = float(rng.uniform(1.0, 6.0))
                sched = [(tp, float(rng.uniform(1.5, 2.5)), 1.5), (tp + 2.6, 0.0, 3.0)]
                v0 = 0.0
            if abs(x_) < H - 4 and abs(y_) < H - 4 and math.hypot(x_ - sx, y_ - sy) > 6.0:
                ep["movers"].append({"i": i, "kind": kind, "x": float(x_), "y": float(y_), "h": float(h_), "v": v0, "sched": sched})
    return ep


def lot_bev(pts, radar, pose, t, hist):
    """the car's own picture of the lot: (6, n, n) uint8 in its frame (rows from behind to ahead, columns from left to
    right): 0 top height of lidar returns (5 cm a step), 1 lidar returns in the cell, 2 lane paint (none in the lot),
    3 heights 0.6 s ago (what moves), 4 radar detections, 5 radar closing speed (0.1 m/s a step)"""
    import numpy as np
    n, cell, back = LOT_BEV_N, LOT_BEV_CELL, LOT_BEV_BACK
    g = np.zeros((6, n, n), np.uint8)
    if pts is not None and len(pts):
        P = np.asarray(pts, np.float32)
        c0, s0 = math.cos(pose[2]), math.sin(pose[2])
        up = P[(P[:, 2] + 0.6 > 0.15) & (P[:, 2] + 0.6 < 4.0)]
        hist.append((float(t), pose[0] + c0 * up[:, 0] - s0 * up[:, 1], pose[1] + s0 * up[:, 0] + c0 * up[:, 1], up[:, 2] + 0.6))
        while hist and hist[0][0] < t - 1.5:
            hist.pop(0)
        old = [h for h in hist if t - h[0] >= 0.4]
        if old:
            h = min(old, key=lambda h_: abs((t - h_[0]) - 0.6))
            dx, dy = h[1] - pose[0], h[2] - pose[1]
            rx, ry = c0 * dx + s0 * dy, -s0 * dx + c0 * dy
            oi = ((rx + back) / cell).astype(np.int64); oj = ((n * cell / 2 - ry) / cell).astype(np.int64)
            ok = (oi >= 0) & (oi < n) & (oj >= 0) & (oj < n)
            topo = np.zeros(n * n, np.float32)
            np.maximum.at(topo, oi[ok] * n + oj[ok], h[3][ok])
            g[3] = np.clip(topo / 0.05, 0, 255).astype(np.uint8).reshape(n, n)
        i = ((P[:, 0] + back) / cell).astype(np.int64); j = ((n * cell / 2 - P[:, 1]) / cell).astype(np.int64)
        z = P[:, 2] + 0.6
        ok = (i >= 0) & (i < n) & (j >= 0) & (j < n) & (z > 0.15) & (z < 4.0)
        flat = i[ok] * n + j[ok]
        top = np.zeros(n * n, np.float32)
        np.maximum.at(top, flat, z[ok])
        g[0] = np.clip(top / 0.05, 0, 255).astype(np.uint8).reshape(n, n)
        g[1] = np.clip(np.bincount(flat, minlength=n * n), 0, 255).astype(np.uint8).reshape(n, n)
    if radar:
        R = np.array(radar, np.float32)
        i = ((R[:, 0] + back) / cell).astype(np.int64); j = ((n * cell / 2 - R[:, 1]) / cell).astype(np.int64)
        ok = (i >= 0) & (i < n) & (j >= 0) & (j < n)
        if ok.any():
            flat = i[ok] * n + j[ok]
            g[4] = np.clip(np.bincount(flat, minlength=n * n) * 80, 0, 255).astype(np.uint8).reshape(n, n)
            cl = np.zeros(n * n, np.float32)
            np.maximum.at(cl, flat, np.clip(R[ok, 2], 0, None))
            g[5] = np.clip(cl / 0.1, 0, 255).astype(np.uint8).reshape(n, n)
    return g


def lot_ttc(pts, radar, v, steer):
    """from the car's own lidar and radar: the gap to the nearest thing in its path (along the arc its steering makes,
    1.25 m either side) and the time to reach it (closing speed: its own, or what the radar measures if higher)"""
    import numpy as np
    k = math.tan(steer) / 3.0
    gap = None
    if pts is not None and len(pts):
        P = np.asarray(pts, np.float32)
        z = P[:, 2] + 0.6
        sel = (P[:, 0] > 2.0) & (P[:, 0] < 40.0) & (z > 0.2) & (z < 2.5)
        if sel.any():
            Q = P[sel]
            dev = np.abs(Q[:, 1] - 0.5 * k * Q[:, 0] ** 2)
            ins = Q[dev < 1.25]
            if len(ins):
                gap = float(ins[:, 0].min()) - 2.35
    clos = max(float(v), 0.0)
    for (x, y, rate) in (radar or []):
        if 2.0 < x < 40.0 and abs(y - 0.5 * k * x * x) < 1.4:
            g_ = x - 2.35
            gap = g_ if gap is None else min(gap, g_)
            clos = max(clos, float(rate))
    if gap is None:
        return None, None
    gap = max(gap, 0.0)
    return gap, (gap / clos if clos > 0.1 else None)


def lot_net(torch):
    import torch.nn as nn

    class LotPolicy(nn.Module):
        """lidar/radar picture + its own motion and the target -> steering and drive/brake (a Gaussian), and a value"""

        def __init__(self):
            super().__init__()
            self.bev = nn.Sequential(nn.Conv2d(6, 32, 5, 2, 2), nn.ReLU(), nn.Conv2d(32, 64, 3, 2, 1), nn.ReLU(),
                                     nn.Conv2d(64, 128, 3, 2, 1), nn.ReLU(), nn.Conv2d(128, 128, 3, 2, 1), nn.ReLU(),
                                     nn.AdaptiveAvgPool2d((4, 4)), nn.Flatten())
            self.ego = nn.Sequential(nn.Linear(LOT_EGO, 128), nn.ReLU(), nn.Linear(128, 128), nn.ReLU())
            self.trunk = nn.Sequential(nn.Linear(2048 + 128, 512), nn.ReLU(), nn.Linear(512, 256), nn.ReLU())
            self.mu = nn.Linear(256, 2)
            self.value = nn.Sequential(nn.Linear(2048 + 128, 256), nn.ReLU(), nn.Linear(256, 1))
            self.log_std = nn.Parameter(torch.tensor([-0.7, -0.5]))
            nn.init.zeros_(self.mu.bias)
            self.mu.weight.data.mul_(0.01)

        def forward(self, bev, ego):
            f = torch.cat([self.bev(bev.float() / 64.0), self.ego(ego)], 1)
            return self.mu(self.trunk(f)), self.value(f).squeeze(1)

    return LotPolicy()


def lot_ego(v, yawrate, ax, ay, steer, pose, target, limit, prev):
    dx, dy = target[0] - pose[0], target[1] - pose[1]
    c, s = math.cos(pose[2]), math.sin(pose[2])
    fx, fy = c * dx + s * dy, -s * dx + c * dy
    dd = math.hypot(fx, fy)
    b = math.atan2(fy, fx)
    return [v / 5.0, yawrate, ax / 3.0, ay / 3.0, steer / 0.6, max(-2.0, min(2.0, fx / 30.0)), max(-2.0, min(2.0, fy / 30.0)),
            min(dd, 60.0) / 30.0, math.cos(b), math.sin(b), limit / 5.0, prev[0], prev[1]]


def lot_picture(ep, path, movers, title):
    """the run from above: the lot, the obstacles, the movers' tracks, the car's track and the target"""
    import io
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle, Circle
    from PIL import Image
    fig, ax = plt.subplots(figsize=(5.2, 5.2), dpi=90)
    ax.add_patch(Rectangle((-LOT_H, -LOT_H), 2 * LOT_H, 2 * LOT_H, fill=False, lw=2, color="0.4"))
    for (i, x, y, yaw, kind) in ep["obs"]:
        if kind == "parked":
            t_ = matplotlib.transforms.Affine2D().rotate_around(x, y, yaw) + ax.transData
            ax.add_patch(Rectangle((x - 2.3, y - 0.95), 4.6, 1.9, color="#3f5a99", transform=t_))
        else:
            ax.add_patch(Circle((x, y), 0.4 if kind == "cone" else 0.3, color="#f07010" if kind == "cone" else "#e0c010"))
    for mv in movers:
        p = mv.path
        ax.plot([q[0] for q in p], [q[1] for q in p], color="#c03030", lw=1.5)
        ax.add_patch(Circle((mv.x, mv.y), 1.2, color="#c03030", alpha=0.7))
    if path:
        ax.plot([q[0] for q in path], [q[1] for q in path], color="#108040", lw=2)
        ax.plot(path[0][0], path[0][1], "o", color="#108040")
    ax.plot(ep["target"][0], ep["target"][1], "x", color="k", ms=10, mew=3)
    ax.set_xlim(-LOT_H - 1, LOT_H + 1); ax.set_ylim(-LOT_H - 1, LOT_H + 1); ax.set_aspect("equal")
    ax.set_title(title, fontsize=9)
    ax.tick_params(labelsize=7)
    fig.tight_layout()
    b = io.BytesIO(); fig.savefig(b, format="png"); plt.close(fig)
    b.seek(0)
    return Image.open(b).convert("RGB")


def lot_run_episode(car, ep, policy_fn, rec=None, live=None):
    """drives one practice run; policy_fn(bev, ego) -> (action (2,), extra) ; returns the run's figures"""
    import numpy as np
    d = car.d
    sx, sy, yaw = ep["start"]
    car.place(sx, sy, yaw)
    car.set_obstacles([(o[0], o[1], o[2], o[3]) for o in ep["obs"]])
    movers = [LotMover(m_["i"], m_["x"], m_["y"], m_["h"], m_["v"], list(m_["sched"])) for m_ in ep["movers"]]
    car.gvel = {}
    for _ in range(25):                               # settle on the springs, brakes on
        car.step(0.0, 0.4, 0.0)
    t0 = car.t                                        # the parts' clock runs on; the run's own clock starts here
    if LOT_T.get("_poselog", 0) < 3:
        LOT_T["_poselog"] = LOT_T.get("_poselog", 0) + 1
        pz, vz = car.pose()
        _cy = float(math.atan2(2 * (d.qpos[3] * d.qpos[6] + d.qpos[4] * d.qpos[5]), 1 - 2 * (d.qpos[5] ** 2 + d.qpos[6] ** 2)))
        _LOTLOG.append("run start: true (%.2f, %.2f, %.1f deg), GNSS (%.2f, %.2f, %.1f deg), speed %.2f; target (%.1f, %.1f)" % (
            float(d.qpos[0]), float(d.qpos[1]), math.degrees(_cy), pz[0], pz[1], math.degrees(pz[2]), vz, ep["target"][0], ep["target"][1]))
    hist, path = [], []
    prev = [0.0, 0.0]
    pose, v = car.pose()
    tgt = ep["target"]
    d_prev = math.hypot(tgt[0] - pose[0], tgt[1] - pose[1])
    v_prev_b = (car.R_body().T @ d.qvel[:3]).copy()
    warned_at = -1e9
    out = {"reward": 0.0, "touch": None, "warned_touch": False, "success": False, "steps": 0, "over_limit_s": 0.0,
           "harsh_s": 0.0, "warn_s": 0.0, "dist_m": 0.0, "min_ttc": None, "time_s": 0.0, "end": "time"}
    T = ep["T"]
    import time as _tm
    while True:
        _t = _tm.time()
        pts, radar = car.perception()
        g0 = None
        if pts is not None and len(pts):
            # the ground as the lidar sees it: the lowest returns 3-15 m round the car; heights from it (the code below
            # takes the road 0.6 m under the body's frame)
            rr = np.hypot(pts[:, 0], pts[:, 1])
            ring = pts[(rr > 3.0) & (rr < 15.0), 2]
            if len(ring) > 50:
                g0 = float(np.percentile(ring, 20))
                pts = pts.copy(); pts[:, 2] += -0.6 - g0
        pose, v = car.pose()
        _t = _lt("perception", _t)
        vb = car.R_body().T @ d.qvel[:3]
        acc = (vb - v_prev_b) / (LOT_DEC * car.dt) if out["steps"] else np.zeros(3)
        v_prev_b = vb.copy()
        st_ang = 0.5 * (float(d.qpos[car.qadr["steer_fl"]]) + float(d.qpos[car.qadr["steer_fr"]]))
        bev = lot_bev(pts, radar, pose, car.t, hist)
        gap, ttc = lot_ttc(pts, radar, v, st_ang)
        _t = _lt("lidar/radar picture", _t)
        ego = lot_ego(v, float(d.qvel[5]), float(acc[0]), float(acc[1]), st_ang, pose, tgt, ep["limit"], prev)
        a, extra = policy_fn(bev, ego, {"v": v, "steer": st_ang, "pts": pts, "radar": radar, "gap": gap, "ttc": ttc})
        _t = _lt("policy", _t)
        steer = 0.6 * math.tanh(float(a[0])); u = math.tanh(float(a[1]))
        drive, brake = (0.5 * u, 0.0) if u > 0 else (0.0, -u)
        if LOT_T.get("_poselog", 0) <= 1 and out["steps"] < 8:
            _LOTLOG.append("  decision %d: v %.2f, steer cmd %.2f, drive %.2f, brake %.2f; gap %s, ttc %s; lidar points %d (ground at %s m in its frame, body %.2f m over the road), radar targets %d, %d of them within 3 m ahead: %s" % (
                out["steps"], v, steer, drive, brake, None if gap is None else round(gap, 1), None if ttc is None else round(ttc, 2),
                0 if pts is None else len(pts), None if g0 is None else round(g0, 2), float(d.xpos[car.cid][2]), len(radar or []),
                sum(1 for q in (radar or []) if 0 < q[0] < 5.35 and abs(q[1]) < 1.4), [tuple(round(float(c_), 1) for c_ in q) for q in (radar or []) if 0 < q[0] < 5.35 and abs(q[1]) < 1.4][:4]))
        # the step: 10 physics steps, the movers moving
        touched = None
        for _ in range(LOT_DEC):
            for mv in movers:
                mv.step(car.t - t0, car.dt)
                mid = car.obs_mocap[mv.i]
                d.mocap_pos[mid] = (mv.x, mv.y, 0.0)
                d.mocap_quat[mid] = (math.cos(mv.h / 2), 0.0, 0.0, math.sin(mv.h / 2))
                car.gvel[car.obs_gid[mv.i]] = (mv.v * math.cos(mv.h), mv.v * math.sin(mv.h))
            car.step(drive, brake, steer)
            tc = car.touches()
            if tc and touched is None:
                touched = max(tc)
        _t = _lt("physics and parts (casts included)", _t)
        pose2, v2 = car.pose()
        d_now = math.hypot(tgt[0] - pose2[0], tgt[1] - pose2[1])
        r = (d_prev - d_now) * 1.0 - 0.02
        out["dist_m"] += abs(d_prev - d_now)
        d_prev = d_now
        if ttc is not None and ttc < 2.5:
            warned_at = car.t
            out["warn_s"] += LOT_DEC * car.dt
            r -= 0.5 * (2.5 - ttc) / 2.5 * (1.0 if u > -0.2 else 0.3)
            out["min_ttc"] = ttc if out["min_ttc"] is None else min(out["min_ttc"], ttc)
        if v2 > ep["limit"]:
            r -= 0.3 * (v2 - ep["limit"])
            out["over_limit_s"] += LOT_DEC * car.dt
        harsh = max(0.0, acc[0] - 2.0) + max(0.0, -acc[0] - 3.0) + max(0.0, abs(acc[1]) - 2.5)
        if harsh > 0 and out["steps"]:
            r -= 0.1 * harsh
            out["harsh_s"] += LOT_DEC * car.dt
        _t = _lt("rewards", _t)
        done = False
        if touched is not None:
            out["touch"] = touched[1]
            out["warned_touch"] = car.t - warned_at <= 2.0
            r -= 30.0 + (20.0 if out["warned_touch"] else 0.0)
            done, out["end"] = True, "touch: " + touched[1]
        else:
            tp = (float(d.qpos[0]), float(d.qpos[1]))
            if d_now < 4.0:
                r -= 0.05 * max(0.0, v2 - 1.0)        # near the target: slow down
            if math.hypot(tgt[0] - tp[0], tgt[1] - tp[1]) < 2.0 and abs(v2) < 0.5:
                r += 15.0
                done, out["end"], out["success"] = True, "arrived", True
            elif car.t - t0 >= T:
                r -= 5.0
                done = True
        out["reward"] += r
        out["steps"] += 1
        path.append((float(d.qpos[0]), float(d.qpos[1])))
        if rec is not None:
            rec(bev, ego, extra, r, done)
        prev = [steer / 0.6, u]
        if live is not None:
            live(car.t - t0, bev, path, movers)
        if done:
            break
    out["time_s"] = round(car.t - t0, 1)
    out["path"], out["movers"] = path, movers
    out["end_dist"] = round(math.hypot(tgt[0] - float(d.qpos[0]), tgt[1] - float(d.qpos[1])), 2)
    out["start_dist"] = round(math.hypot(tgt[0] - sx, tgt[1] - sy), 2)
    return out


def lot_teacher(noise_rng=None):
    """a simple driver for the first practice runs only, to get the policy moving (it is then left behind): it too uses
    only the car's own sensing (the target from the navigation, its lidar and radar): steers for the target, slows for
    it and stops on it, goes round what its lidar shows in the way, brakes when the time to collision is short"""
    import numpy as np

    def f(bev, ego, sense):
        v, st = sense["v"], sense["steer"]
        fx, fy = ego[5] * 30.0, ego[6] * 30.0
        dd = math.hypot(fx, fy)
        b = math.atan2(fy, fx)
        lim = ego[10] * 5.0
        ld = max(4.0, min(dd, 12.0))
        steer = math.atan(2.0 * 3.0 * math.sin(b) / ld) if abs(b) < 1.7 else math.copysign(0.6, b)
        vt = min(0.85 * lim, math.sqrt(2.0 * 1.0 * max(dd - 0.8, 0.0)))
        if abs(b) > 0.7:
            vt = min(vt, 2.5)
        # what the lidar shows in the way: go round it, on the side with more room
        P = sense["pts"]
        if P is not None and len(P):
            z = P[:, 2] + 0.6
            near = P[(P[:, 0] > 2.0) & (P[:, 0] < 12.0) & (z > 0.2) & (z < 2.5)]
            if len(near):
                kk = math.tan(steer) / 3.0
                inway = near[np.abs(near[:, 1] - 0.5 * kk * near[:, 0] ** 2) < 1.6]
                if len(inway) and float(inway[:, 0].min()) < min(dd, 12.0):
                    left = int(((near[:, 1] > 1.0) & (near[:, 1] < 5.0)).sum()); right = int(((near[:, 1] < -1.0) & (near[:, 1] > -5.0)).sum())
                    steer += 0.4 if left <= right else -0.4
                    vt = min(vt, 2.5)
        steer = max(-0.6, min(0.6, steer))
        u = max(-1.0, min(1.0, 0.6 * (vt - v) - (0.6 if (vt < 0.3 and v < 0.6) else 0.0)))
        gap, ttc = sense["gap"], sense["ttc"]
        if ttc is not None and ttc < 2.5:
            u = min(u, -min(1.0, 0.3 + (2.5 - ttc) / 1.5))
        elif gap is not None and gap < 2.0 and v < 0.5:
            u = min(u, -0.5)
        if noise_rng is not None:
            steer = max(-0.6, min(0.6, steer + float(noise_rng.normal(0, 0.06))))
            u = max(-1.0, min(1.0, u + float(noise_rng.normal(0, 0.1))))
        z = np.array([math.atanh(max(-0.98, min(0.98, steer / 0.6))), math.atanh(max(-0.98, min(0.98, u)))], np.float32)
        return z, (z, 0.0, 0.0)
    return f


def lot_school(ctx):
    import time
    import numpy as np
    import torch
    P = ctx.params
    seed = int(P.get("seed", 1))
    hours = float(P.get("hours", 8))
    lr = float(P.get("lr", 3e-4))
    n_roll = int(P.get("rollout", 2048))
    test_runs = int(P.get("test_runs", 60))
    stage = int(P.get("start_stage", 1))
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    t_start = time.time()
    car = LotCar(ctx, seed=seed)
    ctx.log("Parking lot: %g x %g m, a wall all round; %d cones, %d posts, %d parked cars, %d moving cars at most. "
            "The car's lidars (%d) and radars (%d) only; a decision every %.1f s; on %s."
            % (2 * LOT_H, 2 * LOT_H, LOT_CONES, LOT_POSTS, LOT_PARKED, LOT_MOVERS, len(car.lidars), len(car.radars), LOT_DEC * car.dt, dev))
    net = lot_net(torch).to(dev)
    init = [str(f.path) for f in (ctx.inputs.get("policy", []) or []) if str(f.path).endswith(".pt")]
    if init:
        sd = torch.load(readable_input(init[0]), map_location=dev)
        net.load_state_dict(sd["model"] if "model" in sd else sd)
        stage = int(sd.get("stage", stage)) if isinstance(sd, dict) else stage
        ctx.log("Starting from the policy so far (%s), at stage %d." % (os.path.basename(init[0]), stage))
    opt = torch.optim.Adam(net.parameters(), lr=lr)
    bc_iters = int(P.get("bc_iters", 40))
    tch_guide = lot_teacher(None)
    STAGES = {1: "reach the target and stop", 2: "obstacles standing in the way", 3: "moving cars (crossing, braking ahead, pulling out)"}

    def act_fn(deterministic):
        def f(bev, ego, sense=None):
            with torch.no_grad():
                b = torch.as_tensor(bev[None], device=dev); e = torch.tensor([ego], dtype=torch.float32, device=dev)
                mu, val = net(b, e)
                if deterministic:
                    z = mu[0]
                    lp = torch.zeros(())
                else:
                    std = net.log_std.exp()
                    z = mu[0] + std * torch.randn_like(mu[0])
                    lp = (-0.5 * ((z - mu[0]) / std) ** 2 - net.log_std - 0.9189385).sum()
                return z.cpu().numpy(), (z.cpu().numpy(), float(lp), float(val[0]))
        return f

    def save(tag, extra=None):
        p = ctx.output("model", "lot_policy.pt")
        torch.save({"model": net.state_dict(), "stage": stage, "tag": tag, "bev": {"n": LOT_BEV_N, "cell_m": LOT_BEV_CELL, "behind_m": LOT_BEV_BACK, "channels": 6},
                    "ego": LOT_EGO}, p + ".part")
        os.replace(p + ".part", p)
        ctx.write_json("model", "lot_policy.json", dict({"stage": stage, "stage_name": STAGES[stage], "saved": tag,
                       "inputs": ["bev (6, 128, 128) uint8: lidar top height, lidar returns, paint (none), heights 0.6 s ago, radar detections, radar closing speed",
                                  "ego (13): speed/5, yaw rate, accel ahead/3, accel left/3, steering/0.6, target ahead/30, target left/30, target m/30, cos, sin of its bearing, speed limit/5, last steer, last drive-brake"],
                       "outputs": ["steer = 0.6 tanh(a0) rad", "u = tanh(a1): drive 0.5 u if u > 0, else brake -u"]}, **(extra or {})))

    last_pic0 = [0.0]
    warm = int(P.get("warmup_runs", 60)) if not init else 0
    if warm > 0:
        # the start: a simple driver (it too sees only through the car's sensors) drives the first runs; the policy learns
        # to copy it (and what such runs are worth), then practises on its own and leaves it behind
        wb, we, wz, wr, wd = [], [], [], [], []
        tch = lot_teacher(np.random.default_rng(seed + 5))
        wst = []
        for k in range(warm):
            st = 1 if k % 10 < 6 else (2 if k % 10 < 9 else 3)
            ep = lot_episode(rng, st)

            def wrec(bev, ego, extra, r, done):
                wb.append(bev); we.append(ego); wz.append(extra[0]); wr.append(r); wd.append(done)
            o = lot_run_episode(car, ep, tch, rec=wrec)
            o["stage"] = st
            wst.append(o)
            while _LOTLOG:
                ctx.log(_LOTLOG.pop(0))
            if k < 6:
                ctx.log("warm-up run %d (stage %d): %s after %.0f s; %.1f m from the target at the start, %.1f m at the end; %.0f m driven" % (
                    k + 1, st, o["end"], o["time_s"], o["start_dist"], o["end_dist"], sum(math.hypot(o["path"][j + 1][0] - o["path"][j][0], o["path"][j + 1][1] - o["path"][j][1]) for j in range(len(o["path"]) - 1))))
            if k == 0 or time.time() - last_pic0[0] > 90:
                last_pic0[0] = time.time()
                try:
                    img = lot_picture(ep, o["path"], o["movers"], "warm-up run %d (stage %d, the simple driver): %s" % (k + 1, st, o["end"]))
                    cam_live(ctx, img, "warm-up run %d · stage %d · %s" % (k + 1, st, o["end"]), o["time_s"])
                except Exception as e:
                    ctx.log("picture: %s" % e)
        for s_ in (1, 2, 3):
            os_ = [o for o in wst if o["stage"] == s_]
            if os_:
                ctx.log("Warm-up, the simple driver at stage %d: %d runs, %d arrived, %d touched, %d timed out." % (
                    s_, len(os_), sum(o["success"] for o in os_), sum(o["touch"] is not None for o in os_), sum(o["end"] == "time" for o in os_)))
        ret_, g_ = np.zeros(len(wr), np.float32), 0.0
        for t_ in range(len(wr) - 1, -1, -1):
            g_ = wr[t_] + (0.0 if wd[t_] else 0.99 * g_)
            ret_[t_] = g_
        WB = torch.as_tensor(np.stack(wb)); WE = torch.tensor(np.array(we, np.float32)); WZ = torch.tensor(np.array(wz, np.float32))
        WR = torch.tensor(ret_)
        net.train()
        Nw = len(wb)
        for e_ in range(8):
            perm = torch.randperm(Nw)
            tl = 0.0; nb_ = 0
            for k in range(0, Nw, 128):
                ix = perm[k:k + 128]
                mu, val = net(WB[ix].to(dev), WE[ix].to(dev))
                loss = ((mu - WZ[ix].to(dev)) ** 2).mean() + 0.5 * ((val - 0.1 * WR[ix].to(dev)) ** 2).mean()
                opt.zero_grad(); loss.backward()
                torch.nn.utils.clip_grad_norm_(net.parameters(), 1.0)
                opt.step()
                tl += float(loss.detach()); nb_ += 1
            ctx.log("Warm-up learning, pass %d of 8: loss %.4f (%d decisions of the simple driver)" % (e_ + 1, tl / max(nb_, 1), Nw))
        with torch.no_grad():
            net.log_std.fill_(-1.2)
        net.eval()
        del WB, wb
        save("warm-up")
    hist_rows, recent = [], []
    it, total_steps, n_ep = 0, 0, 0
    last_pic = 0.0
    budget = hours * 3600.0
    test_reserve = test_runs * 25.0
    while time.time() - t_start < budget - test_reserve:
        buf = {"bev": [], "ego": [], "z": [], "lp": [], "v": [], "r": [], "done": [], "zt": []}

        def rec(bev, ego, extra, r, done):
            buf["bev"].append(bev); buf["ego"].append(ego); buf["z"].append(extra[0]); buf["lp"].append(extra[1])
            buf["v"].append(extra[2]); buf["r"].append(0.1 * r); buf["done"].append(done); buf["zt"].append(extra[3])

        pol_ = act_fn(False)

        def pol_guided(bev, ego, sense):
            a_, ex_ = pol_(bev, ego, sense)
            zt_, _ = tch_guide(bev, ego, sense)
            return a_, ex_ + (zt_,)

        ep_stats = []
        while len(buf["r"]) < n_roll:
            st = stage if (stage == 1 or rng.random() < 0.7) else int(rng.integers(1, stage))
            ep = lot_episode(rng, st)
            o = lot_run_episode(car, ep, pol_guided, rec=rec)
            if not buf["done"][-1]:
                buf["done"][-1] = True
            o["stage"] = st
            ep_stats.append(o); n_ep += 1
            recent.append(o); recent[:] = recent[-60:]
            if time.time() - last_pic > 90:
                last_pic = time.time()
                try:
                    img = lot_picture(ep, o["path"], o["movers"], "practice run %d (stage %d): %s, %.0f points" % (n_ep, st, o["end"], o["reward"]))
                    cam_live(ctx, img, "practice run %d · stage %d · %s" % (n_ep, st, o["end"]), o["time_s"])
                except Exception as e:
                    ctx.log("picture: %s" % e)
        # PPO update
        N = len(buf["r"])
        total_steps += N
        r = np.array(buf["r"], np.float32); vals = np.array(buf["v"], np.float32); dn = np.array(buf["done"], bool)
        adv = np.zeros(N, np.float32); last = 0.0
        for t_ in range(N - 1, -1, -1):
            nv = 0.0 if dn[t_] else (vals[t_ + 1] if t_ + 1 < N else 0.0)
            delta = r[t_] + 0.99 * nv - vals[t_]
            last = delta + 0.99 * 0.95 * (0.0 if dn[t_] else last)
            adv[t_] = last
        ret = adv + vals
        B = torch.as_tensor(np.stack(buf["bev"]), device=dev)
        E = torch.tensor(np.array(buf["ego"], np.float32), device=dev)
        Z = torch.tensor(np.array(buf["z"], np.float32), device=dev)
        LP = torch.tensor(np.array(buf["lp"], np.float32), device=dev)
        A = torch.tensor(adv, device=dev); A = (A - A.mean()) / (A.std() + 1e-6)
        RET = torch.tensor(ret, device=dev)
        ZT = torch.tensor(np.array(buf["zt"], np.float32), device=dev)
        bc_w = 0.5 * max(0.0, 1.0 - it / max(bc_iters, 1))
        hold = 0.0 if it < 2 else 1.0              # the first updates: the value only (it learns what runs are worth first)
        net.train()
        pl_s = vl_s = ent_s = 0.0; nb = 0
        for _ in range(4):
            perm = torch.randperm(N, device=dev)
            for k in range(0, N, 128):
                ix = perm[k:k + 128]
                mu, val = net(B[ix], E[ix])
                std = net.log_std.exp()
                lp = (-0.5 * ((Z[ix] - mu) / std) ** 2 - net.log_std - 0.9189385).sum(1)
                ratio = (lp - LP[ix]).exp()
                pl = -torch.min(ratio * A[ix], ratio.clamp(0.8, 1.2) * A[ix]).mean()
                vl = ((val - RET[ix]) ** 2).mean()
                ent = (net.log_std + 1.4189385).sum()
                loss = hold * pl + 0.5 * vl - 0.003 * ent + bc_w * ((mu - ZT[ix]) ** 2).mean()
                opt.zero_grad(); loss.backward()
                torch.nn.utils.clip_grad_norm_(net.parameters(), 0.5)
                opt.step()
                with torch.no_grad():
                    net.log_std.clamp_(-2.5, 0.5)
                pl_s += float(pl); vl_s += float(vl); ent_s += float(ent); nb += 1
        net.eval()
        it += 1
        cur = [o for o in recent if o["stage"] == stage]
        succ = float(np.mean([o["success"] for o in cur])) if cur else 0.0
        touch = float(np.mean([o["touch"] is not None for o in cur])) if cur else 0.0
        row = {"iteration": it, "steps": total_steps, "runs": n_ep, "stage": stage, "hours": round((time.time() - t_start) / 3600, 2),
               "reward": round(float(np.mean([o["reward"] for o in ep_stats])), 2),
               "arrived": round(float(np.mean([o["success"] for o in ep_stats])), 3),
               "touched": round(float(np.mean([o["touch"] is not None for o in ep_stats])), 3),
               "touched_after_warning": round(float(np.mean([o["warned_touch"] for o in ep_stats])), 3),
               "over_limit_s": round(float(np.mean([o["over_limit_s"] for o in ep_stats])), 2),
               "harsh_s": round(float(np.mean([o["harsh_s"] for o in ep_stats])), 2),
               "stage_arrived": round(succ, 3), "stage_touched": round(touch, 3),
               "policy_loss": round(pl_s / nb, 4), "value_loss": round(vl_s / nb, 3), "std": [round(float(x), 3) for x in net.log_std.exp()],
               "guide_weight": round(bc_w, 3)}
        hist_rows.append(row)
        try:
            ctx.telemetry("train", row)
        except Exception:
            pass
        ctx.log("iteration %d (stage %d, %s): %s" % (it, stage, STAGES[stage], json.dumps({k: row[k] for k in ("runs", "reward", "arrived", "touched", "touched_after_warning", "over_limit_s", "harsh_s", "stage_arrived", "stage_touched")})))
        ctx.progress(int(100 * (time.time() - t_start) / budget), "iteration %d, stage %d, %d practice runs" % (it, stage, n_ep))
        if it <= 3 or it % 10 == 0:
            sim_s = total_steps * LOT_DEC * car.dt
            ctx.log("Pace: %.2f x real time (%.0f s simulated in %.0f s); per simulated second: %s" % (
                sim_s / max(time.time() - t_start, 1e-6), sim_s, time.time() - t_start,
                ", ".join("%s %.0f ms" % (k, 1000 * v_ / max(sim_s, 1e-6)) for k, v_ in sorted(LOT_T.items(), key=lambda kv: -kv[1]))))
        save("iteration %d" % it)
        if stage < 3 and len(cur) >= 40 and succ >= 0.8 and touch <= 0.05:
            stage += 1
            recent.clear()
            ctx.log("Stage %d passed (%.0f%% arrived, %.0f%% touched, last %d runs): on to stage %d, %s." % (stage - 1, 100 * succ, 100 * touch, len(cur), stage, STAGES[stage]))
            try:
                ctx.telemetry("stage", {"iteration": it, "stage": stage, "name": STAGES[stage]})
            except Exception:
                pass
    # the test: fixed runs, the policy's own choice (no exploring), a third of them at each stage
    trng = np.random.default_rng(777)
    res, pics = [], 0
    for k in range(test_runs):
        st = 1 + k % 3
        ep = lot_episode(trng, st)
        o = lot_run_episode(car, ep, act_fn(True))
        o["stage"] = st
        res.append(o)
        if pics < 12 and (o["touch"] is not None or not o["success"] or k < 3):
            pics += 1
            try:
                img = lot_picture(ep, o["path"], o["movers"], "test %d (stage %d): %s" % (k + 1, st, o["end"]))
                img.save(ctx.output("result", "test_%02d.png" % (k + 1)))
            except Exception as e:
                ctx.log("picture: %s" % e)
    def summ(rs):
        return {"runs": len(rs), "arrived": int(sum(o["success"] for o in rs)), "touched": int(sum(o["touch"] is not None for o in rs)),
                "touched_after_its_sensors_warned": int(sum(o["warned_touch"] for o in rs)),
                "timed_out": int(sum(o["end"] == "time" for o in rs)),
                "over_limit_s_per_run": round(float(np.mean([o["over_limit_s"] for o in rs])), 2) if rs else 0,
                "harsh_s_per_run": round(float(np.mean([o["harsh_s"] for o in rs])), 2) if rs else 0,
                "touches_by_what": {w: int(sum(1 for o in rs if o["touch"] == w)) for w in ("cone", "post", "parked", "mover", "wall")}}
    test = {"all": summ(res)}
    for s_ in (1, 2, 3):
        test["stage %d · %s" % (s_, STAGES[s_])] = summ([o for o in res if o["stage"] == s_])
    passed = test["all"]["touched"] == 0 and test["all"]["arrived"] >= 0.9 * len(res)
    rep = {"stage_reached": stage, "stage_name": STAGES[stage], "iterations": it, "practice_runs": n_ep, "decisions": total_steps,
           "hours": round((time.time() - t_start) / 3600, 2), "test": test, "graduated": bool(passed), "history": hist_rows}
    ctx.write_json("result", "report.json", rep)
    save("final", {"test": test["all"], "graduated": bool(passed)})
    ctx.log("Test (%d fixed runs, its own choices, no exploring): %s" % (len(res), json.dumps(test["all"])))
    for s_ in (1, 2, 3):
        k_ = "stage %d · %s" % (s_, STAGES[s_])
        ctx.log("  %s: %s" % (k_, json.dumps({x: test[k_][x] for x in ("runs", "arrived", "touched", "touched_after_its_sensors_warned", "timed_out")})))
    ctx.log("Graduated (no touches, 90%% arrived): %s" % ("yes" if passed else "not yet"))
    return {"stage": stage, "graduated": bool(passed), "test": test["all"]}


def run(ctx):
    use = str(ctx.params.get("use") or "Practise in the parking lot")
    if use.startswith("Give"):
        return give_to_lab(ctx)
    return lot_school(ctx)
