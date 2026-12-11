# ── EsaSim block ──────────────────────────────────────────────────────
# Radar · Aptiv FLR4+ (imaging) (ws-radar-aptiv-flr4-imaging) · version 1 · sensor, Python: class Component(Sensor)
# Aptiv FLR4+ 77 GHz forward imaging radar
# Forward 4D imaging radar: up to 300 m on vehicles, range rate (Doppler), azimuth and elevation. The robotaxi's front radar.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-11
#
# A part: it runs inside the blocks that hold it (ctx.parts["name"] there), batched over the copies of a robot.
# Settings self.s["key"] (in a Component), or the settings given to the functions
#   hfov_deg    number    Azimuth field of view = 120 deg (assumed)
#   vfov_deg    number    Elevation field of view = 15 deg (assumed)
#   min_range_m number    Blind below = 0.5 m (assumed)
#   range_vehicle_m number    Range, vehicle = 300 m (datasheet)
#   range_pedestrian_m number    Range, pedestrian = 100 m (assumed)
#   ped_rays_max number    Fewer hits than this: a small target = 4 (derived)
#   range_accuracy_m number    Range accuracy = 0.1 m (datasheet)
#   rate_accuracy_mps number    Range-rate accuracy = 0.05 m/s (datasheet)
#   azimuth_accuracy_deg number    Azimuth accuracy = 0.5 deg (assumed)
#   cluster_m   number    One object within = 1.5 m (derived)
#   max_targets number    Detections reported = 8 (derived)
#   update_hz   number    Update rate = 20 Hz (assumed)
#   latency_ms  number    Latency = 60 ms (assumed)
#   sim_rows    number    Simulated rows of rays = 5 (derived)
#   sim_cols    number    Simulated columns of rays = 61 (derived)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Automotive radar (77 GHz) · one unit, as the autonomy computer gets its detections: for each object in its field
of view, the range, the range rate (Doppler) and the azimuth, with the radar's accuracy, range and update rate.

    field of view  azimuth -hfov/2 .. +hfov/2, elevation -vfov/2 .. +vfov/2 in the sensor frame (x where it looks); the
                   simulation casts sim_rows x sim_cols rays over it (pattern()) and gives each ray's distance and
                   closing speed
    range          up to range_vehicle_m on a car-sized target; a pedestrian-sized return (small rays count: fewer than
                   ped_rays_max hits on one object) only to range_pedestrian_m
    detections     rays that meet the same object within cluster_m are one detection (its nearest point); up to
                   max_targets, nearest first
    accuracy       range +-range_accuracy_m, range rate +-rate_accuracy_mps, azimuth +-azimuth_accuracy_deg (3 sigma)
    timing         a cycle every 1/update_hz s, latency_ms late

Truth: scans[<scan>] (n, rays) distances (-1: nothing) and scan_rates[<scan>] (n, rays) closing speed along each ray
(m/s, + when it comes closer); robot={"scan": "<site name>"}.
Gives: detected (n,), range_m (n,), range_rate_mps (n,), azimuth_deg (n,) of the nearest detection, and targets
(n, max_targets, 3): range, rate, azimuth (range 0 when empty).
"""
import esasim_component as ec


class Component(ec.Sensor):
    gives = ("detected", "range_m", "range_rate_mps", "azimuth_deg", "targets")
    needs = ("scans", "scan_rates")

    def __init__(self, s, n, dev, dt, g, train, robot):
        import torch
        super().__init__(s, n, dev, dt, g, train, robot)
        self.scan = str(robot.get("scan") or "radar")
        rows, cols = int(s["sim_rows"]), int(s["sim_cols"])
        az = torch.linspace(-float(s["hfov_deg"]) / 2, float(s["hfov_deg"]) / 2, cols)
        el = torch.linspace(-float(s["vfov_deg"]) / 2, float(s["vfov_deg"]) / 2, rows)
        E, A = torch.meshgrid(el, az, indexing="ij")
        self.az = A.reshape(-1).to(dev)
        ce = torch.cos(torch.deg2rad(E.reshape(-1)))
        self.dirs = torch.stack([ce * torch.cos(torch.deg2rad(A.reshape(-1))), ce * torch.sin(torch.deg2rad(A.reshape(-1))),
                                 torch.sin(torch.deg2rad(E.reshape(-1)))], -1).to(dev)
        self.k = int(s["max_targets"])
        self.tm = ec.Timing(n, 3 * self.k, dt, float(s["update_hz"]), float(s["latency_ms"]) / 1000.0, dev)

    def pattern(self):
        return {"dirs": self.dirs.cpu().numpy(), "max_range_m": float(self.s["range_vehicle_m"]), "frame_rate_hz": float(self.s["update_hz"])}

    def update(self, tr):
        import torch
        tr.need(self.needs, "Radar %s" % self.scan)
        s = self.s
        d = tr.scans[self.scan].to(self.dev)
        v = tr.scan_rates[self.scan].to(self.dev)
        hit = (d > float(s["min_range_m"])) & (d <= float(s["range_vehicle_m"]))
        # the ground is not a target: rays that look down and meet it far below the sensor's height are dropped by
        # the simulation (it gives only obstacle hits); here: one detection per object, nearest first
        out = torch.zeros(self.n, self.k, 3, device=self.dev)
        for i in range(self.n):
            idx = torch.nonzero(hit[i]).flatten()
            if idx.numel() == 0:
                continue
            r = d[i, idx]
            order = torch.argsort(r)
            idx, r = idx[order], r[order]
            taken = []
            for j in range(idx.numel()):
                rj, aj = float(r[j]), float(self.az[idx[j]])
                if any(abs(rj - t[0]) < float(s["cluster_m"]) + 0.03 * rj and abs(aj - t[2]) < 12 for t in taken):
                    continue
                hits_here = int(((r - rj).abs() < float(s["cluster_m"]) + 0.03 * rj).sum())
                if hits_here < int(s["ped_rays_max"]) and rj > float(s["range_pedestrian_m"]):
                    continue
                taken.append((rj, float(v[i, idx[j]]), aj))
                if len(taken) >= self.k:
                    break
            for j, (rj, vj, aj) in enumerate(taken):
                out[i, j, 0] = rj + float(self.normal(1)) * float(s["range_accuracy_m"]) / 3
                out[i, j, 1] = vj + float(self.normal(1)) * float(s["rate_accuracy_mps"]) / 3
                out[i, j, 2] = aj + float(self.normal(1)) * float(s["azimuth_accuracy_deg"]) / 3
        self.tm.push(out.reshape(self.n, -1), tr.fresh)

    def read(self):
        x = self.tm.get().reshape(self.n, self.k, 3)
        det = x[:, 0, 0] > 0
        return {"detected": det, "range_m": x[:, 0, 0], "range_rate_mps": x[:, 0, 1], "azimuth_deg": x[:, 0, 2], "targets": x}
