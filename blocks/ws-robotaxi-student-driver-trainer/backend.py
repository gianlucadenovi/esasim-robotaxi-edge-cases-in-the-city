# ── EsaSim block ──────────────────────────────────────────────────────
# Robotaxi student driver trainer (ws-robotaxi-student-driver-trainer) · version 18 · worker block, Python: def run(ctx)
# Trains a driver network from the robotaxi's own sensors (10 cameras, lidar grid, motion, next turn) by imitating the teacher
# Workspace: Gianluca De Novi's workspace · Author: Gianluca De Novi
# Saved: 2026-12-15
#
# Inputs   ctx.inputs["id"] is a list of files: .path .name .size .read_text() .read_json()
#   records     Files (npz, json)         Records · several · the record drives' results (shard_*.npz): each drive is kept whole in training or checking
#   init        Files (pt, json)          Start from · several · optional · optional: a previous student (student_ts.pt) to go on training from, for a DAgger round
# Outputs  ctx.output("id", "name.ext") is the path to write; ctx.write_json / ctx.write_text
#   model       Files (pt)                Student · student.pt: the weights with the best checking loss
#   result      Files (json, png)         Training
#   telemetry   Live telemetry            ctx.telemetry("channel", data) while it runs
# Settings ctx.params["key"]
#   epochs      number    Epochs = 10
#   batch       number    Batch = 16
#   lr          number    Learning rate = 0.0003
#   val_share   number    Drives kept for checking = 0.2
#   pretrained  select    Start from ImageNet weights = "true" of true | false
#   cuda_torch  select    Use the GPU (CUDA torch) = "true" of true | false
#   seed        number    Seed = 1
# Runs on  NVIDIA GPU. Return a dict to fill the "result" output.
# Packages torch, numpy, pillow, matplotlib (installed by the worker with pip when missing)
# EsaSim rewrites these lines from the block's definition each time it is saved: change the definition, not them.
# ── end of EsaSim block header ────────────────────────────────────────

"""The robotaxi's student driver: trains a network that drives from the car's own sensors only, by imitating the teacher.

Inputs (all from the car's sensors or its navigation): the ten cameras, the lidars' bird's-eye grid, the car's own motion
(wheel speed, yaw rate, accelerations, steering angle) and the next turn (straight / left / right / arrive, how far, how
far to the destination). Outputs: steering, drive, brake and target speed, as the teacher gave them. Side outputs, learnt
from what the teacher knew but never given to the student: the light for its lane, how far the stop line is, how far the
obstacle in its path is (they make it look for the right things in the pictures).

Data: the record drives' shard_*.npz (from the robotaxi block with cameras = record). Every drive's shards are kept
whole in either the training or the validation set (by its seed), so the validation drives are ones it never saw."""
import json
import math
import os
import time

TURNS = 4
LIGHTS = 4


RESNET18_URL = "https://download.pytorch.org/models/resnet18-f37072fd.pth"


def resnet18(torch, pretrained=True):
    """ResNet-18 in plain torch, with torchvision's layer names (so its ImageNet weights load as they are)"""
    import torch.nn as nn

    class Basic(nn.Module):
        def __init__(self, cin, cout, stride):
            super().__init__()
            self.conv1 = nn.Conv2d(cin, cout, 3, stride, 1, bias=False); self.bn1 = nn.BatchNorm2d(cout)
            self.conv2 = nn.Conv2d(cout, cout, 3, 1, 1, bias=False); self.bn2 = nn.BatchNorm2d(cout)
            self.relu = nn.ReLU(inplace=True)
            self.downsample = (nn.Sequential(nn.Conv2d(cin, cout, 1, stride, bias=False), nn.BatchNorm2d(cout))
                               if stride != 1 or cin != cout else None)

        def forward(self, x):
            y = self.relu(self.bn1(self.conv1(x)))
            y = self.bn2(self.conv2(y))
            return self.relu(y + (x if self.downsample is None else self.downsample(x)))

    class R18(nn.Module):
        def __init__(self):
            super().__init__()
            self.conv1 = nn.Conv2d(3, 64, 7, 2, 3, bias=False); self.bn1 = nn.BatchNorm2d(64); self.relu = nn.ReLU(inplace=True)
            self.maxpool = nn.MaxPool2d(3, 2, 1)
            self.layer1 = nn.Sequential(Basic(64, 64, 1), Basic(64, 64, 1))
            self.layer2 = nn.Sequential(Basic(64, 128, 2), Basic(128, 128, 1))
            self.layer3 = nn.Sequential(Basic(128, 256, 2), Basic(256, 256, 1))
            self.layer4 = nn.Sequential(Basic(256, 512, 2), Basic(512, 512, 1))

    r = R18()
    if pretrained:
        sd = torch.hub.load_state_dict_from_url(RESNET18_URL, progress=False, map_location="cpu")
        r.load_state_dict({k: v for k, v in sd.items() if not k.startswith("fc.")})
    return r


ROUTE_N = 8          # the navigation's route ahead: 8 points (x ahead, y left, m), 5 m apart
TURN_NAMES = ["straight", "left", "right", "arrive"]
LIGHT_NAMES = ["none", "green", "yellow", "red"]


