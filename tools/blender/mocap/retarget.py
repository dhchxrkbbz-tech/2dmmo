"""CMU BVH -> hero rig retargeter (numpy, no Blender). Run with `python -I` (the BVH files are untrusted data).

python -I tools/blender/mocap/retarget.py info <file.bvh>
python -I tools/blender/mocap/retarget.py build --src <bvh dir> --out tools/blender/mocap/data/hero_clips.json

Per hero bone the world rotation is W = G_src(t) @ A, A fixed per bone: delta bones (hips, shoulders) keep
the hero rest (A = rest), the other bones are first swung from the hero rest direction onto the
source zero-pose (T-pose) direction, which handles the T-pose -> A-pose and leg-splay differences. The
result is stored as Blender pose-bone quaternions relative to the hero rest (hae.humanoid.make_rig) plus the
Hips location, 30 fps. Clip specs live in clips.py."""
import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bvh as B  # noqa: E402
import clips as CL  # noqa: E402

FPS = 30
HERE = os.path.dirname(os.path.abspath(__file__))
REST = json.load(open(os.path.join(HERE, "data", "hero_rest.json")))

# hero bone -> (source joint, direction target joint | "end" | None = delta bone)
# The CMU zero pose leans the neck back, so spine, neck and head follow segment directions as well.
MAP = {"Hips": ("Hips", None), "Spine": ("LowerBack", "Spine"), "Chest": ("Spine", "Spine1"),
       "UpperChest": ("Neck", "Neck1"), "Neck": ("Neck1", "Head"), "Head": ("Head", "end")}
for s in ("Left", "Right"):
    MAP.update({
        f"{s}Shoulder": (f"{s}Shoulder", None),
        f"{s}UpperArm": (f"{s}Arm", f"{s}ForeArm"),
        f"{s}LowerArm": (f"{s}ForeArm", f"{s}Hand"),
        f"{s}Hand": (f"{s}Hand", f"{s}HandIndex1"),
        f"{s}UpperLeg": (f"{s}UpLeg", f"{s}Leg"),
        f"{s}LowerLeg": (f"{s}Leg", f"{s}Foot"),
        f"{s}Foot": (f"{s}Foot", f"{s}ToeBase"),
        f"{s}Toes": (f"{s}ToeBase", "end"),
    })
ORDER = [n for n in REST if n in MAP]  # parents before children
RM = {n: np.array(REST[n]["matrix"]) for n in REST}
HEAD = {n: np.array(REST[n]["head"]) for n in REST}
TAIL = {n: np.array(REST[n]["tail"]) for n in REST}
LEG_LEN = sum(np.linalg.norm(TAIL[b] - HEAD[b]) for b in ("LeftUpperLeg", "LeftLowerLeg"))
# Sole points per foot on the floor in the rest pose: heel (under/behind the ankle), ball, toe tip.
SOLE = {s: [(f"{s}Foot", HEAD[f"{s}Foot"] + np.array([0, 0.05, -HEAD[f"{s}Foot"][2]])),
            (f"{s}Toes", HEAD[f"{s}Toes"] * np.array([1, 1, 0])),
            (f"{s}Toes", TAIL[f"{s}Toes"] * np.array([1, 1, 0]))] for s in ("Left", "Right")}


def swing(u, v):
    """Smallest rotation taking unit u onto unit v."""
    u, v = u / np.linalg.norm(u), v / np.linalg.norm(v)
    c = float(u @ v)
    ax = np.cross(u, v)
    s = np.linalg.norm(ax)
    if s < 1e-9:
        return np.eye(3)
    ax /= s
    K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return np.eye(3) + s * K + (1 - c) * K @ K


