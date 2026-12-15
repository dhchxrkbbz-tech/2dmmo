"""Quadruped rig and clips for the forest_isle animals (wolf, deer, rabbit, boar). Faces -Y (glTF +Z), left is +X, Z up.

Rig (hae/quad_species.py anchors): Hips (pelvis, root), Spine, Chest, Neck, Head, Jaw, Ear_L/R, Tail1-3 and four legs of
Upper / Lower / Paw / Toe bones (FL, FR, HL, HR). Clip names match the humanoid set the client looks up
(idle, walk, run, attack, attack_2, pounce, windup, hit, death) plus howl/bite.

Legs are placed by a planar two-bone IK in the sagittal plane: a clip states where each wrist/hock should be in the
ground frame, the solver finds Upper/Lower, and Paw/Toe keep a world orientation, so planted feet do not slide and the
body can pitch and bounce over them. Angles are degrees, positive = clockwise seen from the left with the nose to the
right (nose / paw tip swings down-back); metres; hs positive = forward.
"""
import math

from hae import common as c
from hae.quad_species import P

LEGS = ("FL", "FR", "HL", "HR")
SIDE = {"L": 1, "R": -1}


def bones(sp):
    s0, s1, s2, s3 = sp["sp"]
    out = [("Hips", None, P(*s0), P(*s1), True), ("Spine", "Hips", P(*s1), P(*s2), True),
           ("Chest", "Spine", P(*s2), P(*s3), True), ("Neck", "Chest", P(*s3), P(*sp["neck_end"]), True),
           ("Head", "Neck", P(*sp["neck_end"]), P(*sp["nose"]), True),
           ("Jaw", "Head", P(*sp["jaw"][0]), P(*sp["jaw"][1]), True)]
    e = sp["ear"]
    for nm, sx in (("Ear_L", 1), ("Ear_R", -1)):
        out.append((nm, "Head", P(e["base"][0], e["base"][1], sx * e["base"][2]), P(e["tip"][0], e["tip"][1], sx * e["tip"][2]), True))
    t = sp["tail"]
    parent = "Hips"
    for i in range(3):
        out.append((f"Tail{i + 1}", parent, P(*t[i]), P(*t[i + 1]), True))
        parent = f"Tail{i + 1}"
    for pre in LEGS:
        sx = SIDE[pre[1]]
        key, lx = ("F", sp["lxf"]) if pre[0] == "F" else ("H", sp["lxh"])
        pts = sp[key]
        par = "Chest" if key == "F" else "Hips"
        for i, nm in enumerate(("Upper", "Lower", "Paw", "Toe")):
            a, b = pts[i], pts[i + 1]
            out.append((f"{pre}_{nm}", par, P(a[0], a[1], sx * lx), P(b[0], b[1], sx * lx), True))
            par = f"{pre}_{nm}"
    return out


def make_rig(sp):
    return c.make_armature("Armature", bones(sp))


def _rot(p, o, deg):
    a = math.radians(deg)
    ds, dz = p[0] - o[0], p[1] - o[1]
    return (o[0] + ds * math.cos(a) + dz * math.sin(a), o[1] - ds * math.sin(a) + dz * math.cos(a))


def _ang(v):
    return math.degrees(math.atan2(v[1], v[0]))


def _wrap(a):
    return (a + 180.0) % 360.0 - 180.0


