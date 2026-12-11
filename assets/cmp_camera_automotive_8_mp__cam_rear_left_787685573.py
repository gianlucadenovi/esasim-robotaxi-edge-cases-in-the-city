# ── EsaSim block ──────────────────────────────────────────────────────
# Camera · automotive 8 MP (ws-camera-automotive-8-mp) · version 1 · sensor, Python: class Component(Sensor)
# (unpublished) Automotive camera, 8 MP class
# One of the robotaxi's 13 cameras: frame timing, where it looked, motion blur. Motional does not publish the camera's make.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-11
#
# A part: it runs inside the blocks that hold it (ctx.parts["name"] there), batched over the copies of a robot.
# Settings self.s["key"] (in a Component), or the settings given to the functions
#   hfov_deg    number    Horizontal field of view = 60 deg (assumed)
#   width_px    number    Image width = 3840 px (assumed)
#   frame_rate_hz number    Frame rate = 30 Hz (assumed)
#   exposure_ms number    Exposure = 8 ms (assumed)
#   readout_ms  number    Rolling-shutter readout = 20 ms (assumed)
#   latency_ms  number    Latency = 50 ms (assumed)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Automotive camera · one of the robotaxi's cameras, as the autonomy computer gets its frames: when a frame is
ready, where the camera looked when it was taken (the body's attitude times the mount), and how old it is.

The pictures themselves are drawn by the simulator from the model's camera of the same name (MJCF cameras cam_*, with
the lens's field of view); this part adds what the real camera adds:
    timing     frames at frame_rate_hz (rolling shutter read out over readout_ms), delivered latency_ms late
    exposure   exposure_ms: what the frame blurs over at speed (motion_blur_px gives the blur in pixels for the
               body's speed and rate, for the lens's field of view and the sensor's width)
Gives: frame_ready (n,), camera_quat (n, 4) w x y z in the world, motion_blur_px (n,). Truth it needs: base_quat,
base_ang_vel_b; robot={"mount_quat": [w, x, y, z], "hfov_deg": .., "scan": "<camera name>"}.
"""
import math
import esasim_component as ec


class Component(ec.Sensor):
    gives = ("frame_ready", "camera_quat", "motion_blur_px")
    needs = ("base_quat", "base_ang_vel_b")

    def __init__(self, s, n, dev, dt, g, train, robot):
        import torch
        super().__init__(s, n, dev, dt, g, train, robot)
        self.mount = torch.tensor(robot.get("mount_quat") or [1, 0, 0, 0], **self.f).expand(n, 4)
        self.hfov = float(robot.get("hfov_deg") or s["hfov_deg"])
        self.period = 1.0 / float(s["frame_rate_hz"])
        self.clock = torch.zeros(n, **self.f)
        self.ready = torch.zeros(n, dtype=torch.bool, device=dev)
        self.tm = ec.Timing(n, 5, dt, float(s["frame_rate_hz"]), float(s["latency_ms"]) / 1000.0, dev)

    def update(self, tr):
        import torch
        tr.need(self.needs, "Camera")
        q = ec.quat_mul(tr.base_quat.to(self.dev), self.mount)
        # blur: the body's turn rate during the exposure, in pixels across the image
        w = tr.base_ang_vel_b.to(self.dev).norm(dim=-1)
        px_per_rad = float(self.s["width_px"]) / math.radians(self.hfov)
        blur = w * float(self.s["exposure_ms"]) / 1000.0 * px_per_rad
        self.clock = self.clock + tr.dt
        self.clock[tr.fresh] = 0.0
        self.ready = self.clock >= self.period
        self.clock = torch.where(self.ready, self.clock - self.period, self.clock)
        self.tm.push(torch.cat([q, blur[:, None]], -1), tr.fresh)

    def read(self):
        x = self.tm.get()
        return {"frame_ready": self.ready, "camera_quat": x[:, :4], "motion_blur_px": x[:, 4]}