def sample_panel(rows, names, title):
    """a page to watch the student learn: for each sample the front and wide cameras, the lidar grid, and what the
    teacher did against what the student would do (steering, target speed, brake, the light it reads)"""
    import io
    import numpy as np
    from PIL import Image, ImageDraw
    fi = names.index("cam front") if "cam front" in names else 0
    wi = names.index("cam wide") if "cam wide" in names else min(1, len(names) - 1)
    CW, CH, B, IW = 384, 216, 216, 330
    page = Image.new("RGB", (2 * CW + B + IW, 26 + CH * len(rows)), (14, 16, 20))
    dr = ImageDraw.Draw(page)
    dr.text((8, 7), title, fill=(235, 237, 242))
    green, orange, grey, white = (70, 200, 120), (255, 150, 60), (120, 126, 138), (230, 232, 236)
    for r, s in enumerate(rows):
        y0 = 26 + r * CH
        for k, ci in enumerate((fi, wi)):
            o, ln = s["off"][ci]
            im = Image.open(io.BytesIO(s["jpg"][o:o + ln].tobytes())).convert("RGB").resize((CW, CH))
            page.paste(im, (k * CW, y0))
            dr.rectangle([k * CW, y0, k * CW + 8 + 7 * len(names[ci]), y0 + 15], fill=(0, 0, 0))
            dr.text((k * CW + 4, y0 + 2), names[ci], fill=white)
        top = s["bev"][0][::-1].astype(np.float32)          # ahead up, left on the left
        g = np.clip(top * 3, 0, 255).astype(np.uint8)
        rgb = np.stack([g, g, np.clip(g.astype(np.int32) + 40 * (top > 0), 0, 255).astype(np.uint8)], -1)
        bev = Image.fromarray(rgb).resize((B, B), Image.NEAREST)
        page.paste(bev, (2 * CW, y0))
        cx, cy = 2 * CW + B // 2, y0 + int(B * (1 - 16 / 64.0))     # the car: 16 m from the bottom of 64 m
        dr.rectangle([cx - 3, cy - 6, cx + 3, cy + 6], fill=green)
        dr.text((2 * CW + 4, y0 + 2), "lidar (top view)", fill=white)
        x0 = 2 * CW + B + 12
        t, p = s["act"], s["pred"]
        dr.text((x0, y0 + 6), "speed %.0f km/h   next: %s in %.0f m" % (s["ego"][0] * 3.6, TURN_NAMES[int(s["nav"][0]) % 4], s["nav"][1]), fill=white)
        # steering: two needles on a dial (teacher green, student orange); full scale +-35 deg
        dx, dy, R = x0 + 60, y0 + 100, 50
        dr.arc([dx - R, dy - R, dx + R, dy + R], 180, 360, fill=grey, width=2)
        for v, col in ((t[0], green), (p[0], orange)):
            a = math.radians(-90 - max(-1.0, min(1.0, float(v) / math.radians(35))) * 80)
            dr.line([dx, dy, dx + R * math.cos(a), dy + R * math.sin(a)], fill=col, width=4)
        dr.text((dx - 52, dy + 8), "steer %+.1f / %+.1f deg" % (math.degrees(t[0]), math.degrees(p[0])), fill=white)
        # bars: target speed (0..50 km/h) and brake (0..1)
        bx = x0 + 150
        for k, (lab, tv, pv, full) in enumerate((("target km/h", t[3] * 3.6, p[3] * 3.6, 50.0), ("brake", t[2], p[2], 1.0), ("drive", t[1], p[1], 1.0))):
            yy = y0 + 40 + k * 42
            dr.text((bx, yy), "%s  %.2g / %.2g" % (lab, tv, pv), fill=white)
            for q, (v, col) in enumerate(((tv, green), (pv, orange))):
                w = int(150 * max(0.0, min(1.0, abs(float(v)) / full)))
                dr.rectangle([bx, yy + 14 + q * 9, bx + 150, yy + 20 + q * 9], fill=(34, 38, 46))
                dr.rectangle([bx, yy + 14 + q * 9, bx + w, yy + 20 + q * 9], fill=col)
        lt, lp = LIGHT_NAMES[int(s["aux"][0]) % 4], LIGHT_NAMES[int(s["light"]) % 4]
        dr.text((x0, y0 + 170), "light: %s / read %s" % (lt, lp), fill=green if lt == lp else (255, 90, 90))
        dr.text((x0, y0 + 190), "teacher", fill=green); dr.text((x0 + 60, y0 + 190), "student", fill=orange)
        dr.line([0, y0, page.width, y0], fill=(40, 44, 52))
    return page


def picture_telemetry(page, limit=42000):
    """the page as a data URL small enough for a telemetry item (60 KB): lower quality, then smaller"""
    import base64
    import io
    im = page
    for scale in (1.0, 0.8, 0.65, 0.5, 0.4):
        if scale < 1.0:
            im = page.resize((max(1, int(page.width * scale)), max(1, int(page.height * scale))))
        for q in (70, 55, 40):
            b = io.BytesIO(); im.save(b, "JPEG", quality=q)
            u = "data:image/jpeg;base64," + base64.b64encode(b.getvalue()).decode()
            if len(u) <= limit:
                return u
    return u


