# ── EsaSim block ──────────────────────────────────────────────────────
# Battery · Hyundai E-GMP 77.4 kWh (ws-battery-hyundai-e-gmp-77-4-kwh) · version 1 · sensor, Python: class Component(Sensor)
# Hyundai (SK On cells) E-GMP 800 V NMC traction battery, 77.4 kWh
# The 77.4 kWh, 697 V pack under the drive and the robotaxi's own load: voltage, current, charge and energy used.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-11
#
# A part: it runs inside the blocks that hold it (ctx.parts["name"] there), batched over the copies of a robot.
# Settings self.s["key"] (in a Component), or the settings given to the functions
#   capacity_kwh number    Capacity = 77.4 kWh (datasheet)
#   ocv_full_v  number    Open-circuit voltage, full = 780 V (assumed)
#   ocv_empty_v number    Open-circuit voltage, empty = 600 V (assumed)
#   internal_resistance_ohm number    Internal resistance = 0.1 ohm (assumed)
#   max_discharge_kw number    Most discharge = 277 kW (datasheet)
#   max_charge_kw number    Most charge (regen) = 200 kW (assumed)
#   aux_load_w  number    Robotaxi's own load = 2500 W (assumed)
#   start_soc_pct number    Charge at the start = 90 % (assumed)
#   reserve_pct number    Reserve = 10 % (assumed)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Hyundai E-GMP traction battery (77.4 kWh, 800 V class) · the pack as the vehicle reads it: its voltage under load,
current, state of charge and the range left, with the robotaxi's own load (sensors, computer, cooling) on top of the
drive.

    pack       capacity_kwh usable; open-circuit voltage from ocv_empty_v (0 %) to ocv_full_v (100 %), roughly linear in
               between for this NMC pack; internal resistance internal_resistance_ohm (the pack's, warm)
    load       what the drive units draw (Truth.drive_power_w, + drawing, - regenerating) plus aux_load_w (the
               autonomy computer, the sensors and their cleaning, the cabin and thermal system)
    limits     discharge up to max_discharge_kw, charge (regen) up to max_charge_kw: beyond, power_scale < 1 asks the
               drive units to give less
    reserve    reserve_pct of the capacity kept back: low when below it

Gives: pack_v, pack_a, power_w, soc (0..1), energy_wh_used, low. Truth it needs: drive_power_w (n,).
"""
import esasim_component as ec


class Component(ec.Sensor):
    gives = ("pack_v", "pack_a", "power_w", "soc", "energy_wh_used", "low")
    needs = ("drive_power_w",)

    def __init__(self, s, n, dev, dt, g, train, robot):
        import torch
        super().__init__(s, n, dev, dt, g, train, robot)
        self.soc = torch.full((n,), float(s["start_soc_pct"]) / 100.0, **self.f)
        self.used = torch.zeros(n, **self.f)
        self.v = torch.zeros(n, **self.f)
        self.i = torch.zeros(n, **self.f)
        self.pw = torch.zeros(n, **self.f)

    def ocv(self):
        s = self.s
        return float(s["ocv_empty_v"]) + (float(s["ocv_full_v"]) - float(s["ocv_empty_v"])) * self.soc

    def update(self, tr):
        import torch
        tr.need(self.needs, "E-GMP battery")
        s = self.s
        p = tr.drive_power_w.to(self.dev).reshape(self.n) + float(s["aux_load_w"])
        p = p.clamp(-float(s["max_charge_kw"]) * 1000, float(s["max_discharge_kw"]) * 1000)
        E, R = self.ocv(), float(s["internal_resistance_ohm"])
        # P = V I, V = E - I R  ->  I = (E - sqrt(E^2 - 4 R P)) / (2 R)
        disc = (E * E - 4 * R * p).clamp(min=0)
        self.i = (E - disc.sqrt()) / (2 * R)
        self.v = E - self.i * R
        self.pw = p
        self.soc = (self.soc - p * tr.dt / 3600.0 / (float(s["capacity_kwh"]) * 1000)).clamp(0, 1)
        self.used = self.used + p * tr.dt / 3600.0
        self.soc[tr.fresh] = float(s["start_soc_pct"]) / 100.0
        self.used[tr.fresh] = 0.0

    def read(self):
        return {"pack_v": self.v, "pack_a": self.i, "power_w": self.pw, "soc": self.soc, "energy_wh_used": self.used,
                "low": self.soc * 100 < float(self.s["reserve_pct"])}
