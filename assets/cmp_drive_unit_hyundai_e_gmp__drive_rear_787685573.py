# ── EsaSim block ──────────────────────────────────────────────────────
# Drive unit · Hyundai E-GMP (ws-drive-unit-hyundai-e-gmp) · version 1 · actuator, Python: class Component(Actuator)
# Hyundai E-GMP PMSM drive unit with single-speed reduction gear
# One axle's motor, gear and open differential: rear 165 kW / 350 Nm (front 74 kW / 255 Nm), gear 10.65, torque at the wheels.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-11
#
# A part: it runs inside the blocks that hold it (ctx.parts["name"] there), batched over the copies of a robot.
# Settings self.s["key"] (in a Component), or the settings given to the functions
#   peak_power_kw number    Peak power = 165 kW (datasheet)
#   peak_torque_nm number    Peak torque = 350 N m (datasheet)
#   gear_ratio  number    Gear ratio (reduction x final) = 10.65 (datasheet)
#   max_motor_rpm number    Highest motor speed = 14000 rpm (derived)
#   regen_power_kw number    Regeneration, most power = 150 kW (assumed)
#   regen_torque_nm number    Regeneration, most torque = 250 N m (assumed)
#   efficiency_drive number    Efficiency, driving = 0.9 (assumed)
#   gear_efficiency number    Gear efficiency (torque) = 0.96 (assumed)
#   efficiency_regen number    Efficiency, regenerating = 0.85 (assumed)
#   torque_time_constant_s number    Torque response = 0.03 s (assumed)
#   command_delay_ms number    Command delay = 20 ms (assumed)
#   coolant_c   number    Coolant temperature = 40 °C (assumed)
#   thermal_capacity_j_per_k number    Winding heat capacity = 9000 J/K (assumed)
#   thermal_resistance_k_per_w number    Winding to coolant = 0.012 K/W (assumed)
#   derate_start_c number    Derating from = 150 °C (assumed)
#   max_winding_c number    Most winding temperature = 180 °C (assumed)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Hyundai E-GMP drive unit · one axle's electric motor (permanent-magnet synchronous) with its single-speed reduction
gear and open differential, as the vehicle controller drives it: a torque command in, torque at the two wheels out.
Hold it once per axle (the IONIQ 5 AWD: front 74 kW / 255 Nm, rear 165 kW / 350 Nm; the robot sets the front one's
numbers in its settings).

    torque     the motor gives up to peak_torque_nm below base speed, then constant power (peak_power_kw) up to
               max_motor_rpm; the command (-1..1) scales it; regenerative braking (negative command) up to
               regen_power_kw and regen_torque_nm
    gear       gear_ratio (reduction x final drive), gear_efficiency of the torque; the open differential splits the
               torque equally between the two wheels; efficiency_drive / efficiency_regen between the battery and the wheels
    response   the torque follows the command with torque_time_constant_s, command_delay_ms late
    heat       a lumped winding temperature (thermal_capacity_j_per_k, cooled through thermal_resistance_k_per_w to the
               coolant at coolant_c); above derate_start_c the peak torque is reduced linearly to zero at max_winding_c