def use_cuda_torch(ctx, install=True):
    """a CUDA build of torch for this worker, kept in its cache (data/cache/torch-cuda, as the grasping blocks keep it):
    put first on the path before torch is imported; installed there once if missing (pip's own torch is the CPU build)"""
    import subprocess
    import sys
    here = os.path.abspath(os.getcwd())
    jobs = os.path.dirname(os.path.dirname(here))
    base = os.path.dirname(jobs) if os.path.basename(jobs).lower() == "jobs" else os.path.dirname(here)
    target = os.path.join(base, "cache", "torch-cuda")
    try:
        smi = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True, timeout=20).stdout.strip()
    except Exception:
        smi = ""
    if not smi:
        return None
    if not os.path.isdir(os.path.join(target, "torch")) and install:
        ctx.log("Installing a CUDA build of torch for this worker's GPU (%s) into %s, once ..." % (smi.splitlines()[0], target))
        r = subprocess.run([sys.executable, "-m", "pip", "install", "--no-deps", "--upgrade", "--target", target, "torch==2.14.1",
                            "--index-url", "https://download.pytorch.org/whl/cu126"], capture_output=True, text=True)
        ctx.log("pip: %s %s" % (r.returncode, (r.stdout + r.stderr)[-400:]))
    if os.path.isdir(os.path.join(target, "torch")):
        sys.path.insert(0, target)
        return target
    return None


def build_model(n_cams, torch, pretrained=True, bev_ch=2, nav_lim=False):
    import torch.nn as nn

    class Student(nn.Module):
        def __init__(self):
            super().__init__()
            r = resnet18(torch, pretrained)
            self.cam = nn.Sequential(r.conv1, r.bn1, r.relu, r.maxpool, r.layer1, r.layer2, r.layer3, r.layer4)  # 512 x H/32 x W/32
            self.cam_proj = nn.Sequential(nn.Conv2d(512, 128, 1), nn.ReLU(), nn.AdaptiveAvgPool2d((2, 4)))     # 128 x 2 x 4 a camera
            self.cam_emb = nn.Parameter(torch.zeros(n_cams, 128 * 8))
            self.bev = nn.Sequential(nn.Conv2d(bev_ch, 32, 5, 2, 2), nn.ReLU(), nn.Conv2d(32, 64, 3, 2, 1), nn.ReLU(),
                                     nn.Conv2d(64, 128, 3, 2, 1), nn.ReLU(), nn.Conv2d(128, 128, 3, 2, 1), nn.ReLU(),
                                     nn.AdaptiveAvgPool2d((4, 4)), nn.Flatten())                                  # 2048
            self.nav_lim = bool(nav_lim)          # the street's speed limit as an input (m/s)
            self.ego = nn.Sequential(nn.Linear(5 + TURNS + 2 + (1 if nav_lim else 0) + 2 * ROUTE_N, 128), nn.ReLU(), nn.Linear(128, 128), nn.ReLU())
            self.cam_red = nn.Linear(128 * 8, 128 * 2)
            self.trunk = nn.Sequential(nn.Linear(n_cams * 256 + 2048 + 128, 1024), nn.ReLU(), nn.Dropout(0.2),
                                       nn.Linear(1024, 512), nn.ReLU())
            self.act = nn.Linear(512, 4)          # steer, drive, brake, target speed
            self.light = nn.Linear(512, LIGHTS)
            self.dist = nn.Linear(512, 2)         # stop line, obstacle (m / 50)
            self.lane = nn.Linear(512, 2)         # where it is in its lane: m left of the lane's line, heading error (rad); learnt only
            # its own motion as an input: the wheel speed and the acceleration ahead only. The steering angle, the yaw rate and
            # the sideways acceleration all tell what it is already steering, which the teacher's next command nearly repeats:
            # with them the network learns to copy its own steering ("keep doing what I do") instead of looking at the road
            self.register_buffer("ego_mask", torch.tensor([1.0, 0.0, 1.0, 0.0, 0.0]).view(1, 5))
            self.register_buffer("mean", torch.tensor([0.485, 0.456, 0.406]).view(1, 3, 1, 1))
            self.register_buffer("std", torch.tensor([0.229, 0.224, 0.225]).view(1, 3, 1, 1))

        def forward(self, cams, bev, ego, nav, route):
            B, C = cams.shape[:2]
            x = (cams.flatten(0, 1).float() / 255.0 - self.mean) / self.std        # (B*C, 3, H, W)
            f = self.cam_proj(self.cam(x)).flatten(1).view(B, C, -1) + self.cam_emb  # (B, C, 1024)
            f = torch.relu(self.cam_red(f)).flatten(1)                                # (B, C*256)
            b = self.bev(bev.float() / 64.0)
            turn = torch.nn.functional.one_hot(nav[:, 0].long().clamp(0, TURNS - 1), TURNS).float()
            if self.nav_lim:
                e = self.ego(torch.cat([ego * self.ego_mask, turn, nav[:, 1:3] / 200.0, nav[:, 3:4] / 15.0, route.flatten(1) / 20.0], 1))
            else:
                e = self.ego(torch.cat([ego * self.ego_mask, turn, nav[:, 1:3] / 200.0, route.flatten(1) / 20.0], 1))
            h = self.trunk(torch.cat([f, b, e], 1))
            a = self.act(h)
            act = torch.stack([0.62 * torch.tanh(a[:, 0]), torch.tanh(a[:, 1]), torch.sigmoid(a[:, 2]),
                               torch.nn.functional.softplus(a[:, 3])], 1)
            return act, self.light(h), self.dist(h), self.lane(h)

    return Student()


