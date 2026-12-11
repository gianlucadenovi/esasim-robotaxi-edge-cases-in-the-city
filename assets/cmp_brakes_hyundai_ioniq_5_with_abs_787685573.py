# ── EsaSim block ──────────────────────────────────────────────────────
# Brakes · Hyundai IONIQ 5 with ABS (ws-brakes-hyundai-ioniq-5-with-abs) · version 1 · actuator, Python: class Component(Actuator)
# Hyundai (Mando) Ventilated front / solid rear discs, IEB with ABS
# Four disc brakes with hydraulic proportioning and anti-lock control: brake torque at each wheel.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-11
#
# A part: it runs inside the blocks that hold it (ctx.parts["name"] there), batched over the copies of a robot.
# Settings self.s["key"] (in a Component), or the settings given to the functions
#   max_torque_front_nm number    Most torque, each front wheel = 3200 N m (derived)
#   max_torque_rear_nm number    Most torque, each rear wheel = 1700 N m (derived)
#   pressure_time_constant_s number    Pressure build-up = 0.09 s (assumed)
#   command_delay_ms number    Command delay = 30 ms (assumed)
#   wheel_radius_m number    Wheel radius = 0.372 m (datasheet)
#   abs_target_slip number    ABS slip target = 0.15 (assumed)
#   abs_release_rate number    ABS release rate = 6 1/s (assumed)
#   abs_apply_rate number    ABS apply rate = 14 1/s (assumed)
#   abs_min_speed_mps number    ABS off below = 1.5 m/s (assumed)
#   hold_speed_rad_s number    Standstill hold smoothing = 0.5 rad/s (derived)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""IONIQ 5 friction brakes with ABS · the four disc brakes (ventilated front, solid rear), their hydraulic pressure
and the anti-lock control, as the vehicle controller uses them: a brake demand in, a brake torque at each wheel out.

    torque     the demand (0..1) sets the pressure; each wheel's torque is up to max_torque_front_nm /
               max_torque_rear_nm (the front-rear split of the hydraulic proportioning); the pressure follows the
               demand with pressure_time_constant_s, after command_delay_ms
    ABS        each wheel's slip (vehicle speed - wheel speed x radius) / vehicle speed is held near abs_target_slip:
               above it the wheel's pressure is released at abs_release_rate (per s), below it re-applied at
               abs_apply_rate; off below abs_min_speed_mps
    hold       at a standstill the brakes hold the car (a torque that opposes the wheel's turning, up to the demand's)

Truth: brake_cmd (n,), wheel_speed (n, 4) rad/s (fl, fr, rl, rr), speed (n,) m/s along the car. update() returns
{"brake_torque": (n, 4)} N m, signed against each wheel's turning. Gives: pressure (n, 4) 0..1, abs_active (n,).
"""
import esasim_component as ec


class Component(ec.Actuator):
    gives = ("pressure", "abs_active")
    needs = ("brake_cmd", "wheel_speed", "speed")

    def __init__(self, s, n, dev, dt, g, train, robot):
        import torch
        super().__init__(s, n, dev, dt, g, train, robot)
        self.p = torch.zeros(n, 4, **self.f)            # pressure as a share of the most
        self.mod = torch.ones(n, 4, **self.f)           # the ABS's share of it, per wheel
        self.cmd = ec.Timing(n, 1, dt, 0, float(s["command_delay_ms"]) / 1000.0, dev)
        self.tmax = torch.tensor([float(s["max_torque_front_nm"])] * 2 + [float(s["max_torque_rear_nm"])] * 2, **self.f)
        self.active = torch.zeros(n, dtype=torch.bool, device=dev)
        self.abs_time = 0.0

    def motor_model(self, joint=None):
        s = self.s
        return {"format": "esasim.actuator/1", "kind": "brake", "id": getattr(self, "id", None) or "brakes", "name": "IONIQ 5 brakes with ABS",
                "brake": {"max_torque_front_nm": float(s["max_torque_front_nm"]), "max_torque_rear_nm": float(s["max_torque_rear_nm"]),
                          "time_constant_s": float(s["pressure_time_constant_s"]), "abs_target_slip": float(s["abs_target_slip"])},
                "delay_ms": float(s["command_delay_ms"]), "source": {"kind": "component", "note": "from the block"}}

    def update(self, tr):
        import torch
        tr.need(self.needs, "IONIQ 5 brakes")
        s = self.s
        self.cmd.push(tr.brake_cmd.to(self.dev).reshape(self.n, 1), tr.fresh)
        c = self.cmd.get()[:, 0].clamp(0, 1)
        a = min(1.0, tr.dt / float(s["pressure_time_constant_s"]))
        self.p = self.p + (c.unsqueeze(-1) - self.p) * a
        w = tr.wheel_speed.to(self.dev)
        v = tr.speed.to(self.dev).reshape(self.n, 1)
        slip = (v - w * float(s["wheel_radius_m"])) / v.abs().clamp(min=0.5)
        on = (v > float(s["abs_min_speed_mps"])) & (c.unsqueeze(-1) > 0.05)
        over = on & (slip > float(s["abs_target_slip"]))
        self.mod = torch.where(over, self.mod - float(s["abs_release_rate"]) * tr.dt, self.mod + float(s["abs_apply_rate"]) * tr.dt).clamp(0.05, 1.0)
        self.mod = torch.where(on, self.mod, torch.ones_like(self.mod))
        self.mod[tr.fresh] = 1.0
        self.p[tr.fresh] = 0.0
        self.active = over.any(-1)
        if bool(self.active.any()):
            self.abs_time += tr.dt
        T = self.p * self.mod * self.tmax
        # against the wheel's turning; near a standstill a smooth sign keeps it from chattering
        sgn = torch.tanh(w / float(s["hold_speed_rad_s"]))
        return {"brake_torque": -T * sgn}

    def read(self):
        return {"pressure": self.p * self.mod, "abs_active": self.active}

    def report(self):
        return {"abs_active_s": round(self.abs_time, 2)}
