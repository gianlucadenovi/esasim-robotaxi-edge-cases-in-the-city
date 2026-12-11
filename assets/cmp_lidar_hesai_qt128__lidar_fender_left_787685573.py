# ── EsaSim block ──────────────────────────────────────────────────────
# Lidar · Hesai QT128 (ws-lidar-hesai-qt128) · version 1 · sensor, Python: class Component(Sensor)
# Hesai QT128 short-range ultra-wide spinning lidar
# Short-range 128-channel lidar: 360° x 105.2°, 0.05-50 m (20 m at 10 %), ±3 cm, 10 Hz, 12 W. The robotaxi's fender-pod lidars.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-11
#
# A part: it runs inside the blocks that hold it (ctx.parts["name"] there), batched over the copies of a robot.
# Settings self.s["key"] (in a Component), or the settings given to the functions
#   hfov_deg    number    Horizontal field of view = 360 deg (datasheet)
#   vfov_lo_deg number    Lowest beam = -52.6 deg (datasheet)
#   vfov_hi_deg number    Highest beam = 52.6 deg (datasheet)
#   min_range_m number    Blind below = 0.05 m (datasheet)
#   range_max_m number    Range on bright targets = 50 m (datasheet)
#   range_10pct_m number    Range at 10 % reflectivity = 20 m (datasheet)
#   accuracy_m  number    Accuracy (bias per unit) = 0.03 m (datasheet)
#   precision_m number    Range noise (1 sigma) = 0.02 m (datasheet)
#   frame_rate_hz number    Frame rate = 10 Hz (datasheet)
#   sim_rows    number    Simulated rows of rays = 24 (derived)
#   sim_cols    number    Simulated columns of rays = 180 (derived)
#   target_reflectivity number    Target reflectivity = 0.3 (assumed)
#   latency_ms  number    Latency = 60 ms (assumed)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Scanning lidar · one unit, as the autonomy computer gets its point cloud: what each beam meets, with the
sensor's field of view, range (shorter on dark targets), accuracy, frame rate and latency.

    field of view  hfov_deg across (360 for a spinning unit), vfov_lo_deg .. vfov_hi_deg up and down, in the sensor's
                   frame (x where it looks, z its spin axis for a spinning unit)
    beams          the real unit fires channels x azimuth steps per frame; the simulation casts a thinner grid of
                   sim_rows x sim_cols rays spread over the same field of view (pattern() gives them), so a frame
                   stays cheap while its coverage is the real one
    range          blind below min_range_m; up to range_max_m on bright targets, range_10pct_m on 10 % ones: the
                   reach for the target_reflectivity setting is interpolated between the two (log scale)
    accuracy       range noise of precision_m (1 sigma), plus a fixed bias up to accuracy_m per unit
    timing         frames at frame_rate_hz, latency_ms late

The simulation casts the rays of pattern() from the model's site for this unit and gives their distances as
Truth.scans[<scan>] (n, rays), -1 where a ray meets nothing; robot={"scan": "<site name>"}.
Gives: points (n, rays, 3) in the sensor frame (zeros where invalid), valid (n, rays), returns (n,), nearest_m (n,).
"""
import math
import esasim_component as ec


class Component(ec.Sensor):
    gives = ("points", "valid", "returns", "nearest_m")
    needs = ("scans",)

    def __init__(self, s, n, dev, dt, g, train, robot):
        import torch
        super().__init__(s, n, dev, dt, g, train, robot)
        self.scan = str(robot.get("scan") or s.get("scan") or "lidar")
        az, el = self.pattern_angles()
        ca, sa, ce, se = (torch.cos(torch.deg2rad(az)), torch.sin(torch.deg2rad(az)), torch.cos(torch.deg2rad(el)), torch.sin(torch.deg2rad(el)))
        self.dirs = torch.stack([ce * ca, ce * sa, se], -1).to(dev)          # (rays, 3), sensor frame
        self.nr = self.dirs.shape[0]
        lo, hi = float(s["range_10pct_m"]), float(s["range_max_m"])
        r = min(max(float(s["target_reflectivity"]), 0.01), 1.0)
        reach = lo * (hi / lo) ** (math.log(r / 0.1) / math.log(10.0)) if r > 0.1 else lo * r / 0.1
        self.reach = min(hi, max(reach, float(s["min_range_m"])))
        self.bias = self.uniform(-1, 1, n, 1) * float(s["accuracy_m"])
        self.tm = ec.Timing(n, self.nr, dt, float(s["frame_rate_hz"]), float(s["latency_ms"]) / 1000.0, dev)
        self.frame = 0

    def pattern_angles(self):
        import torch
        s = self.s
        rows, cols = int(s["sim_rows"]), int(s["sim_cols"])
        h = float(s["hfov_deg"])
        if h >= 359.9:
            az = torch.arange(cols, dtype=torch.float32) * (360.0 / cols) - 180.0
        else:
            az = torch.linspace(-h / 2, h / 2, cols)
        el = torch.linspace(float(s["vfov_lo_deg"]), float(s["vfov_hi_deg"]), rows)
        E, A = torch.meshgrid(el, az, indexing="ij")
        return A.reshape(-1), E.reshape(-1)

    def pattern(self):
        """the rays the simulation casts for one frame: directions (rays, 3) in the sensor frame, and how far"""
        return {"dirs": self.dirs.cpu().numpy(), "max_range_m": float(self.s["range_max_m"]), "frame_rate_hz": float(self.s["frame_rate_hz"])}

    def update(self, tr):
        import torch
        tr.need(self.needs, "Lidar %s" % self.scan)
        d = tr.scans[self.scan].to(self.dev)
        ok = (d >= float(self.s["min_range_m"])) & (d <= self.reach)
        m = d + self.bias + self.normal(self.n, self.nr) * float(self.s["precision_m"])
        m = torch.where(ok, m, torch.full_like(m, -1.0))
        self.tm.push(m, tr.fresh)

    def read(self):
        import torch
        m = self.tm.get()
        ok = m > 0
        pts = torch.where(ok.unsqueeze(-1), m.unsqueeze(-1) * self.dirs.unsqueeze(0), torch.zeros(1, device=self.dev))
        near = torch.where(ok, m, torch.full_like(m, float("inf"))).min(-1).values
        return {"points": pts, "valid": ok, "returns": ok.sum(-1), "nearest_m": near}