def load_record(paths, log):
    """the shards, grouped by drive (its folder): a list of drives, each a dict of arrays (JPEG bytes kept compressed)"""
    import numpy as np
    by = {}
    for p in sorted(paths):
        if os.path.basename(p).startswith("shard_") and p.endswith(".npz"):
            by.setdefault(os.path.dirname(p), []).append(p)
    drives = []
    for folder, shards in sorted(by.items()):
        parts = []
        for s in sorted(shards):
            try:
                parts.append(dict(np.load(s)))
            except Exception as e:                     # a shard cut short (a full disk, a stopped drive): left out
                log("shard %s left out: %s" % (s, e))
        if not parts:
            continue
        jpg, offs, pos = [], [], 0
        for z in parts:
            offs.append(z["jpg_off"] + np.array([pos, 0])); jpg.append(z["jpg"]); pos += len(z["jpg"])
        d = {k: np.concatenate([z[k] for z in parts]) for k in ("t", "bev", "ego", "nav", "act", "aux", "flags", "world")}
        d["route"] = (np.concatenate([z["route"] for z in parts]).astype(np.float32) if all("route" in z for z in parts)
                      else np.zeros((len(d["t"]), ROUTE_N, 2), np.float32))
        d["has_route"] = all("route" in z for z in parts)
        mp = os.path.join(folder, "dataset.json")
        d["meta"] = json.load(open(mp)) if os.path.exists(mp) else {}
        d["jpg"], d["jpg_off"], d["cam_names"], d["folder"] = np.concatenate(jpg), np.concatenate(offs), [str(s) for s in parts[0]["cam_names"]], folder
        d["act"] = d["act"][:, [2, 0, 1, 3]]     # recorded as [drive, brake, steer, target]: the network's order is [steer, drive, brake, target]
        drives.append(d)
        log("drive %s: %d samples" % (folder[-40:], len(d["t"])))
    return drives


