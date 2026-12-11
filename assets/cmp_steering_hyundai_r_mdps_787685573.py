# ── EsaSim block ──────────────────────────────────────────────────────
# Steering · Hyundai R-MDPS (ws-steering-hyundai-r-mdps) · version 1 · actuator, Python: class Component(Actuator)
# Hyundai (Mando) Rack-mounted motor-driven power steering
# Rack-mounted electric power steering: road-wheel angle in, Ackermann front wheel angles out, rate-limited.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-11
#
# A part: it runs inside the blocks that hold it (ctx.parts["name"] there), batched over the copies of a robot.
# Settings self.s["key"] (in a Component), or the settings given to the functions
#   max_road_wheel_deg number    Most road-wheel angle (inner) = 41 deg (derived)
#   max_rate_deg_s number    Most rate (road wheel) = 40 deg/s (assumed)
#   rack_time_constant_s number    Rack response = 0.06 s (assumed)
#   command_delay_ms number    Command delay = 40 ms (assumed)
#   wheelbase_m number    Wheelbase = 2.988 m (datasheet)
#   track_m     number    Kingpin track = 1.62 m (derived)
#   ackermann_pct number    Ackermann = 100 % (assumed)
#   play_deg    number    Play = 0.1 deg (assumed)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Hyundai R-MDPS steering · the rack-mounted electric power steering of the IONIQ 5, driven by the autonomy computer:
a road-wheel angle in (the angle of an equivalent single front wheel), each front wheel's angle out.

    travel     up to max_road_wheel_deg (the inner wheel at full lock); the rack moves the wheels at up to
               max_rate_deg_s (road wheel), after command_delay_ms, and settles with rack_time_constant_s
    geometry   Ackermann: the inner wheel turns more than the outer, for the wheelbase_m and the kingpin track
               (track_m) with ackermann_pct of the full Ackermann correction
    play       a dead band of play_deg around the centre (what the rack and the tie rods let through)

Truth: steer_cmd (n,) rad (positive: to the left). update() returns {"steer": (n, 2)} rad for the front left and front
right wheels. Gives: road_wheel_rad (n,), rate_limited (n,).
"""
import math
import esasim_component as ec


class Component(ec.Actuator):
    gives = ("road_wheel_rad", "rate_limited")
    needs = ("steer_cmd",)

    def __init__(self, s, n, dev, dt, g, train, robot):
        import torch
        super().__init__(s, n, dev, dt, g, train, robot)
        self.a = torch.zeros(n, **self.f)
        self.v = torch.zeros(n, **self.f)
        self.cmd = ec.Timing(n, 1, dt, 0, float(s["command_delay_ms"]) / 1000.0, dev)
        self.lim = torch.zeros(n, dtype=torch.bool, device=dev)

    def motor_model(self, joint=None):
        s = self.s
        return {"format": "esasim.actuator/1", "kind": "steering", "id": getattr(self, "id", None) or "steering", "name": "Hyundai R-MDPS",
                "steering": {"max_road_wheel_deg": float(s["max_road_wheel_deg"]), "max_rate_deg_s": float(s["max_rate_deg_s"])},
                "delay_ms": float(s["command_delay_ms"]), "source": {"kind": "component", "note": "from the block"}}

    def update(self, tr):
        import torch
        tr.need(self.needs, "R-MDPS steering")
        s = self.s
        mx = math.radians(float(s["max_road_wheel_deg"]))
        self.cmd.push(tr.steer_cmd.to(self.dev).reshape(self.n, 1), tr.fresh)
        c = self.cmd.get()[:, 0]
        play = math.radians(float(s["play_deg"])) / 2
        c = torch.where(c.abs() < play, torch.zeros_like(c), c - play * torch.sign(c))
        # the outer-equivalent (bicycle) angle the inner wheel's limit allows
        L, T, k = float(s["wheelbase_m"]), float(s["track_m"]), float(s["ackermann_pct"]) / 100.0
        cmax = math.atan(L / (L / math.tan(mx) + T / 2))
        c = c.clamp(-cmax, cmax)
        want = c + (c - self.a) * 0.0
        rate = math.radians(float(s["max_rate_deg_s"]))
        step = (want - self.a) * min(1.0, tr.dt / float(s["rack_time_constant_s"]))
        self.lim = step.abs() > rate * tr.dt
        self.a = self.a + step.clamp(-rate * tr.dt, rate * tr.dt)
        self.a[tr.fresh] = 0.0
        a = self.a
        R = L / torch.tan(a.abs().clamp(min=1e-5))
        inner = torch.atan(L / (R - T / 2))
        outer = torch.atan(L / (R + T / 2))
        inner = a.abs() + (inner - a.abs()) * k
        outer = a.abs() + (outer - a.abs()) * k
        sg = torch.sign(a)
        left = torch.where(a >= 0, inner, outer) * sg
        right = torch.where(a >= 0, outer, inner) * sg
        return {"steer": torch.stack([left, right], -1)}

    def read(self):
        return {"road_wheel_rad": self.a, "rate_limited": self.lim}