class Kin:
    """Planar forward kinematics and leg IK on a species' rest pose."""

    def __init__(self, sp):
        self.sp = sp
        self.H, self.parent, self.leg = {}, {}, {}
        for nm, par, h, t, _ in bones(sp):
            self.H[nm] = (-h[1], h[2])
            self.parent[nm] = par
        for pre in LEGS:
            self.leg[pre] = [(p[0], p[1]) for p in sp["F" if pre[0] == "F" else "H"]]

    def cum(self, th, bone):
        total = 0.0
        while bone:
            total += th.get(bone, 0.0)
            bone = self.parent[bone]
        return total

    def point(self, th, shift, bone, p):
        while bone:
            p = _rot(p, self.H[bone], th.get(bone, 0.0))
            bone = self.parent[bone]
        return (p[0] + shift[0], p[1] + shift[1])

    def ik(self, th, shift, pre, target, paw, toe):
        """target = wrist/hock position in the ground frame; paw/toe = world orientation offsets of those bones.
        Returns (Upper, Lower, Paw, Toe) rotations."""
        S, E, W = self.leg[pre][:3]
        par = self.parent[pre + "_Upper"]
        tot = self.cum(th, par)
        origin = self.point(th, shift, par, S)
        v = _rot((target[0] - origin[0], target[1] - origin[1]), (0, 0), -tot)
        q = (S[0] + v[0], S[1] + v[1])
        l1, l2 = math.dist(S, E), math.dist(E, W)
        d = math.dist(S, q)
        dc = min(max(d, abs(l1 - l2) + 1e-4), l1 + l2 - 1e-4)
        base = _ang((q[0] - S[0], q[1] - S[1]))
        cosa = (l1 * l1 + dc * dc - l2 * l2) / (2 * l1 * dc)
        a = math.degrees(math.acos(max(-1.0, min(1.0, cosa))))
        r1, rw = _ang((E[0] - S[0], E[1] - S[1])), _ang((W[0] - S[0], W[1] - S[1]))
        sign = 1.0 if _wrap(r1 - rw) > 0 else -1.0
        d1 = base + sign * a
        e2 = (S[0] + l1 * math.cos(math.radians(d1)), S[1] + l1 * math.sin(math.radians(d1)))
        tq = (S[0] + (q[0] - S[0]) * dc / max(d, 1e-6), S[1] + (q[1] - S[1]) * dc / max(d, 1e-6))
        d2 = _ang((tq[0] - e2[0], tq[1] - e2[1]))
        th1 = _wrap(r1 - d1)
        th2 = _wrap(_ang((W[0] - E[0], W[1] - E[1])) - d2 - th1)
        tp = paw - (tot + th1 + th2)
        return th1, th2, tp, toe - paw


KEYS = ("hs", "hx", "hz", "pitch", "roll", "yaw", "spine", "chest", "neck", "head", "jaw", "spine_yaw", "neck_yaw",
        "head_yaw", "tail", "tail_yaw", "tail_curl", "ear_l", "ear_r", "ear_tilt")


def solve(kin, p):
    """Pose parameters (flat dict, missing = 0) -> (rot, loc) for common.Clip.key."""
    g = lambda k: p.get(k, 0.0)
    th = {"Hips": g("pitch"), "Spine": g("spine"), "Chest": g("chest"), "Neck": g("neck"), "Head": g("head"),
          "Jaw": g("jaw"), "Tail1": g("tail"), "Tail2": g("tail") * .8 + g("tail_curl"),
          "Tail3": g("tail") * .6 + g("tail_curl"), "Ear_L": g("ear_l"), "Ear_R": g("ear_r")}
    shift = (g("hs"), g("hz"))
    rot = {"Hips": (g("pitch"), g("roll"), g("yaw")), "Spine": (g("spine"), 0, g("spine_yaw")),
           "Chest": (g("chest"), 0, g("spine_yaw") * .6), "Neck": (g("neck"), 0, g("neck_yaw")),
           "Head": (g("head"), 0, g("head_yaw")), "Jaw": (g("jaw"), 0, 0),
           "Tail1": (g("tail"), 0, g("tail_yaw")), "Tail2": (g("tail") * .8 + g("tail_curl"), 0, g("tail_yaw") * 1.2),
           "Tail3": (g("tail") * .6 + g("tail_curl"), 0, g("tail_yaw") * 1.5),
           "Ear_L": (g("ear_l"), -g("ear_tilt"), 0), "Ear_R": (g("ear_r"), g("ear_tilt"), 0)}
    for pre in LEGS:
        k = pre.lower()
        if p.get(k + "_fk"):
            angs = (g(k + "_a"), g(k + "_b"), g(k + "_p"), g(k + "_t"))
        else:
            S, E, W = kin.leg[pre][:3]
            tgt = (W[0] + g(k + "_s") + g("follow_f" if pre[0] == "F" else "follow_h") * g("hs"), W[1] + g(k + "_z"))
            angs = kin.ik(th, shift, pre, tgt, g(k + "_p"), g(k + "_t"))
        for nm, a in zip(("Upper", "Lower", "Paw", "Toe"), angs):
            rot[f"{pre}_{nm}"] = (a, 0, 0)
    return rot, {"Hips": (g("hx"), -g("hs"), g("hz"))}


