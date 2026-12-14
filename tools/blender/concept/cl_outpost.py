"""Zone outpost (palisade, huts, watchtower, fire pit, torches, signpost) for the concept renders. Metres."""
import math

from mathutils import Matrix, Vector

import cl_city as K
from cl_core import MB


def build_outpost(mb, cx, cy, hfn, rng, gate_ang, R=21.0, lit=True, detail=True):
    z0 = hfn(cx, cy)
    C = Vector((cx, cy, z0))

    def at(r, a, dz=0.0):
        x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
        return Vector((x, y, hfn(x, y) + dz))
    ns = 14
    for ri in range(4):
        r0, r1 = (R - 1) * ri / 4, (R - 1) * (ri + 1) / 4
        for k in range(24):
            a0, a1 = 2 * math.pi * k / 24, 2 * math.pi * (k + 1) / 24
            mb.quad("dirt", [at(r0, a0, 0.06), at(r0, a1, 0.06), at(r1, a1, 0.06), at(r1, a0, 0.06)], jit=0.25)
    ring = [at(R, 2 * math.pi * k / 28) for k in range(28)]
    gate = (at(R, gate_ang), 4.4)
    K.palisade(mb, ring, rng, 3.1, gate=gate)
    for s in (-1, 1):
        g = at(R, gate_ang + s * 0.17)
        K.post(mb, g, 6.4, 0.55)
        mb.box("gold", (g.x, g.y, g.z + 6.5), (0.7, 0.7, 0.25))
        K.lantern(mb, (g.x, g.y, g.z + 5.2), light=lit, size=1.5, watts=380)
        K.torch_post(mb, at(R - 1.8, gate_ang + s * 0.2), 2.4, light=lit, watts=240)
    gp = at(R, gate_ang)
    mb.box("beam", (gp.x, gp.y, gp.z + 6.0), (0.5, 7.0, 0.5), yaw=gate_ang + math.pi / 2)
    ex = Vector((-math.sin(gate_ang), math.cos(gate_ang), 0))
    K.banner(mb, (gp.x + ex.x * 0, gp.y + ex.y * 0, gp.z + 5.8), gate_ang + math.pi / 2, w=1.6, h=3.6)
    for k in range(5):
        a = gate_ang + math.pi + (k - 2) * 0.95
        r = rng.uniform(11.5, 13.0)
        p = at(r, a)
        if k == 2:
            K.round_house(mb, p, 3.5, 3.2, rng, lit)
        else:
            K.house2(mb, p, a + math.pi / 2, rng.uniform(6.2, 7.4), 5.8, 3.0, 1, rng, open_door=0.8 if k % 2 else 0.0, lit=lit)
    tw = at(R - 4.0, gate_ang + 0.95)
    for sx in (-1, 1):
        for sy in (-1, 1):
            K.seg(mb, "bark_iso", (tw.x + sx * 2.0, tw.y + sy * 2.0, tw.z - 0.4), (tw.x + sx * 1.8, tw.y + sy * 1.8, tw.z + 7.0), 0.4, 0.4)
    mb.box("plank", (tw.x, tw.y, tw.z + 7.0), (5.0, 5.0, 0.25), jit=0.2)
    for sx in (-1, 1):
        K.rail_run(mb, (tw.x + sx * 2.4, tw.y - 2.4, tw.z + 7.1), (tw.x + sx * 2.4, tw.y + 2.4, tw.z + 7.1))
        K.rail_run(mb, (tw.x - 2.4, tw.y + sx * 2.4, tw.z + 7.1), (tw.x + 2.4, tw.y + sx * 2.4, tw.z + 7.1))
    K.seg(mb, "beam", (tw.x - 1.8, tw.y - 1.8, tw.z + 7.0), (tw.x - 4.5, tw.y - 4.0, tw.z), 0.25, 0.25)
    K.roof_gable(mb, (tw.x, tw.y, tw.z + 7.1), 4.4, 4.4, 0.0, 2.6, 2.2, over=0.7)
    for sx in (-1, 1):
        for sy in (-1, 1):
            K.post(mb, (tw.x + sx * 2.0, tw.y + sy * 2.0, tw.z + 7.1), 2.7, 0.2)
    K.lantern(mb, (tw.x, tw.y, tw.z + 8.6), light=lit, size=1.2, watts=200)
    fp = at(2.5, gate_ang + 0.6)
    for k in range(10):
        a = 2 * math.pi * k / 10
        mb.blob("rock", (fp.x + math.cos(a) * 1.3, fp.y + math.sin(a) * 1.3, fp.z + 0.2), 0.42, sub=1, squash=0.7, amp=0.3, seed=k)
    mb.blob("glow_amber", (fp.x, fp.y, fp.z + 0.5), 0.8, sub=2, squash=0.9, amp=0.25, seed=3)
    for k in range(5):
        a = 6.28 * k / 5
        K.seg(mb, "bark_iso", (fp.x + math.cos(a) * 0.9, fp.y + math.sin(a) * 0.9, fp.z + 0.1), (fp.x, fp.y, fp.z + 0.7), 0.2, 0.2)
    K.add_light((fp.x, fp.y, fp.z + 1.4), "#ff8a35", 900, 0.6)
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.5
        p = fp + Vector((math.cos(a) * 3.0, math.sin(a) * 3.0, 0))
        mb.box("plank", (p.x, p.y, p.z + 0.25), (2.0, 0.5, 0.5), yaw=a + math.pi / 2, jit=0.2)
    if detail:
        for k in range(8):
            p = at(rng.uniform(8, 17), rng.uniform(0, 6.28))
            if rng.random() < 0.5:
                K.crate(mb, p, rng.uniform(0.7, 1.0), rng.uniform(0, 3))
            else:
                K.barrel(mb, p)
        for k in range(3):
            p = at(rng.uniform(7, 15), gate_ang + math.pi + rng.uniform(-1.4, 1.4))
            mb.blob("litter", p + Vector((0, 0, 0.4)), 1.0, sub=2, squash=0.7, amp=0.3, seed=k)
        K.tent(mb, at(14.0, gate_ang + 2.2, 0.05), gate_ang + 2.2, 3.4, 4.0, 2.4, "cloth_blue")
        K.tent(mb, at(14.0, gate_ang - 2.2, 0.05), gate_ang - 2.2, 3.4, 4.0, 2.4, "cloth_red")
    for k in range(1, 5):
        p = at(R + 6 * k, gate_ang + 0.0 + (0.12 if k % 2 else -0.12) * 0)
        q = Vector((p.x + ex.x * (4.2 if k % 2 else -4.2), p.y + ex.y * (4.2 if k % 2 else -4.2), 0))
        q.z = hfn(q.x, q.y)
        K.lamp_post(mb, q, 3.4, light=lit and k < 4, watts=160)
    sp = at(R + 14.5, gate_ang)
    sp = Vector((sp.x + ex.x * 5.0, sp.y + ex.y * 5.0, hfn(sp.x + ex.x * 5.0, sp.y + ex.y * 5.0)))
    K.signpost(mb, sp, gate_ang + math.pi, 3, rng)
    return z0