def run(ctx):
    import io
    import numpy as np
    P = ctx.params
    if str(P.get("cuda_torch", "true")).lower() != "false":
        cu = use_cuda_torch(ctx)
        if cu:
            ctx.log("CUDA torch from %s" % cu)
    import torch
    from PIL import Image
    files = [str(f.path) for f in ctx.inputs.get("records", []) or []]
    drives = load_record(files, ctx.log)
    if not drives:
        raise RuntimeError("no shard_*.npz in Records: wire the record drives' results")
    rng = np.random.default_rng(int(P.get("seed", 1)))

    def pad_aux(a):                      # [light, stop line m, obstacle m, lane offset m, heading error rad, has lane]
        a = np.asarray(a, np.float32)
        if len(a) >= 5:
            return np.r_[a[:5], 1.0].astype(np.float32)
        return np.r_[a[:3], 0.0, 0.0, 0.0].astype(np.float32)
    # how much each sample counts: standing still (mostly at red lights) less, the teacher's recoveries (after it was
    # pushed off its line while recording) more; a moment with a hit is left out
    n_rec = 0
    for d in drives:
        n = len(d["t"])
        w = np.ones(n, np.float32)
        still = (np.abs(d["ego"][:, 0]) < 0.3) & (d["act"][:, 3] < 0.3)
        w[still] = float(P.get("still_weight", 0.3))
        fl = d.get("flags")
        if fl is not None and fl.shape[1] >= 3:
            rec_ = fl[:, 2] > 0
            w[rec_] *= float(P.get("recovery_weight", 2.0)); n_rec += int(rec_.sum())
            # the seconds before a hit: what the teacher did there (brake, steer away) is what matters most
            hits = np.flatnonzero((fl[:, 0] > 0) | (fl[:, 1] > 0))      # a hit, or a wheel on a kerb
            for h_ in hits:
                w[max(0, h_ - 15):h_] *= 4.0
            w[(fl[:, 0] > 0) | (fl[:, 1] > 0)] = 0.0
        d["w"] = w
    ctx.log("Sample weights: %d standing still (x%.1f), %d recovering from a push (x%.1f)"
            % (sum(int(((np.abs(d["ego"][:, 0]) < 0.3) & (d["act"][:, 3] < 0.3)).sum()) for d in drives), float(P.get("still_weight", 0.3)),
               n_rec, float(P.get("recovery_weight", 2.0))))
    nval = max(1, int(round(len(drives) * float(P.get("val_share", 0.2))))) if len(drives) > 1 else 0
    order = rng.permutation(len(drives))
    val_d = [drives[i] for i in order[:nval]]
    trn_d = [drives[i] for i in order[nval:]]
    if not val_d:                                     # one drive only: its last fifth for checking
        d = drives[0]; n = len(d["t"]); cut = int(n * 0.8)
        sl = lambda d, a, b: {k: (v[a:b] if isinstance(v, np.ndarray) and len(v) == n else v) for k, v in d.items()}
        trn_d, val_d = [sl(d, 0, cut)], [sl(d, cut, n)]
    idx = lambda ds: [(i, j) for i, d in enumerate(ds) for j in range(len(d["t"])) if d["w"][j] > 0]
    trn_i, val_i = idx(trn_d), idx(val_d)
    names = drives[0]["cam_names"]
    o0, l0 = drives[0]["jpg_off"][0, 0]
    img_hw = list(np.asarray(Image.open(io.BytesIO(drives[0]["jpg"][o0:o0 + l0].tobytes()))).shape[:2])
    ctx.log("Student: %d drives for training (%d samples), %d for checking (%d samples); cameras: %s"
            % (len(trn_d), len(trn_i), len(val_d), len(val_i), ", ".join(names)))
    dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    ctx.log("Training on %s" % (torch.cuda.get_device_name(0) if dev.type == "cuda" else "the CPU"))

    def batch(ds, items, aug):
        cams, bev, ego, nav, act, aux, wts, rts = [], [], [], [], [], [], [], []
        for (i, j) in items:
            d = ds[i]
            ims = []
            for c in range(len(names)):
                o, ln = d["jpg_off"][j, c]
                im = np.asarray(Image.open(io.BytesIO(d["jpg"][o:o + ln].tobytes())).convert("RGB"))
                ims.append(im)
            ims = np.stack(ims)
            if aug:                                  # light and colour vary: brightness, contrast, a colour cast
                g = rng.uniform(0.7, 1.3); c0 = rng.uniform(0.8, 1.2); cast = rng.uniform(0.92, 1.08, 3)
                ims = np.clip((ims.astype(np.float32) - 128) * c0 + 128 * g, 0, 255) * cast
                ims = np.clip(ims, 0, 255).astype(np.uint8)
            cams.append(ims.transpose(0, 3, 1, 2)); bev.append(d["bev"][j]); ego.append(d["ego"][j]); nav.append(d["nav"][j])
            act.append(d["act"][j]); aux.append(pad_aux(d["aux"][j])); wts.append(d["w"][j]); rts.append(d["route"][j])
        T = lambda a, dt=torch.float32: torch.as_tensor(np.stack(a), dtype=dt, device=dev)
        batch.last_w = T(wts); batch.last_route = T(rts)
        return T(cams, torch.uint8), T(bev, torch.uint8), T(ego), T(nav), T(act), T(aux)

    bev_ch = int(drives[0]["bev"].shape[1])
    if any(int(d["bev"].shape[1]) != bev_ch for d in drives):
        raise RuntimeError("the record drives have lidar grids of different kinds (2 and 3 channels): record them again with the same drive block")
    ctx.log("Lidar grid: %d channels%s" % (bev_ch, " (height, returns, lane paint seen by the lidar)" if bev_ch == 3 else " (height, returns)"))
    nav_lim = all(d["nav"].shape[1] >= 4 for d in drives)
    ctx.log("Navigation input: %s" % ("next turn, distances and the street's speed limit" if nav_lim else "next turn and distances (no speed limit in these records)"))
    model = build_model(len(names), torch, pretrained=str(P.get("pretrained", "true")).lower() != "false", bev_ch=bev_ch, nav_lim=nav_lim).to(dev)
    # a DAgger round: start from the previous student (its TorchScript keeps the same weight names) rather than from scratch
    init = [str(f.path) for f in ctx.inputs.get("init", []) or [] if str(f.path).endswith("student_ts.pt")]
    if init:
        try:
            sd = torch.jit.load(init[0], map_location="cpu").state_dict()
            mine = model.state_dict()
            ok = {k_: v_ for k_, v_ in sd.items() if k_ in mine and tuple(mine[k_].shape) == tuple(v_.shape)}
            model.load_state_dict(ok, strict=False)
            ctx.log("Starting from the previous student (%s): %d of %d weights taken." % (os.path.basename(init[0]), len(ok), len(mine)))
        except Exception as e:
            ctx.log("The previous student could not be loaded (%s): starting from the ImageNet weights." % e)
    epochs, bs, lr = int(P.get("epochs", 10)), int(P.get("batch", 16)), float(P.get("lr", 3e-4))
    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    steps = epochs * max(1, len(trn_i) // bs)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lr, total_steps=max(steps, 1), pct_start=0.1)
    scaler = torch.amp.GradScaler("cuda", enabled=dev.type == "cuda")
    W = torch.tensor([4.0, 1.0, 1.0, 0.2], device=dev)       # steering matters most

    LIMIT = float(P.get("speed_limit_mps", 11.176))
    PEN = float(P.get("penalty_weight", 2.0))

    def penalties(a, aux, ego, nav=None):
        """what the student is penalized for, whatever the teacher did: commands that keep driving at something close
        ahead faster than it could stop for at 2 m/s2 (a collision coming), the limit exceeded, and accelerating or braking
        harder than the passenger comfort limits outside an emergency"""
        v = ego[:, 0].clamp(min=0.0)
        steer, drv, brk, tgt = a[:, 0], a[:, 1], a[:, 2], a[:, 3]
        obs = aux[:, 2]
        has = (obs >= 0).float()
        need = (v * v / (2.0 * (obs - 3.0).clamp(min=0.5)) / 9.0).clamp(0, 1) * has    # brake needed to stop 3 m short
        danger = (need > 0.12).float()
        p_hit = danger * (torch.relu(drv) * 3.0 + torch.relu(need - brk) * 3.0)
        lim = nav[:, 3] if (nav is not None and nav.shape[1] >= 4) else torch.full_like(v, LIMIT)
        p_speed = torch.relu(tgt - 0.95 * lim) / lim.clamp(min=1.0) + (v > lim - 0.5).float() * torch.relu(drv) * 3.0
        emerg = (need > 0.2).float()
        p_comfort = torch.relu(drv - 0.22) * 3.0 + (1 - emerg) * torch.relu(brk - 0.22) * 2.0
        if nav is not None:
            turn_ahead = ((nav[:, 0] == 1) | (nav[:, 0] == 2)).float()
            dturn = nav[:, 1].clamp(min=0.0)
            v_ok = torch.sqrt(4.2 ** 2 + 2.0 * 1.5 * dturn)                  # 15 km/h at the corner, slowing at 1.5 m/s2
            over = torch.relu(v - v_ok) * turn_ahead
            need_t = ((v * v - 4.2 ** 2) / (2.0 * dturn.clamp(min=2.0)) / 9.0).clamp(0, 1)
            p_speed = p_speed + (over > 0.3).float() * (torch.relu(drv) * 3.0 + torch.relu(need_t - brk) * 2.0)
        return p_hit, p_speed, p_comfort

    def losses(out, act, aux, w=None, ego=None, nav=None):
        a, lg, ds = out[0], out[1], out[2]
        w = torch.ones(len(act), device=act.device) if w is None else w
        wn = w / w.sum().clamp(min=1e-6)
        l_act = ((torch.abs(a - act) * W).sum(1) * wn).sum()
        if ego is not None and PEN > 0:
            ph, ps, pc = penalties(a, aux, ego, nav)
            losses.last = (float((ph * wn).sum()), float((ps * wn).sum()), float((pc * wn).sum()))
            l_act = l_act + PEN * ((ph + ps + pc) * wn).sum()
        lt = aux[:, 0].long().clamp(0, LIGHTS - 1)
        l_light = (torch.nn.functional.cross_entropy(lg, lt, reduction="none") * wn).sum()
        m = (aux[:, 1:3] >= 0).float()
        tgt = torch.clamp(aux[:, 1:3], 0, 100) / 50.0
        l_dist = (torch.abs(ds - tgt) * m).sum() / m.sum().clamp(min=1.0)
        if len(out) > 3:                                   # where it is in its lane (when the record has it)
            ml = aux[:, 5:6]
            tl = torch.stack([torch.clamp(aux[:, 3], -3, 3), torch.clamp(aux[:, 4], -1, 1) * 3.0], 1)
            l_dist = l_dist + (torch.abs(out[3] * torch.tensor([1.0, 3.0], device=act.device) - tl) * ml).sum() / ml.sum().clamp(min=1.0)
        return l_act, l_light, l_dist

    def evaluate(items=None):
        items = val_i if items is None else items
        model.eval()
        tot, n, err, acc = 0.0, 0, np.zeros(4), 0
        with torch.no_grad():
            for k in range(0, len(items), bs):
                it = items[k:k + bs]
                cams, bev, ego, nav, act, aux = batch(val_d, it, False)
                with torch.autocast(dev.type, enabled=dev.type == "cuda"):
                    out = model(cams, bev, ego, nav, batch.last_route)
                la, ll, ld = losses([o.float() for o in out], act, aux, ego=ego, nav=nav)
                tot += float(la + 0.3 * ll + 0.3 * ld) * len(it); n += len(it)
                err += (torch.abs(out[0].float() - act)).sum(0).cpu().numpy()
                acc += int((out[1].argmax(1) == aux[:, 0].long()).sum())
        model.train()
        return tot / max(n, 1), err / max(n, 1), acc / max(n, 1)

    # samples to watch: from the drives kept for checking, a turn, a red light, a straight run and one that changes
    vact = np.concatenate([d["act"] for d in val_d]); vaux = np.concatenate([d["aux"] for d in val_d])
    fixed = []
    for cond in (np.abs(vact[:, 0]) > 0.15, (vaux[:, 0] == 3) & (vact[:, 2] > 0.2), (np.abs(vact[:, 0]) < 0.03) & (vact[:, 3] > 5)):
        w = np.flatnonzero(cond)
        if len(w):
            fixed.append(val_i[int(w[len(w) // 2])])
    if not fixed:
        fixed = [val_i[0]]

    def show(step, ep_f, final=False):
        picks = fixed + [val_i[int(rng.integers(len(val_i)))]]
        cams, bev, ego, nav, act, aux = batch(val_d, picks, False)
        model.eval()
        with torch.no_grad():
            with torch.autocast(dev.type, enabled=dev.type == "cuda"):
                out = model(cams, bev, ego, nav, batch.last_route)
        model.train()
        pa, pl = out[0].float().cpu().numpy(), out[1].float().argmax(1).cpu().numpy()
        rows = []
        for q, (i, j) in enumerate(picks):
            d = val_d[i]
            rows.append({"jpg": d["jpg"], "off": d["jpg_off"][j], "bev": d["bev"][j], "ego": d["ego"][j], "nav": d["nav"][j],
                         "act": d["act"][j], "aux": d["aux"][j], "pred": pa[q], "light": pl[q]})
        title = "%s  -  epoch %.2f, step %d  (unseen drives; green: the teacher, orange: the student)" % ("Final" if final else "Learning", ep_f, step)
        page = sample_panel(rows, names, title)
        try:
            ctx.telemetry("student", {"image": picture_telemetry(page), "label": "epoch %.2f, step %d" % (ep_f, step), "t": round(time.time() - t0, 1)})
        except Exception as ex:
            ctx.log("live picture: %s" % ex)
        if final or step == 0:
            page.save(ctx.output("result", "samples_%s.jpg" % ("final" if final else "start")), quality=88)

    live_val = val_i[::max(1, len(val_i) // 480)]      # an even spread of the checking drives, for the live charts

    def val_telemetry(step, ep_f):
        vl, verr, vacc = evaluate(live_val)
        row = {"step": step, "epoch": round(ep_f, 2), "val_loss": round(vl, 4), "steer_err_deg": round(math.degrees(verr[0]), 2),
               "target_err_kmh": round(float(verr[3]) * 3.6, 2), "brake_err": round(float(verr[2]), 3), "light_right": round(float(vacc), 3)}
        try:
            ctx.telemetry("val", row)
        except Exception:
            pass
        return vl, verr, vacc

    hist, best, t0 = [], 1e9, time.time()
    per_ep = max(1, len(trn_i) // bs)
    step, last_pic, last_tel, run_tel, cnt_tel = 0, time.time(), time.time(), 0.0, 0
    last_val = time.time()
    val_telemetry(0, 0.0)
    show(0, 0.0)
    model.train()
    # the curriculum: the easy drives first (an empty street, clear weather), then the ordinary ones, then all (dense traffic,
    # rain, fog): it learns to keep its lane and follow its route before it has to deal with a crowd and bad weather
    def level(d):
        m = d.get("meta") or {}
        tc, wx = m.get("traffic_cars"), str(m.get("weather", "clear"))
        if tc is None:
            return 1
        if tc <= 2 and wx in ("clear", "cloudy"):
            return 0
        if tc >= 20 or wx in ("rain", "fog"):
            return 2
        return 1
    lv = [level(d) for d in trn_d]
    mode = str(P.get("curriculum", "skills")).lower()
    # the skills curriculum: the lessons one after another, each drawn more often while it is the lesson (the others stay
    # in, so nothing learnt is forgotten): 1 keep off what is in the way, 2 keep the lane, 3 follow the route, 4 stop for the
    # lights, 5 give way at crossings, 6 everything, as it comes. The hard drives (rain, fog, dense traffic) join at lesson 4
    LESSONS = [("obstacles", "something in its path within 25 m"), ("lane", "off its line, or coming back after a push"),
               ("route", "turning, or a turn close ahead"), ("lights", "a yellow or red light ahead"),
               ("give way", "waiting with no red light and nothing in its path"), ("driving", "all, as it comes")]

    def skills(d):
        a, x, nv, fl = d["act"], np.stack([pad_aux(v) for v in d["aux"]]), d["nav"], d.get("flags")
        obs = (x[:, 2] >= 0) & (x[:, 2] < 25)
        lane = (np.abs(x[:, 3]) > 0.3) * (x[:, 5] > 0)
        if fl is not None and fl.shape[1] >= 3:
            lane = lane | (fl[:, 2] > 0)
        route = (np.abs(a[:, 0]) > 0.08) | ((nv[:, 0] == 1) | (nv[:, 0] == 2)) & (nv[:, 1] < 30)
        lights = ((x[:, 0] == 2) | (x[:, 0] == 3)) & (x[:, 1] >= 0) & (x[:, 1] < 40)
        give = (a[:, 3] < 0.3) & ~lights & ~obs & (np.abs(d["ego"][:, 0]) < 1.0)
        return np.stack([obs, lane, route, lights, give]).astype(bool)
    for d in trn_d:
        d["skill"] = skills(d)
    if mode == "skills":
        tot = np.concatenate([d["skill"] for d in trn_d], 1)
        ctx.log("Curriculum (skills): samples per lesson: %s" % ", ".join("%s %d" % (LESSONS[k][0], int(tot[k].sum())) for k in range(5)))
    use_cur = mode in ("true", "levels") and len(set(lv)) > 1
    if use_cur:
        ctx.log("Curriculum: drives by level (0 easy, 1 ordinary, 2 hard): %s" % ", ".join("%s:%d" % (os.path.basename(os.path.dirname(d["folder"]))[:12], l) for d, l in zip(trn_d, lv)))
    for ep in range(epochs):
        stage = 2 if not use_cur else (0 if ep < max(1, round(0.25 * epochs)) else 1 if ep < max(2, round(0.5 * epochs)) else 2)
        if use_cur and not any(l <= stage for l in lv):
            stage = 2
        lesson = None
        if mode == "skills":                               # lessons 1-5 one epoch each (or a share of the epochs), then 6
            lesson = min(5, int(ep * 6 / max(epochs, 1))) if epochs < 6 else min(5, ep if ep < 5 else 5)
            stage = 2 if lesson >= 3 or len(set(lv)) == 1 else 1
        ok_d = set(i for i, l in enumerate(lv) if l <= stage)
        trn_now = [q for q, (i, j) in enumerate(trn_i) if i in ok_d]
        if lesson is not None and lesson < 5:              # this lesson's moments drawn 4 times as often
            pw = np.array([4.0 if trn_d[trn_i[q][0]]["skill"][lesson, trn_i[q][1]] else 1.0 for q in trn_now])
            pw *= np.array([max(trn_d[trn_i[q][0]]["w"][trn_i[q][1]], 0.05) for q in trn_now])
            perm = np.array(trn_now)[rng.choice(len(trn_now), size=len(trn_now), replace=True, p=pw / pw.sum())]
            ctx.log("epoch %d: lesson %d, %s (%s), drawn 4x; %d samples%s" % (ep + 1, lesson + 1, LESSONS[lesson][0], LESSONS[lesson][1], len(trn_now),
                                                                          "" if stage == 2 else ", hard drives not yet"))
            try:
                ctx.telemetry("lesson", {"step": step, "lesson": lesson + 1, "name": LESSONS[lesson][0]})
            except Exception:
                pass
        else:
            if use_cur:
                ctx.log("epoch %d: curriculum stage %d (%d samples)" % (ep + 1, stage, len(trn_now)))
            elif lesson is not None:
                ctx.log("epoch %d: lesson 6, driving (all, as it comes); %d samples" % (ep + 1, len(trn_now)))
            perm = np.array(trn_now)[rng.permutation(len(trn_now))]
        run_l, cnt = 0.0, 0
        for k in range(0, len(perm) - bs + 1, bs):
            it = [trn_i[q] for q in perm[k:k + bs]]
            cams, bev, ego, nav, act, aux = batch(trn_d, it, True)
            with torch.autocast(dev.type, enabled=dev.type == "cuda"):
                out = model(cams, bev, ego, nav, batch.last_route)
            la, ll, ld = losses([o.float() for o in out], act, aux, batch.last_w, ego=ego, nav=nav)
            loss = la + 0.3 * ll + 0.3 * ld
            opt.zero_grad(set_to_none=True)
            scaler.scale(loss).backward()
            scaler.unscale_(opt); torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            scaler.step(opt); scaler.update(); sched.step()
            run_l += float(loss.detach()); cnt += 1
            step += 1; run_tel += float(loss.detach()); cnt_tel += 1
            if time.time() - last_tel > 5:            # the training loss, live, about every 5 s
                try:
                    ctx.telemetry("train", {"step": step, "epoch": round(step / per_ep, 3), "train_loss": round(run_tel / cnt_tel, 4),
                                            "lr": float(sched.get_last_lr()[0]), "samples_per_s": round(cnt_tel * bs / (time.time() - last_tel), 1)})
                except Exception:
                    pass
                run_tel, cnt_tel, last_tel = 0.0, 0, time.time()
                ctx.progress(int(100 * step / max(steps, 1)), "epoch %d of %d, step %d" % (ep + 1, epochs, step))
            if time.time() - last_val > 120:          # the checking charts, about every 2 min (on an even spread of the checking drives)
                val_telemetry(step, step / per_ep); last_val = time.time()
            if time.time() - last_pic > 45:           # what the student would do on the samples, about every 45 s
                show(step, step / per_ep); last_pic = time.time()
        vl, verr, vacc = evaluate()                      # the whole of the checking drives: picks the best weights
        val_telemetry(step, ep + 1.0); last_val = time.time()
        hist.append({"epoch": ep + 1, "train_loss": round(run_l / max(cnt, 1), 4), "val_loss": round(vl, 4),
                     "val_mae_steer_deg": round(math.degrees(verr[0]), 2), "val_mae_drive": round(float(verr[1]), 3),
                     "val_mae_brake": round(float(verr[2]), 3), "val_mae_target_kmh": round(float(verr[3]) * 3.6, 2),
                     "val_light_accuracy": round(float(vacc), 3), "minutes": round((time.time() - t0) / 60, 1)})
        ctx.log("epoch %d: %s" % (ep + 1, json.dumps(hist[-1])))
        ctx.progress(int(100 * (ep + 1) / epochs), "epoch %d of %d, checking loss %.3f" % (ep + 1, epochs, vl))
        if vl < best:
            best = vl
            torch.save({"state": model.state_dict(), "cams": names, "img": img_hw,
                        "inputs": "cameras (uint8 RGB, 10 x 3 x H x W), bev (2 x 128 x 128 uint8), ego [5], nav [3]",
                        "epoch": ep + 1, "val_loss": vl}, ctx.output("model", "student.pt"))
    # the best weights as a self-contained TorchScript driver (the drive block loads it without this code)
    try:
        ck = torch.load(ctx.output("model", "student.pt"), map_location=dev)
        model.load_state_dict(ck["state"]); model.eval()
        cams, bev, ego, nav, act, aux = batch(val_d, val_i[:1], False)
        with torch.no_grad():
            ts = torch.jit.trace(model.float(), (cams, bev, ego, nav, batch.last_route), check_trace=False)
        ts.save(ctx.output("model", "student_ts.pt"))
        ctx.write_json("model", "student.json", {"cams": names, "img_hw": img_hw, "epoch": ck["epoch"], "val_loss": ck["val_loss"],
                                                  "inputs": "cams (1, 10, 3, H, W) uint8 RGB in this order; bev (1, 2, 128, 128) uint8; ego (1, 5) float; nav (1, 3) float; route (1, 8, 2) float",
                                                  "outputs": "act (1, 4): steer rad, drive -1..1, brake 0..1, target m/s; light logits (1, 4); distances (1, 2) /50 m"})
        ctx.log("Student exported as TorchScript (epoch %d)." % ck["epoch"])
        model.to(dev)
        show(step, float(epochs), final=True)
    except Exception as ex:
        ctx.log("TorchScript export failed: %s" % ex)
    ctx.write_json("result", "training.json", {"history": hist, "best_val_loss": best, "train_samples": len(trn_i), "val_samples": len(val_i),
                                               "train_drives": [d["folder"][-60:] for d in trn_d], "val_drives": [d["folder"][-60:] for d in val_d]})
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 3, figsize=(13, 3.6))
        e = [h["epoch"] for h in hist]
        ax[0].plot(e, [h["train_loss"] for h in hist], label="training"); ax[0].plot(e, [h["val_loss"] for h in hist], label="checking"); ax[0].set_title("loss"); ax[0].legend()
        ax[1].plot(e, [h["val_mae_steer_deg"] for h in hist]); ax[1].set_title("steering error on unseen drives (deg)")
        ax[2].plot(e, [h["val_light_accuracy"] for h in hist]); ax[2].set_title("light read right (share)")
        for a in ax: a.set_xlabel("epoch"); a.grid(alpha=0.3)
        fig.tight_layout(); fig.savefig(ctx.output("result", "training.png"), dpi=90)
    except Exception as ex:
        ctx.log("no chart: %s" % ex)
    return {"best_val_loss": best, "epochs": epochs, "history": hist[-1] if hist else None}