def rot_z(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def mat2quat(m):
    """(..., 3, 3) -> (..., 4) w, x, y, z."""
    m = np.asarray(m)
    q = np.empty(m.shape[:-2] + (4,))
    t = m[..., 0, 0] + m[..., 1, 1] + m[..., 2, 2]
    w = np.sqrt(np.maximum(0, 1 + t)) / 2
    x = np.sqrt(np.maximum(0, 1 + m[..., 0, 0] - m[..., 1, 1] - m[..., 2, 2])) / 2
    y = np.sqrt(np.maximum(0, 1 - m[..., 0, 0] + m[..., 1, 1] - m[..., 2, 2])) / 2
    z = np.sqrt(np.maximum(0, 1 - m[..., 0, 0] - m[..., 1, 1] + m[..., 2, 2])) / 2
    x = np.copysign(x, m[..., 2, 1] - m[..., 1, 2])
    y = np.copysign(y, m[..., 0, 2] - m[..., 2, 0])
    z = np.copysign(z, m[..., 1, 0] - m[..., 0, 1])
    q[..., 0], q[..., 1], q[..., 2], q[..., 3] = w, x, y, z
    return q / np.linalg.norm(q, axis=-1, keepdims=True)


def quat2mat(q):
    w, x, y, z = (q[..., i] for i in range(4))
    m = np.empty(q.shape[:-1] + (3, 3))
    m[..., 0, 0] = 1 - 2 * (y * y + z * z)
    m[..., 0, 1] = 2 * (x * y - z * w)
    m[..., 0, 2] = 2 * (x * z + y * w)
    m[..., 1, 0] = 2 * (x * y + z * w)
    m[..., 1, 1] = 1 - 2 * (x * x + z * z)
    m[..., 1, 2] = 2 * (y * z - x * w)
    m[..., 2, 0] = 2 * (x * z - y * w)
    m[..., 2, 1] = 2 * (y * z + x * w)
    m[..., 2, 2] = 1 - 2 * (x * x + y * y)
    return m


def qmul(a, b):
    w1, x1, y1, z1 = (a[..., i] for i in range(4))
    w2, x2, y2, z2 = (b[..., i] for i in range(4))
    return np.stack([w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2, w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
                     w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2, w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2], -1)


def qinv(q):
    return q * np.array([1, -1, -1, -1.0])


def qcontinuous(q):
    q = q.copy()
    for i in range(1, len(q)):
        if q[i] @ q[i - 1] < 0:
            q[i] = -q[i]
    return q


def qpow(q, t):
    """q^t for unit quaternions (..., 4), t broadcastable (...)."""
    q = np.where(q[..., :1] < 0, -q, q)
    ang = 2 * np.arccos(np.clip(q[..., 0], -1, 1))
    s = np.sin(ang / 2)
    ax = np.where(s[..., None] > 1e-9, q[..., 1:] / np.maximum(s, 1e-9)[..., None], 0)
    a2 = ang * t / 2
    return np.concatenate([np.cos(a2)[..., None], ax * np.sin(a2)[..., None]], -1)


def smooth(x, sigma):
    """Gaussian smoothing along axis 0 (edge-padded)."""
    if sigma <= 0:
        return x
    r = int(3 * sigma)
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    pad = np.concatenate([np.repeat(x[:1], r, 0), x, np.repeat(x[-1:], r, 0)])
    return np.stack([np.tensordot(k, pad[i:i + 2 * r + 1], 1) for i in range(len(x))])


class Source:
    """One BVH take mapped onto hero bones: per source frame world rotations W and the hip-centre position."""

    def __init__(self, path, mirror=False):
        b = B.Bvh(path)
        self.b, self.dt = b, b.dt
        G, P = b.G, b.P
        if mirror:
            S = np.diag([-1.0, 1, 1])
            swap = [b.idx[n.replace("Left", "#").replace("Right", "Left").replace("#", "Right")] for n in b.names]
            G = np.einsum("ij,fkjl,lm->fkim", S, G[:, swap], S)
            P = P[:, swap] * np.array([-1, 1, 1.0])
        self.G, self.P = G, P
        src_leg = np.linalg.norm(b.off["LeftLeg"]) + np.linalg.norm(b.off["LeftFoot"])
        self.scale = LEG_LEN / src_leg
        self.A = {}
        for hb, (sj, dj) in MAP.items():
            if dj is None:
                self.A[hb] = RM[hb]
            else:
                if mirror:  # the swapped take's zero pose is the mirrored other side
                    sw = lambda n: n.replace("Left", "#").replace("Right", "Left").replace("#", "Right")  # noqa: E731
                    d0 = b.zero_dir(sw(sj), None if dj == "end" else sw(dj)) * np.array([-1, 1, 1.0])
                else:
                    d0 = b.zero_dir(sj, None if dj == "end" else dj)
                u = TAIL[hb] - HEAD[hb]
                self.A[hb] = swing(u, d0) @ RM[hb]
        self.hip = 0.5 * (P[:, b.idx["LeftUpLeg"]] + P[:, b.idx["RightUpLeg"]]) * self.scale

    def frames(self):
        return len(self.G)

    def world(self, f0, f1, yaw):
        """Hero bone world rotations for source frames f0..f1, turned by yaw about Z."""
        Rz = rot_z(yaw)
        return {hb: np.einsum("ij,fjk,kl->fil", Rz, self.G[f0:f1 + 1, self.b.idx[sj]], self.A[hb])
                for hb, (sj, _) in MAP.items()}

    def heading(self, f0, f1, mode="travel", aim_f=0):
        """Yaw that turns the travel direction (or the mean hips facing when standing) onto -Y."""
        d = self.hip[f1, :2] - self.hip[f0, :2]
        if mode == "neck":  # a lying body: head direction from the hips
            d = (self.P[(f0 + f1) // 2, self.b.idx["Neck1"]] - self.P[(f0 + f1) // 2, self.b.idx["Hips"]])[:2]
        elif mode == "aim":
            d = (self.P[aim_f, self.b.idx["LeftHand"]] - self.P[aim_f, self.b.idx["RightHand"]])[:2]
        elif mode == "face" or np.linalg.norm(d) < 0.5:
            fwd = np.einsum("fij,j->fi", self.G[f0:f1 + 1, self.b.idx["Hips"]], [0, -1.0, 0]).mean(0)
            d = fwd[:2]
        return -np.pi / 2 - np.arctan2(d[1], d[0])


def basis(W):
    """World rotations -> Blender pose-bone quaternions (relative to rest, parent-local)."""
    out = {}
    for hb in ORDER:
        p = REST[hb]["parent"]
        if p is None:
            m = RM[hb].T @ W[hb]
        else:
            m = np.einsum("ij,jk,fkl,flm->fim", RM[hb].T, RM[p], np.transpose(W[p], (0, 2, 1)), W[hb])
        out[hb] = qcontinuous(mat2quat(m))
    return out


def fk(Q, hips):
    """Hero FK from basis quaternions and hips world position; returns world head/tail per bone."""
    W, head, tail = {}, {}, {}
    for hb in ORDER:
        p = REST[hb]["parent"]
        R = quat2mat(Q[hb])
        if p is None:
            W[hb] = np.einsum("ij,fjk->fik", RM[hb], R)
            head[hb] = hips
        else:
            W[hb] = np.einsum("fij,jk,kl,flm->fim", W[p], RM[p].T, RM[hb], R)
            head[hb] = head[p] + np.einsum("fij,j->fi", W[p], RM[p].T @ (HEAD[hb] - HEAD[p]))
        tail[hb] = head[hb] + np.einsum("fij,j->fi", W[hb], [0, np.linalg.norm(TAIL[hb] - HEAD[hb]), 0])
    head["_W"] = W
    return W, head, tail


def sole_points(head, s):
    W = head["_W"]
    return [head[bn] + np.einsum("fij,j->fi", W[bn], RM[bn].T @ (p - HEAD[bn])) for bn, p in SOLE[s]]


def sole_heights(head, tail):
    """Per foot: lowest sole height above ground (0 = touching), shape (frames,)."""
    return {s: np.min([p[:, 2] for p in sole_points(head, s)], axis=0) for s in SOLE}


def resample(x, src_t, out_t, quat=False):
    i = np.clip(np.searchsorted(src_t, out_t) - 1, 0, len(src_t) - 2)
    w = ((out_t - src_t[i]) / (src_t[i + 1] - src_t[i]))[:, None]
    r = x[i] * (1 - w) + x[i + 1] * w
    if quat:
        r /= np.linalg.norm(r, axis=-1, keepdims=True)
    return r


def close_seam(Qo, Ho):
    """Spread the end-start residual linearly over the clip so the last frame equals the first (in place)."""
    n = len(Ho)
    w = np.linspace(0, 1, n)
    for hb, q in Qo.items():
        r = qmul(qinv(q[-1]), q[0])
        if r[0] < 0:
            r = -r
        Qo[hb] = qcontinuous(np.stack([qmul(q[i], qpow(r, w[i])) for i in range(n)]))
    Ho += w[:, None] * (Ho[0] - Ho[-1])


def split_clip(clip, parts):
    """Slices a built clip into named parts {name: (t0, t1, cyclic)} (seconds into the output clip)."""
    out = {}
    for name, (t0, t1, cyc) in parts.items():
        a, b = int(round(t0 * FPS)), int(round(t1 * FPS))
        Q = {hb: np.array(q[a:b + 1]) for hb, q in clip["bones"].items()}
        H = np.array(clip["hips_loc"][a:b + 1])
        if cyc:
            close_seam(Q, H)
        out[name] = {"fps": FPS, "loop": cyc, "speed": 0.0,
                     "bones": {hb: np.round(q, 5).tolist() for hb, q in Q.items()},
                     "hips_loc": np.round(H, 5).tolist()}
    return out


def find_loop(src, f0, f1, pmin, pmax):
    """Start/end source frames inside f0..f1 whose leg/arm/hips poses match best (one or more cycles)."""
    b = src.b
    js = [b.idx[n] for n in ("LeftUpLeg", "RightUpLeg", "LeftLeg", "RightLeg", "LeftArm", "RightArm", "Hips")]
    loc = []
    for j in js:
        p = b.parent[j]
        loc.append(np.einsum("fji,fjk->fik", src.G[:, p], src.G[:, j]).reshape(len(src.G), 9) if p >= 0
                   else src.G[:, j][:, 2, :].reshape(len(src.G), 3))
    feat = np.concatenate(loc + [src.hip[:, 2:] * 4], 1)
    vel = np.gradient(feat, axis=0) * 10
    best = (1e9, f0, f0 + pmin)
    step = max(1, (f1 - f0) // 400)
    for a in range(f0, f1 - pmin, step):
        for p in range(pmin, min(pmax, f1 - a) + 1):
            e = np.sum((feat[a] - feat[a + p]) ** 2) + np.sum((vel[a] - vel[a + p]) ** 2)
            if e < best[0]:
                best = (e, a, a + p)
    return best


def build_clip(src, spec, load=None):
    fps_src = 1.0 / src.dt
    f0, f1 = (int(round(t * fps_src)) for t in spec["range"])
    f1 = min(f1, src.frames() - 1)
    f0 = max(f0, 1)  # frame 0 is the added T-pose
    loop = spec.get("loop", False)
    err = 0.0
    if loop:
        err, f0, f1 = find_loop(src, f0, f1, int(spec["period"][0] * fps_src), int(spec["period"][1] * fps_src))
    yaw = np.radians(spec.get("yaw", 0.0)) + src.heading(f0, f1, spec.get("heading", "travel"),
                                                          int(round(spec.get("aim_t", 0) * fps_src)))
    Rz = rot_z(yaw)
    hip_all = np.einsum("ij,fj->fi", Rz, src.hip)
    hip = hip_all[f0:f1 + 1].copy()
    lateral = float(hip[-1, 0] - hip[0, 0])
    n_src = f1 - f0
    T_src = n_src / fps_src
    travel = np.linalg.norm(hip[-1, :2] - hip[0, :2])
    v_src = travel / T_src
    # Root motion: loops detrend to in-place, one-shots pin the hips over the origin (the server moves us).
    t = np.linspace(0, 1, n_src + 1)[:, None]
    mode = spec.get("root", "loop" if loop else "pin")
    if mode == "loop":
        hip[:, :2] -= hip[:1, :2] + t * (hip[-1:, :2] - hip[:1, :2])
    elif mode == "pin":
        hip[:, :2] -= smooth(hip[:, :2], spec.get("pin_sigma", 0) * fps_src) if spec.get("pin_sigma") else hip[:, :2]
    elif mode == "center":
        hip[:, :2] -= hip[:, :2].mean(0)
    elif mode == "ref":
        hip[:, :2] -= hip_all[int(round(spec["ref_t"] * fps_src)), :2]
    elif mode == "keep":  # root motion kept from the start position (a death fall)
        hip[:, :2] -= hip[:1, :2]
    W = src.world(f0, f1, yaw)
    if spec.get("body_pitch"):
        # Tilt the whole body forward about the hips (swim: a standing actor laid horizontal).
        Rx = _axis_angle(np.broadcast_to([1.0, 0, 0], (len(hip), 3)), np.full(len(hip), np.radians(spec["body_pitch"])))
        for hb in W:
            W[hb] = Rx @ W[hb]
        hip[:, 2] = spec.get("hips_z", 0.9)
    Q = basis(W)
    for hb in Q:
        Q[hb] = smooth(Q[hb], spec.get("smooth", 1.5))
        Q[hb] /= np.linalg.norm(Q[hb], axis=-1, keepdims=True)
    for hb, k in spec.get("damp", {}).items():
        Q[hb] = qpow(Q[hb], k)
    # Retime: loops hit the target ground speed, one-shots fit a length.
    k = 1.0
    if loop and spec.get("speed"):
        k = spec["speed"] / v_src
    elif spec.get("length"):
        k = T_src / spec["length"]
    elif spec.get("flight_s"):
        fa, fb = flight_frames(src, f0, f1)
        k = (fb - fa) / fps_src / spec["flight_s"]
    k *= spec.get("rate", 1.0)
    n_out = max(2, int(round(T_src / k * FPS)))
    k = T_src / (n_out / FPS)
    src_t = np.arange(n_src + 1) / fps_src
    out_t = np.arange(n_out + 1) / FPS * k
    if spec.get("warp"):
        # Piecewise-linear time map (source second, clip second): hits gameplay moments such as the release.
        ws, wo = np.array(spec["warp"], dtype=float).T
        n_out = int(round(wo[-1] * FPS))
        out_t = np.interp(np.arange(n_out + 1) / FPS, wo, ws) - spec["range"][0]
        k = T_src / (n_out / FPS)
    Qo = {hb: resample(q, src_t, out_t, True) for hb, q in Q.items()}
    Ho = resample(hip, src_t, out_t)
    if spec.get("lead_in"):
        # Prepend a blend from an earlier source pose (e.g. a running crouch) into the first frame.
        t_pre, dur = spec["lead_in"]
        fp = int(round(t_pre * fps_src))
        Qp = basis(src.world(fp, fp, yaw))
        m = max(1, int(round(dur * FPS)))
        s = np.linspace(0, 1, m + 1)[:-1]
        s = s * s * (3 - 2 * s)
        for hb in Qo:
            a = Qp[hb][0] * (1 if Qp[hb][0] @ Qo[hb][0] >= 0 else -1)
            r = qmul(qinv(a), Qo[hb][0])
            pre = np.stack([qmul(a, qpow(r, x)) for x in s])
            Qo[hb] = qcontinuous(np.concatenate([pre, Qo[hb]]))
        hp = np.einsum("ij,j->i", Rz, src.hip[fp])
        hp[:2] = Ho[0, :2]
        Ho = np.concatenate([hp + s[:, None] * (Ho[0] - hp), Ho])
        n_out += m
    if spec.get("tail"):
        # Append a blend into a pose of another take (a crumple ending face down), then hold it.
        tl = spec["tail"]
        other = load(tl["take"])
        ft = int(round(tl["t"] * (1.0 / other.dt)))
        nk = other.P[ft, other.b.idx["Neck1"]] - other.P[ft, other.b.idx["Hips"]]
        ty = -np.pi / 2 - np.arctan2(nk[1], nk[0])  # head ends along -Y from the hips: fell forward
        Qt = basis(other.world(ft, ft, ty))
        m = max(1, int(round(tl["dur"] * FPS)))
        s = np.linspace(0, 1, m + 1)[1:]
        s = s * s * (3 - 2 * s)
        for hb in Qo:
            a = Qo[hb][-1]
            b = Qt[hb][0] * (1 if Qt[hb][0] @ a >= 0 else -1)
            r = qmul(qinv(a), b)
            post = np.stack([qmul(a, qpow(r, x)) for x in s] + [b] * int(round(tl.get("hold", 0.3) * FPS)))
            Qo[hb] = qcontinuous(np.concatenate([Qo[hb], post]))
        hz = np.einsum("ij,j->i", rot_z(ty), other.hip[ft])[2]
        end = Ho[-1] + np.array([0, -tl.get("forward", 0.25), 0])
        end[2] = hz
        hold = int(round(tl.get("hold", 0.3) * FPS))
        Ho = np.concatenate([Ho, Ho[-1] + s[:, None] * (end - Ho[-1]), np.repeat(end[None], hold, 0)])
        n_out = len(Ho) - 1
    if loop:
        close_seam(Qo, Ho)
    # Ground: put the soles on the floor.
    _, head, tail = fk(Qo, Ho)
    so = sole_heights(head, tail)
    low = np.minimum(so["Left"], so["Right"])
    ground = spec.get("ground", "p20")
    edge = max(2, n_out // 8)
    dz = 0.0 if ground == "none" else -{"p20": np.percentile(low, 20), "start": np.min(low[:edge]),
                                         "end": np.min(low[-edge:]), "min": np.min(low)}[ground]
    Ho[:, 2] += dz
    if spec.get("settle"):
        # A fallen body rests on the floor: torso joints at least 10 cm up, limb joints 4 cm (mesh thickness).
        _, head, tail = fk(Qo, Ho)
        need = np.zeros(len(Ho))
        for hb in ORDER:
            floor = 0.10 if hb in ("Hips", "Spine", "Chest", "UpperChest", "Neck", "Head") else 0.04
            low = np.minimum(head[hb][:, 2], tail[hb][:, 2])
            need = np.maximum(need, floor - low)
        Ho[:, 2] += smooth(np.maximum(need, 0)[:, None], 2.0)[:, 0]
        # and rests on it: once down, the body does not hover either.
        _, head, tail = fk(Qo, Ho)
        low = np.min([np.minimum(head[hb][:, 2], tail[hb][:, 2]) for hb in ORDER], axis=0)
        k0 = int(len(Ho) * spec["settle"])
        Ho[k0:, 2] -= np.clip(low[k0:] - 0.04, 0, None) * np.linspace(0, 1, len(Ho) - k0)
    free = None
    if spec.get("flight_s"):
        # Jump: the server's `jy` lifts the body, so the ballistic arc is removed between takeoff and landing.
        fa, fb = flight_frames(src, f0, f1)
        a, b = (int(round((x - f0) / fps_src / k * FPS)) for x in (fa, fb))
        Ho[a:b + 1, 2] = np.linspace(Ho[a, 2], Ho[b, 2], b - a + 1)
        free = np.zeros(n_out + 1)
        free[a:b + 1] = 1
        free = np.clip(smooth(free[:, None], 1.5)[:, 0] * 1.5, 0, 1)
    if loop and spec.get("phase"):
        # Start the cycle at the left foot's most forward point (heel strike) so walk/run/sprint line up.
        _, head, _ = fk(Qo, Ho)
        rel = head["LeftFoot"][:, 1] - Ho[:, 1]
        s = int(np.argmin(rel[:-1]))
        for hb in Qo:
            Qo[hb] = qcontinuous(np.concatenate([Qo[hb][s:-1], Qo[hb][:s + 1]]))
        Ho = np.concatenate([Ho[s:-1], Ho[:s + 1]])
    v_out = v_src * k if loop else 0.0
    if spec.get("ik", True):
        lock = loop or spec.get("root") in ("center", "ref")
        Qo, Ho = foot_cleanup(Qo, Ho, v_out, loop, lock, free, spec.get("track"))
    if spec.get("window"):
        Qo = bow_ik(Qo, Ho, spec)
    if free is not None:  # keep the airborne soles above the take-off floor
        _, head, tail = fk(Qo, Ho)
        so = sole_heights(head, tail)
        lift = np.maximum(0, -np.minimum(so["Left"], so["Right"])) * free
        Ho[:, 2] += smooth(lift[:, None], 1.5)[:, 0]
    W, head, tail = fk(Qo, Ho)
    so = sole_heights(head, tail)
    stats = metrics(head, so, v_out, n_out)
    stats.update(src_frames=[f0, f1], lateral=round(lateral, 2), loop_err=round(float(err), 3), v_src=round(v_src, 2), k=round(k, 2),
                 speed=round(v_out, 2), length=round(n_out / FPS, 3), yaw=round(float(np.degrees(yaw)), 1))
    hips_loc = np.einsum("ij,fj->fi", RM["Hips"].T, Ho - HEAD["Hips"])
    return {"fps": FPS, "loop": loop, "speed": round(v_out, 3),
            "bones": {hb: np.round(q, 5).tolist() for hb, q in Qo.items()},
            "hips_loc": np.round(hips_loc, 5).tolist()}, stats


def _norm(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def _swing_batch(u, v):
    return np.stack([swing(a, b) for a, b in zip(u, v)])


def contact_weight(s, sp, lo=0.035, hi=0.09, slow=0.4, fast=1.2):
    """1 while a sole is near the floor and nearly still in the world, fading out by `hi` metres up or `fast`
    m/s; smoothed over time."""
    w = np.clip((hi - s) / (hi - lo), 0, 1) * np.clip((fast - sp) / (fast - slow), 0, 1)
    return np.clip(smooth(w[:, None], 1.0)[:, 0], 0, 1)


def foot_cleanup(Q, Ho, v, loop, lock, free=None, track=None):
    """Leg IK per foot: soles near the floor are snapped onto it (never below), and with `lock` the planted
    foot is held still in the world (the body moves along -Y at v). With `track` (metres) each foot's planted
    position sits that far out from the root line (no cross-stepping) and the knees point forward-out.
    Foot and toe world rotations are kept."""
    n = len(Ho)
    t = np.arange(n) / FPS
    Ho = Ho.copy()
    for it in range(2):
        W, head, tail = fk(Q, Ho)
        targets = {s: _foot_target(head, s, n, t, v, loop, lock, free, track) for s in ("Left", "Right")}
        if it == 1:
            break
        # Lower the hips where a planted foot is out of the hero's reach (shorter legs than the actor's).
        drop = np.zeros(n)
        for s, (T, w) in targets.items():
            hip = head[f"{s}UpperLeg"]
            lmax = 0.985 * sum(np.linalg.norm(TAIL[b] - HEAD[b]) for b in (f"{s}UpperLeg", f"{s}LowerLeg"))
            hz = np.linalg.norm((T - hip)[:, :2], axis=1)
            need = (hip[:, 2] - T[:, 2]) - np.sqrt(np.maximum(lmax ** 2 - hz ** 2, 0))
            drop = np.maximum(drop, np.clip(need, 0, 0.08) * w)
        Ho[:, 2] -= smooth(drop[:, None], 2.0)[:, 0]
    for s in ("Left", "Right"):
        ul, ll, ft = f"{s}UpperLeg", f"{s}LowerLeg", f"{s}Foot"
        T = targets[s][0]
        pole = None
        if track:
            out = 1.0 if s == "Left" else -1.0
            pole = np.broadcast_to(_norm(np.array([0.05 * out, -1.0, 0])), (n, 3))
        two_bone(W, head, ul, ll, ft, T, pole)
    Q2 = basis(W)
    for hb in Q2:
        Q2[hb] = qcontinuous(Q2[hb])
        if Q2[hb][0] @ Q[hb][0] < 0:
            Q2[hb] = -Q2[hb]
    return Q2, Ho


def two_bone(W, head, ul, ll, end, T, pole=None):
    """Two-bone IK in place on world rotations W: `end`'s head reaches T (clamped to the reach), the bend plane
    is kept (or set towards `pole`, frames x 3) and `end`'s world rotation is untouched."""
    hip, knee, ank = head[ul], head[ll], head[end]
    L1 = np.linalg.norm(TAIL[ul] - HEAD[ul])
    L2 = np.linalg.norm(TAIL[ll] - HEAD[ll])
    d_vec = T - hip
    d = np.clip(np.linalg.norm(d_vec, axis=1), 0.05, L1 + L2 - 1e-4)
    u = _norm(d_vec)
    bend = knee - hip if pole is None else pole
    perp = _norm(bend - np.sum(bend * u, 1, keepdims=True) * u)
    a = np.arccos(np.clip((L1 ** 2 + d ** 2 - L2 ** 2) / (2 * L1 * d), -1, 1))
    knee_n = hip + L1 * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * perp)
    T = hip + u * d[:, None]
    R1 = _swing_batch(knee - hip, knee_n - hip)
    W[ul] = R1 @ W[ul]
    old_low = np.einsum("fij,fj->fi", R1, ank - knee)
    R2 = _swing_batch(old_low, T - knee_n) @ R1
    W[ll] = R2 @ W[ll]


# Bow shot points in the hand bone frames (Y along the hand): fist centre on the grip, string between the fingers.
BOW_FIST = np.array([0, 0.09, 0])
STRING_HOLD = np.array([0, 0.09, 0])


def _axis_angle(axis, ang):
    """Rotation matrices (frames, 3, 3) about unit axes (frames, 3) by angles (frames,)."""
    x, y, z = axis[:, 0], axis[:, 1], axis[:, 2]
    c, s, C = np.cos(ang), np.sin(ang), 1 - np.cos(ang)
    return np.stack([np.stack([c + x * x * C, x * y * C - z * s, x * z * C + y * s], -1),
                     np.stack([y * x * C + z * s, c + y * y * C, y * z * C - x * s], -1),
                     np.stack([z * x * C - y * s, z * y * C + x * s, c + z * z * C], -1)], 1)


def _scale_rot(R, w):
    """R^w for rotation matrices (frames, 3, 3) and weights (frames,)."""
    return quat2mat(qpow(mat2quat(R), w))


def _straighten(W, w):
    """Stands the upper chest upright (shoulders level, no lean), a third each from Spine, Chest and UpperChest,
    by weight w (frames,); children follow."""
    up = W["UpperChest"][:, :, 1]
    axis = np.cross(up, [0, 0, 1.0])
    s = np.linalg.norm(axis, axis=1)
    axis = axis / np.maximum(s, 1e-9)[:, None]
    _spine_rotate(W, axis, np.arctan2(s, up[:, 2]) * w)


def _spine_rotate(W, axis, ang):
    """World rotation about `axis` by `ang` (frames,) spread a third each over Spine, Chest, UpperChest."""
    chain = ("Spine", "Chest", "UpperChest")
    for hb in W:
        n, b = 0, hb
        while b is not None:
            n += b in chain
            b = REST[b]["parent"]
        if n:
            W[hb] = _axis_angle(axis, ang * n / 3) @ W[hb]


def bow_ik(Q, Ho, spec):
    """Archer's line: the bow fist goes straight out from the left shoulder at `pitch` degrees above the aim (-Y),
    the string hand anchors under the jaw on the line back from the fist, and the head turns along the arrow.
    Weight follows spec window (clip seconds: in0, in1, out0, out1)."""
    i0, i1, o0, o1 = spec["window"]
    n = len(Ho)
    t = np.arange(n) / FPS
    w = np.clip((t - i0) / (i1 - i0), 0, 1) * np.clip((o1 - t) / (o1 - o0), 0, 1)
    w = (w * w * (3 - 2 * w))[:, None]
    p = np.radians(spec.get("pitch", 0.0))
    aim = np.array([0, -np.cos(p), np.sin(p)])
    W, head, _ = fk(Q, Ho)
    _straighten(W, w[:, 0])
    # Turn the chest fully side-on: the shoulder line along the arrow (the drawing shoulder far back).
    Q = basis(W)
    W, head, _ = fk(Q, Ho)
    line = head["LeftUpperArm"] - head["RightUpperArm"]
    turn = np.arctan2(line[:, 1], line[:, 0]) - np.arctan2(-1.0, 0.0)
    turn = (turn + np.pi) % (2 * np.pi) - np.pi
    _spine_rotate(W, np.broadcast_to([0, 0, 1.0], (n, 3)), -turn * w[:, 0])
    # Head: yaw toward the aim.
    fwd = np.einsum("fij,j->fi", W["Head"], RM["Head"].T @ np.array([0, -1.0, 0]))
    yaw = np.arctan2(-fwd[:, 0], -fwd[:, 1])  # 0 when looking along -Y
    for hb, k in (("Neck", 0.4), ("Head", 0.6)):
        a = yaw * w[:, 0] * k
        c, s = np.cos(a), np.sin(a)
        Rz = np.zeros((n, 3, 3))
        Rz[:, 0, 0], Rz[:, 0, 1], Rz[:, 1, 0], Rz[:, 1, 1], Rz[:, 2, 2] = c, -s, s, c, 1
        W[hb] = Rz @ W[hb]
        if hb == "Neck":
            W["Head"] = Rz @ W["Head"]
    Q = basis(W)
    W, head, _ = fk(Q, Ho)
    # Both hands point along the arrow: bow fist straight from the forearm line, string fingers hooked forward.
    for hb in ("LeftHand", "RightHand"):
        yb = W[hb][:, :, 1]
        R = _swing_batch(yb, np.broadcast_to(aim, yb.shape))
        W[hb] = _scale_rot(R, w[:, 0]) @ W[hb]
    sh = head["LeftUpperArm"]
    reach = sum(np.linalg.norm(TAIL[b] - HEAD[b]) for b in ("LeftUpperArm", "LeftLowerArm"))
    wrist_l = sh + aim * reach
    two_bone(W, head, "LeftUpperArm", "LeftLowerArm", "LeftHand", head["LeftHand"] + w * (wrist_l - head["LeftHand"]))
    Q = basis(W)
    W, head, _ = fk(Q, Ho)
    fist = head["LeftHand"] + np.einsum("fij,j->fi", W["LeftHand"], BOW_FIST)
    flat = _norm(aim * np.array([1, 1, 0]))
    jaw = head["Head"] + np.array([0, 0, spec.get("anchor_z", 0.03)]) + flat * spec.get("anchor_fwd", 0.05)
    side = np.cross(aim, [0, 0, 1.0])  # the archer's right of the arrow
    anchor = jaw + side * spec.get("anchor_side", 0.06)
    hold = np.einsum("fij,j->fi", W["RightHand"], STRING_HOLD)
    wrist_r = anchor - hold
    # Draw elbow out behind the back at about shoulder height (side-on chest faces the archer's right of the
    # arrow, so "back" is the arrow direction turned +90 degrees); blended with the mocap elbow.
    cur = head["RightLowerArm"] - head["RightUpperArm"]
    back = np.array([-flat[1], flat[0], 0])
    want = np.broadcast_to(back - 0.4 * flat - np.array([0, 0, 0.2]), cur.shape)
    pole = _norm(cur) * (1 - w) + _norm(want) * w
    two_bone(W, head, "RightUpperArm", "RightLowerArm", "RightHand", head["RightHand"] + w * (wrist_r - head["RightHand"]),
             pole)
    Q2 = basis(W)
    for hb in Q2:
        if Q2[hb][0] @ Q[hb][0] < 0:
            Q2[hb] = -Q2[hb]
    return Q2


def _foot_target(head, s, n, t, v, loop, lock, free=None, track=None):
    """Ankle target (frames, 3) and contact weight for one foot."""
    pts = np.stack(sole_points(head, s))
    low = np.argmin(pts[:, :, 2], axis=0)
    sole = pts[low, np.arange(n)]
    z = sole[:, 2]
    world = sole[:, :2] - np.outer(v * t, [0, 1])
    # Planted = the stillest of ankle, heel, ball and tip in the world (the ball stays put in a running stance).
    cand = [head[f"{s}Foot"][:, :2]] + [p[:, :2] for p in pts]
    tiles = 3 if loop else 1
    sp = None
    for c_ in cand:
        c_ = c_ - np.outer(v * t, [0, 1])
        if loop:
            c_ = np.concatenate([c_[:-1] - np.outer(np.full(n - 1, v * t[-1] * k), [0, 1]) for k in range(tiles)])
        s_ = np.linalg.norm(np.gradient(c_, axis=0), axis=1) * FPS
        sp = s_ if sp is None else np.minimum(sp, s_)
    if loop:  # periodic: weights over three tiled cycles, keep the middle one
        sp = sp[n - 1:2 * n - 1]
        w = contact_weight(np.concatenate([z[:-1]] * 3), np.concatenate([sp[:-1]] * 3))[n - 1:2 * n - 1]
    else:
        w = contact_weight(z, sp)
    if free is not None:  # airborne frames (jump flight): no snapping
        w = w * (1 - free)
    delta = np.zeros((n, 3))
    delta[:, 2] = np.where((z < 0) & (w > 0), -z, -z * w)
    if lock:
        planted = w > 0.5
        i = 0
        while i < n:
            if not planted[i]:
                i += 1
                continue
            j = i
            while j + 1 < n and planted[j + 1]:
                j += 1
            ref = world[(i + j) // 2]
            a, b = max(0, i - 3), min(n, j + 4)
            delta[a:b, :2] += (ref - world[a:b]) * w[a:b, None]
            i = j + 1
        if loop:
            delta[-1] = delta[0]
    if track:
        # Track width: shift the whole foot path so the planted ankle sits `track` out from the root line, and
        # keep the swing between a third of that and 5 cm further out.
        out = 1.0 if s == "Left" else -1.0
        x = head[f"{s}Foot"][:, 0] + delta[:, 0]
        c = w > 0.5
        xs = x + out * track - (x[c].mean() if c.any() else x.mean())
        xs = out * smooth(np.clip(out * xs, track / 3, track + 0.05)[:, None], 1.0)[:, 0]
        delta[:, 0] = xs - head[f"{s}Foot"][:, 0]
    return head[f"{s}Foot"] + delta, w


def flight_frames(src, f0, f1):
    """First and last source frame with both ankles clearly off the floor (longest run inside f0..f1)."""
    b = src.b
    z = np.minimum(src.P[f0:f1 + 1, b.idx["LeftFoot"], 2], src.P[f0:f1 + 1, b.idx["RightFoot"], 2]) * src.scale
    up = z > z.min() + 0.06
    best, cur = (0, 0), None
    for i, u in enumerate(np.append(up, False)):
        if u and cur is None:
            cur = i
        elif not u and cur is not None:
            if i - cur > best[1] - best[0]:
                best = (cur, i - 1)
            cur = None
    return f0 + best[0], f0 + best[1]


def metrics(head, so, v, n):
    """Foot slide (m/s while the sole is within 2 cm of the floor, world frame at ground speed v), lowest sole."""
    out = {}
    for s in ("Left", "Right"):
        pts = np.stack(sole_points(head, s))  # (3, frames, 3)
        low = np.argmin(pts[:, :, 2], axis=0)
        p = pts[low, np.arange(pts.shape[1]), :2].copy()
        p[:, 1] -= v * np.arange(n + 1) / FPS  # world: the body moves along -Y at v
        sp = np.linalg.norm(np.diff(p, axis=0), axis=1) * FPS
        c = (so[s][:-1] < 0.02) & (so[s][1:] < 0.02)
        out[f"slide_{s[0]}"] = round(float(np.median(sp[c])) if c.any() else -1, 3)
        out[f"contact_{s[0]}"] = round(float(c.mean()), 2)
    out["min_sole"] = round(float(min(so["Left"].min(), so["Right"].min())), 3)
    return out


def info(path):
    src = Source(path)
    b = src.b
    fps = 1 / src.dt
    print(f"{os.path.basename(path)} frames={src.frames()} fps={fps:.0f} scale={src.scale:.4f}")
    la = src.P[:, b.idx["LeftFoot"], 2] * src.scale
    ra = src.P[:, b.idx["RightFoot"], 2] * src.scale
    g = min(la[1:].min(), ra[1:].min())
    step = int(fps / 10)
    for f in range(1, src.frames(), step):
        v = np.linalg.norm(src.hip[min(f + step, src.frames() - 1), :2] - src.hip[f, :2]) * 10
        fwd = src.G[f, b.idx["Hips"]] @ np.array([0, -1.0, 0])
        print(f"t={f / fps:5.1f} v={v:4.1f} hip={src.hip[f, 2] - g:4.2f} L={la[f] - g:4.2f} R={ra[f] - g:4.2f} "
              f"face={np.degrees(np.arctan2(fwd[0], -fwd[1])):5.0f}")


def main():
    if sys.argv[1] == "info":
        info(sys.argv[2])
        return
    p = argparse.ArgumentParser()
    p.add_argument("cmd")
    p.add_argument("--src", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--only", default="")
    a = p.parse_args()
    data = {}
    if os.path.exists(a.out) and a.only:
        data = json.load(open(a.out))
    cache = {}
    for name, spec in CL.CLIPS.items():
        if a.only and name not in a.only.split(","):
            continue
        key = (spec["take"], spec.get("mirror", False))
        if key not in cache:
            cache[key] = Source(os.path.join(a.src, spec["take"] + ".bvh"), spec.get("mirror", False))
        def load(take):
            if (take, False) not in cache:
                cache[(take, False)] = Source(os.path.join(a.src, take + ".bvh"))
            return cache[(take, False)]
        clip, st = build_clip(cache[key], spec, load)
        print(name, json.dumps(st))
        if spec.get("split"):
            data.update(split_clip(clip, spec["split"]))
        else:
            data[name] = clip
    with open(a.out, "w") as f:
        json.dump(data, f, separators=(",", ":"))


if __name__ == "__main__":
    main()