Each control step the robot gives Truth.drive_cmd (n, axles) and wheel_speed (n, 4) rad/s (fl, fr, rl, rr);
robot={"axle": 0 or 1, "wheels": [i, j]}. update() returns {"wheel_torque": (n, 2)} N m for its two wheels.
Gives: motor_torque_nm, motor_rpm, power_w (electrical, + when drawing), winding_c.
"""
import math
import esasim_component as ec


class Component(ec.Actuator):
    gives = ("motor_torque_nm", "motor_rpm", "power_w", "winding_c")
    needs = ("drive_cmd", "wheel_speed")

    def __init__(self, s, n, dev, dt, g, train, robot):
        import torch
        super().__init__(s, n, dev, dt, g, train, robot)
        self.axle = int(robot.get("axle", 0))
        self.wh = list(robot.get("wheels") or ([0, 1] if self.axle == 0 else [2, 3]))
        self.tq = torch.zeros(n, **self.f)
        self.temp = torch.full((n,), float(s["coolant_c"]), **self.f)
        self.p = torch.zeros(n, **self.f)
        self.rpm = torch.zeros(n, **self.f)
        self.cmd = ec.Timing(n, 1, dt, 0, float(s["command_delay_ms"]) / 1000.0, dev)
        self.peak_temp = float(s["coolant_c"])

    def motor_model(self, joint=None):
        s = self.s
        return {"format": "esasim.actuator/1", "kind": "wheel_drive", "id": getattr(self, "id", None) or "drive_unit",
                "name": "Hyundai E-GMP drive unit", "maker": "Hyundai",
                "drive": {"peak_torque_nm": float(s["peak_torque_nm"]), "peak_power_kw": float(s["peak_power_kw"]),
                          "gear_ratio": float(s["gear_ratio"]), "max_motor_rpm": float(s["max_motor_rpm"]),
                          "regen_power_kw": float(s["regen_power_kw"]), "time_constant_s": float(s["torque_time_constant_s"])},
                "delay_ms": float(s["command_delay_ms"]), "source": {"kind": "component", "note": "from the block"}}

    def limits(self, w_motor):
        """the most the motor can give (drive) and take (regen) now, N m at the motor"""
        import torch
        s = self.s
        wm = w_motor.abs().clamp(min=1.0)
        derate = ((float(s["max_winding_c"]) - self.temp) / (float(s["max_winding_c"]) - float(s["derate_start_c"]))).clamp(0, 1)
        top = (w_motor.abs() * 60 / (2 * math.pi) < float(s["max_motor_rpm"])).float()
        drive = torch.minimum(torch.full_like(wm, float(s["peak_torque_nm"])), float(s["peak_power_kw"]) * 1000 / wm) * derate * top
        regen = torch.minimum(torch.full_like(wm, float(s["regen_torque_nm"])), float(s["regen_power_kw"]) * 1000 / wm)
        return drive, regen

    def update(self, tr):
        import torch
        tr.need(self.needs, "E-GMP drive unit")
        s = self.s
        G = float(s["gear_ratio"])
        w_wheels = tr.wheel_speed.to(self.dev)[:, self.wh]
        w_m = w_wheels.mean(-1) * G                                  # the differential's carrier
        self.cmd.push(tr.drive_cmd.to(self.dev)[:, self.axle:self.axle + 1], tr.fresh)
        c = self.cmd.get()[:, 0].clamp(-1, 1)
        drive, regen = self.limits(w_m)
        want = torch.where(c >= 0, c * drive, c * regen)
        a = min(1.0, tr.dt / max(float(s["torque_time_constant_s"]), 1e-4))
        self.tq = self.tq + (want - self.tq) * a
        self.tq[tr.fresh] = 0.0
        mech = self.tq * w_m
        eff_d, eff_r = float(s["efficiency_drive"]), float(s["efficiency_regen"])
        self.p = torch.where(mech >= 0, mech / eff_d, mech * eff_r)
        loss = (self.p - mech).abs()
        cool = (self.temp - float(s["coolant_c"])) / float(s["thermal_resistance_k_per_w"])
        self.temp = self.temp + (loss - cool) * tr.dt / float(s["thermal_capacity_j_per_k"])
        self.temp[tr.fresh] = float(s["coolant_c"])
        self.peak_temp = max(self.peak_temp, float(self.temp.max()))
        self.rpm = w_m * 60 / (2 * math.pi)
        eff_g = float(s["gear_efficiency"])
        per_wheel = (self.tq * G / 2 * torch.where(self.tq >= 0, torch.full_like(self.tq, eff_g), torch.full_like(self.tq, 1 / eff_g))).unsqueeze(-1).expand(-1, 2)
        return {"wheel_torque": per_wheel}

    def read(self):
        return {"motor_torque_nm": self.tq, "motor_rpm": self.rpm, "power_w": self.p, "winding_c": self.temp}

    def report(self):
        return {"axle": "front" if self.axle == 0 else "rear", "hottest_winding_c": round(self.peak_temp, 1)}