def _smooth(x):
    return x * x * (3 - 2 * x)


def sample_keys(keys, f):
    """Interpolate flat pose dicts at frame f with eased segments; absent entries count as 0."""
    if f <= keys[0][0]:
        return dict(keys[0][1])
    for (fa, a), (fb, b) in zip(keys, keys[1:]):
        if f <= fb:
            t = _smooth((f - fa) / (fb - fa))
            return {k: a.get(k, 0.0) * (1 - t) + b.get(k, 0.0) * t for k in set(a) | set(b)}
    return dict(keys[-1][1])


def foot(u, duty, stride, lift, curl=0.0, pad=0.0):
    """Wrist target offset (s, z) and paw curl at cycle phase u: stance slides back at constant speed, swing arcs forward."""
    u %= 1.0
    if u < duty:
        return stride * (.5 - u / duty), 0.0, 0.0
    v = (u - duty) / (1 - duty)
    e = _smooth(v)
    return stride * (-.5 + e), lift * math.sin(math.pi * v) ** .8, curl * math.sin(math.pi * v)


def cycle(g, f):
    """Pose parameters of a locomotion gait g at frame f (g: T frames, per-leg phase, duty, stride, lift, body motion)."""
    tau = f / g["T"]
    p = {}
    for pre in LEGS:
        k = pre.lower()
        front = pre[0] == "F"
        s, z, cu = foot(tau - g["phase"][pre], g["duty"][0 if front else 1], g["stride"][0 if front else 1],
                        g["lift"][0 if front else 1], g.get("curl", 25))
        p[k + "_s"], p[k + "_z"], p[k + "_p"], p[k + "_t"] = s, z, cu, cu * .5
    w = 2 * math.pi
    p["hz"] = g["hz0"] + g["bounce"] * math.cos(w * g["bn"] * (tau - g["bphase"]))
    p["pitch"] = g["pitch"] * math.cos(w * (tau - g["pphase"]))
    p["spine"] = g["spine"] * math.cos(w * (tau - g["sphase"]))
    p["chest"] = p["spine"] * .7
    p["neck"] = -p["pitch"] * g.get("neck", .6) - p["spine"] * .8 + g.get("head_up", 0)
    p["head"] = -p["pitch"] * .4 + g.get("head_dn", 0)
    p["hs"] = g.get("hs_amp", 0) * math.cos(w * (tau - g["pphase"]))
    p["roll"] = g.get("roll", 0) * math.sin(w * tau)
    p["spine_yaw"] = g.get("yaw", 0) * math.sin(w * tau)
    p["tail"] = g.get("tail", -12) + 5 * math.sin(w * 2 * tau)
    p["tail_yaw"] = g.get("tail_yaw", 8) * math.sin(w * tau + 1)
    p["jaw"] = g.get("jaw", 4)
    p["ear_l"] = p["ear_r"] = g.get("ears", -8) + 6 * math.sin(w * 2 * tau)
    return p


def animate(rig, sp, clips):
    """clips: [(name, frames, fn(frame) -> params, interpolation)]; pushes each as one NLA strip."""
    kin = Kin(sp)
    for name, n, fn, interp in clips:
        clip = c.Clip(rig, name, interp)
        for f in range(n + 1):
            rot, loc = solve(kin, fn(f))
            clip.key(f, rot, loc)
        clip.push()
