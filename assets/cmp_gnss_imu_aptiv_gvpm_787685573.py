# ── EsaSim block ──────────────────────────────────────────────────────
# GNSS/IMU · Aptiv GVPM (ws-gnss-imu-aptiv-gvpm) · version 1 · sensor, Python: class Component(Sensor)
# Aptiv Global Vehicle Positioning Module
# The robotaxi's positioning: RTK-class GNSS fused with an automotive IMU: position, velocity, heading, rates.
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-11
#
# A part: it runs inside the blocks that hold it (ctx.parts["name"] there), batched over the copies of a robot.
# Settings self.s["key"] (in a Component), or the settings given to the functions
#   gnss_rate_hz number    GNSS rate = 10 Hz (assumed)
#   gnss_h_sigma_m number    Horizontal position (1 sigma) = 0.03 m (assumed)
#   gnss_v_sigma_m number    Vertical position (1 sigma) = 0.05 m (assumed)
#   gnss_vel_sigma_mps number    Velocity (1 sigma) = 0.03 m/s (assumed)
#   gnss_latency_ms number    GNSS latency = 50 ms (assumed)
#   imu_rate_hz number    IMU rate = 100 Hz (assumed)
#   imu_latency_ms number    IMU latency = 5 ms (assumed)
#   gyro_noise_dps_rthz number    Gyro noise density = 0.005 deg/s/rtHz (assumed)
#   gyro_bias_dps number    Gyro bias (per unit, up to) = 0.05 deg/s (assumed)
#   accel_noise_ug_rthz number    Accelerometer noise density = 100 ug/rtHz (assumed)
#   accel_bias_mg number    Accelerometer bias (per unit, up to) = 5 mg (assumed)
#   heading_sigma_deg number    Heading (1 sigma) = 0.1 deg (assumed)
#   attitude_sigma_deg number    Roll and pitch (1 sigma) = 0.05 deg (assumed)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""Aptiv Global Vehicle Positioning Module (GVPM) · the robotaxi's GNSS receiver and IMU, as the autonomy computer
reads them: where the car is, how fast it goes, its heading, and the inertial rates and accelerations.

    GNSS   position at gnss_rate_hz with gnss_h_sigma_m / gnss_v_sigma_m (1 sigma; RTK-corrected class), velocity with
           gnss_vel_sigma_mps, latency gnss_latency_ms; between fixes the module dead-reckons on the IMU (here: the
           last fix moved by the integrated velocity, its error growing with drift_mps2)
    IMU    angular rate (gyro_noise_dps_rthz white noise, a bias per unit up to gyro_bias_dps) and specific force
           (accel_noise_ug_rthz, bias up to accel_bias_mg) at imu_rate_hz
    attitude  heading and attitude from the fused solution: heading_sigma_deg, attitude_sigma_deg
Gives: pos_w (n, 3), vel_w (n, 3), heading_rad (n,), quat (n, 4), gyro_b (n, 3), accel_b (n, 3), speed_mps (n,).
Truth it needs: base_pos_w, base_lin_vel_w, base_quat, base_ang_vel_b, base_lin_acc_b (specific force, body frame).
"""
import math
import esasim_component as ec


class Component(ec.Sensor):
    gives = ("pos_w", "vel_w", "heading_rad", "quat", "gyro_b", "accel_b", "speed_mps")
    needs = ("base_pos_w", "base_lin_vel_w", "base_quat", "base_ang_vel_b", "base_lin_acc_b")

    def __init__(self, s, n, dev, dt, g, train, robot):
        import torch
        super().__init__(s, n, dev, dt, g, train, robot)
        self.gb = self.uniform(-1, 1, n, 3) * math.radians(float(s["gyro_bias_dps"]))
        self.ab = self.uniform(-1, 1, n, 3) * float(s["accel_bias_mg"]) * 9.80665e-3
        self.gn = math.radians(ec.white(float(s["gyro_noise_dps_rthz"]), float(s["imu_rate_hz"]) / 2))
        self.an = ec.white(float(s["accel_noise_ug_rthz"]) * 9.80665e-6, float(s["imu_rate_hz"]) / 2)
        self.fix = ec.Timing(n, 6, dt, float(s["gnss_rate_hz"]), float(s["gnss_latency_ms"]) / 1000.0, dev)
        self.imu = ec.Timing(n, 6, dt, float(s["imu_rate_hz"]), float(s["imu_latency_ms"]) / 1000.0, dev)
        self.att = ec.Timing(n, 4, dt, float(s["imu_rate_hz"]), float(s["imu_latency_ms"]) / 1000.0, dev)
        self.drift = torch.zeros(n, 3, **self.f)
        self.since = torch.zeros(n, **self.f)

    def update(self, tr):
        import torch
        tr.need(self.needs, "Aptiv GVPM")
        s = self.s
        p = tr.base_pos_w.to(self.dev) + self.normal(self.n, 3) * torch.tensor([float(s["gnss_h_sigma_m"])] * 2 + [float(s["gnss_v_sigma_m"])], **self.f)
        v = tr.base_lin_vel_w.to(self.dev) + self.normal(self.n, 3) * float(s["gnss_vel_sigma_mps"])
        self.fix.push(torch.cat([p, v], -1), tr.fresh)
        w = tr.base_ang_vel_b.to(self.dev) + self.gb + self.normal(self.n, 3) * self.gn
        a = tr.base_lin_acc_b.to(self.dev) + self.ab + self.normal(self.n, 3) * self.an
        self.imu.push(torch.cat([w, a], -1), tr.fresh)
        # attitude: the truth turned by a small error (heading and tilt sigmas)
        e = self.normal(self.n, 3) * torch.tensor([math.radians(float(s["attitude_sigma_deg"]))] * 2 + [math.radians(float(s["heading_sigma_deg"]))], **self.f)
        dq = torch.cat([torch.ones(self.n, 1, **self.f), e / 2], -1)
        dq = dq / dq.norm(dim=-1, keepdim=True)
        self.att.push(ec.quat_mul(tr.base_quat.to(self.dev), dq), tr.fresh)
        self.truth_v = tr.base_lin_vel_w.to(self.dev)

    def read(self):
        import torch
        f = self.fix.get()
        im = self.imu.get()
        q = self.att.get()
        q = q / q.norm(dim=-1, keepdim=True)
        w_, x_, y_, z_ = q.unbind(-1)
        hd = torch.atan2(2 * (w_ * z_ + x_ * y_), 1 - 2 * (y_ * y_ + z_ * z_))
        return {"pos_w": f[:, :3], "vel_w": f[:, 3:], "heading_rad": hd, "quat": q, "gyro_b": im[:, :3], "accel_b": im[:, 3:],
                "speed_mps": f[:, 3:5].norm(dim=-1)}
