"""Terrain synthesis: noise, hills/ridges, erosion, rivers, lakes, fords, pads, roads."""
import math
import numpy as np
from island import apply_island
from util import (BRIDGE_ARCH, blur, smoothstep, fbm, ridged, bilinear, catmull_rom, resample, smooth1d,
                  dist_to_polyline, poly_sdf, rect_sdf, stamp_nearest, stamp_blend)


def _hills(layout, X, Z, seed):
    h = np.zeros(X.shape)
    for k, hill in enumerate(layout.get("hills", [])):
        cx, cz = hill["pos"]
        dx, dz = X - cx, Z - cz
        d = np.hypot(dx, dz)
        r = hill["radius"]
        c = np.zeros(X.shape)
        cl = hill.get("cliff")
        if cl:
            vx, vz = cl["dir"]
            n = math.hypot(vx, vz)
            cosang = (dx * vx + dz * vz) / (d * n + 1e-9)
            c = np.maximum(cosang, 0) ** 1.5
            r = r * (1 - (1 - cl.get("radius_scale", 0.33)) * c)
        prof = 1 - smoothstep(d / r)
        h += hill["height"] * prof
        rough = hill.get("roughness", 0.0)
        if rough:
            rock = ridged(X, Z, hill.get("rough_wavelength", 9.0), 3, seed + 700 + k)
            h += rough * (0.08 + 1.2 * c) * (prof * (1 - prof) * 4) * (rock - 0.4)
    return h


def _ridges(layout, X, Z, seed):
    h = np.zeros(X.shape)
    for k, rd in enumerate(layout.get("ridges", [])):
        pts = catmull_rom(rd["points"], per_seg=8)
        d = dist_to_polyline(X, Z, pts)
        prof = 1 - smoothstep(d / rd["width"])
        wl = rd.get("wavelength", 60.0)
        # rotate + warp the lattice so value-noise crests do not line up with the map axes
        Xr = X * 0.825 - Z * 0.565 + 0.45 * wl * fbm(X, Z, wl * 3.0, 2, seed + 930 + k)
        Zr = X * 0.565 + Z * 0.825 + 0.45 * wl * fbm(X, Z, wl * 3.0, 2, seed + 960 + k)
        crest = ridged(Xr, Zr, wl, 5, seed + 900 + k)
        h += rd["height"] * prof * (0.55 + 0.9 * crest)
    return h


def hydraulic(h, rng, per_cell, steps=28, batch=3000):
    """Vectorised droplet erosion on a pixel grid (batches of droplets run in parallel in numpy)."""
    nz, nx = h.shape
    total = int(per_cell * nz * nx)
    for _ in range(max(1, total // batch)):
        px = rng.uniform(1, nx - 2, batch)
        pz = rng.uniform(1, nz - 2, batch)
        dx = np.zeros(batch)
        dz = np.zeros(batch)
        speed = np.ones(batch)
        water = np.ones(batch)
        sed = np.zeros(batch)
        alive = np.ones(batch, dtype=bool)
        for _s in range(steps):
            i, j = px.astype(int), pz.astype(int)
            fx, fz = px - i, pz - j
            h00, h10, h01, h11 = h[j, i], h[j, i + 1], h[j + 1, i], h[j + 1, i + 1]
            gx = (h10 - h00) * (1 - fz) + (h11 - h01) * fz
            gz = (h01 - h00) * (1 - fx) + (h11 - h10) * fx
            hold = h00 * (1 - fx) * (1 - fz) + h10 * fx * (1 - fz) + h01 * (1 - fx) * fz + h11 * fx * fz
            dx = dx * 0.3 - gx * 0.7
            dz = dz * 0.3 - gz * 0.7
            ln = np.hypot(dx, dz)
            ln[ln < 1e-9] = 1
            dx, dz = dx / ln, dz / ln
            nxp, nzp = px + dx, pz + dz
            alive &= (nxp > 1) & (nxp < nx - 2) & (nzp > 1) & (nzp < nz - 2)
            if not alive.any():
                break
            nxp = np.where(alive, nxp, px)
            nzp = np.where(alive, nzp, pz)
            hn = bilinear(h, 1.0, nxp + 0.5, nzp + 0.5)
            dh = hn - hold
            cap = np.maximum(-dh, 0.01) * speed * water * 2.0
            dep = np.where((sed > cap) | (dh > 0),
                           np.where(dh > 0, np.minimum(dh, sed), (sed - cap) * 0.3), 0.0)
            ero = np.where(dep == 0, np.minimum((cap - sed) * 0.2, np.maximum(-dh, 0)), 0.0)
            amt = (dep - ero) * alive
            sed = sed - amt
            w = [(1 - fx) * (1 - fz), fx * (1 - fz), (1 - fx) * fz, fx * fz]
            for (jj, ii), wk in zip([(j, i), (j, i + 1), (j + 1, i), (j + 1, i + 1)], w):
                np.add.at(h, (jj, ii), amt * wk)
            speed = np.sqrt(np.maximum(speed * speed - dh * 4.0, 0.01))
            water *= 0.97
            px, pz = nxp, nzp
    return h


def thermal(h, res, iters, talus_deg):
    T = math.tan(math.radians(talus_deg)) * res
    for _ in range(iters):
        p = np.pad(h, 1, mode="edge")
        nb = (p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:])
        moves = [np.maximum(h - n, T) - T for n in nb]
        moves = [m * 0.125 for m in moves]
        h -= sum(moves)
        h[:-1, :] += moves[0][1:, :]
        h[1:, :] += moves[1][:-1, :]
        h[:, :-1] += moves[2][:, 1:]
        h[:, 1:] += moves[3][:, :-1]
    return h


def _serpentine(a, b, sw, radius, span):
    """Switchbacks from a to b: straight legs across the slope joined by semicircular hairpins."""
    ax = (b - a) / np.hypot(*(b - a))
    nrm = np.array([-ax[1], ax[0]])
    La = float(np.hypot(*(b - a)))
    legs = sw + 1
    inc = (La - sw * 2 * radius) / legs
    assert inc >= 0, "serpentine too short for radius"
    h = span / 2
    targets = [-h if k % 2 == 0 else h for k in range(sw)] + [0.0]
    pts, u, lat = [a], 0.0, 0.0
    for k, tg in enumerate(targets):
        ue = u + inc
        n = max(1, int(math.hypot(ue - u, tg - lat) // 2))
        for i in range(1, n + 1):
            f = i / n
            pts.append(a + ax * (u + (ue - u) * f) + nrm * (lat + (tg - lat) * f))
        if k < sw:
            sgn = 1.0 if tg > 0 else -1.0
            na = max(6, int(math.pi * radius // 1.5))
            for i in range(1, na + 1):
                th = math.pi * (1 - i / na)
                pts.append(a + ax * (ue + radius + radius * math.cos(th)) + nrm * (tg + sgn * radius * math.sin(th)))
            u, lat = ue + 2 * radius, tg
    return pts


def sample_path(points, step):
    """Expand serpentine items, spline through the points, resample uniformly."""
    pts = []
    for it in points:
        if isinstance(it, dict):
            sp = it["serpentine"]
            seg = _serpentine(np.array(pts[-1], dtype=float), np.array(sp["to"], dtype=float),
                              sp["switchbacks"], sp["radius"], sp["span"])
            pts.extend([list(p) for p in seg[1:]])
        else:
            pts.append(list(it[:2]))
    return resample(catmull_rom(pts, per_seg=6), step)


def grade_clamp(p, ds, g):
    p = p.copy()
    lim = g * ds
    for i in range(1, len(p)):
        p[i] = min(max(p[i], p[i - 1] - lim), p[i - 1] + lim)
    for i in range(len(p) - 2, -1, -1):
        p[i] = min(max(p[i], p[i + 1] - lim), p[i + 1] + lim)
    return p


def build_terrain(layout, res):
    seed = layout["seed"]
    W, D = layout["size_m"]
    nx, nz = int(round(W / res)), int(round(D / res))
    X, Z = np.meshgrid((np.arange(nx) + 0.5) * res, (np.arange(nz) + 0.5) * res)
    nc = layout.get("noise", {})
    H = nc.get("base_level", 10.0) + nc.get("amplitude", 2.0) * fbm(X, Z, nc.get("wavelength", 70.0), 5, seed)
    H += nc.get("detail_amp", 0.1) * fbm(X, Z, 4.0, 2, seed + 55)
    H += _hills(layout, X, Z, seed) + _ridges(layout, X, Z, seed)
    ero = layout.get("erosion", {})
    if ero.get("droplets_per_cell", 0.3) > 0:
        H0 = H.copy()
        H = H0 + blur(hydraulic(H.copy(), np.random.default_rng(seed), ero.get("droplets_per_cell", 0.3)) - H0, 1.5 / res * 0.5)
    H = thermal(H, res, ero.get("thermal_iters", 8), ero.get("talus_deg", 52))
    T = {"X": X, "Z": Z, "nx": nx, "nz": nz, "res": res}
    step = min(res, 1.0)

    # ---- lakes
    lakes = []
    lake_sdf = np.full(H.shape, np.inf)
    lake_level = np.zeros(H.shape)
    for lk in layout.get("lakes", []):
        poly = lk["polygon"]
        sdf = poly_sdf(X, Z, poly)
        level = lk.get("level")
        if level is None:
            pa = np.array(poly)
            level = float(np.mean(bilinear(H, res, pa[:, 0], pa[:, 1]))) - 0.3
        bank, valley, shore = lk.get("bank", 3.0), lk.get("valley", 10.0), lk.get("shore_m", 4.0)
        F = level + 0.4 + 0.05 * np.maximum(sdf, 0)
        wf = 1 - smoothstep((sdf - bank) / valley)
        Hf = H + (F - H) * wf
        bed = level - lk["depth"] * smoothstep(-sdf / shore)
        new = np.where(sdf < 0, bed, level + (Hf - level) * smoothstep(sdf / bank))
        H = np.where(sdf < bank + valley, new, H)
        lake_level = np.where(sdf < lake_sdf, level, lake_level)
        lake_sdf = np.minimum(lake_sdf, sdf)
        lakes.append({"id": lk["id"], "polygon": poly, "level": level, "depth": lk["depth"]})

    # ---- rivers
    rivers = []
    river_edge = np.full(H.shape, np.inf)
    river_S = np.zeros(H.shape)
    for rv in layout.get("rivers", []):
        pts_in = rv["points"]
        pts, s = sample_path([p[:2] for p in pts_in], step)
        wp = np.array([p[2] if len(p) > 2 else rv["width"] for p in pts_in], dtype=float)
        width = np.interp(s, np.linspace(0, s[-1], len(wp)), wp)
        tcl = bilinear(H, res, pts[:, 0], pts[:, 1])
        S = smooth1d(tcl, rv.get("smooth_m", 25.0) / step) + rv.get("level_offset", -0.7)
        S = np.minimum.accumulate(S)
        for i in range(1, len(S)):
            S[i] = min(S[i], S[i - 1] - 0.0004 * step)
        hw = width / 2
        bank, valley = rv.get("bank", 2.5), rv.get("valley", 14.0)
        d, o = stamp_nearest(nz, nx, res, pts, hw + bank + valley, {"S": S, "hw": hw})
        m = np.isfinite(d)
        depth = rv["depth"]
        Sx, hwx = o["S"], np.maximum(o["hw"], 1e-6)
        dd = np.where(m, d, 0.0)
        F = Sx + 0.5 + 0.05 * np.maximum(dd - hwx, 0)
        wf = 1 - smoothstep((dd - (hwx + bank)) / valley)
        Hf = H + (F - H) * wf
        bed = Sx - depth * (1 - np.minimum(dd / hwx, 1) ** 2)
        t = smoothstep((dd - hwx) / bank)
        new = np.where(dd < hwx, bed, Sx + (Hf - Sx) * t)
        H = np.where(m, new, H)
        edge = np.where(m, dd - o["hw"], np.inf)
        river_S = np.where(edge < river_edge, o["S"], river_S)
        river_edge = np.minimum(river_edge, edge)
        rivers.append({"id": rv["id"], "pts": pts, "S": S, "width": width, "depth": depth, "step": step})

    # ---- fords
    fords = []
    for fd in layout.get("fords", []):
        rv = next(r for r in rivers if r["id"] == fd["river"])
        k = int(np.argmin(np.hypot(*(rv["pts"] - np.array(fd["at"])).T)))
        c, Sk, L = rv["pts"][k], float(rv["S"][k]), fd["length"]
        dc = np.hypot(X - c[0], Z - c[1])
        w = (1 - smoothstep((dc - L / 2 + 2.5) / 2.5)) * (river_edge < rv["width"][k] / 2 + 3)
        H = H + (np.maximum(H, Sk - fd.get("depth", 0.4)) - H) * w
        fords.append({"id": fd["id"], "river": fd["river"], "pos": [float(c[0]), float(c[1])], "length": L,
                      "depth": fd.get("depth", 0.4), "surface": Sk})

    # ---- pads
    pads = []
    pad_dist = np.full(H.shape, np.inf)
    pad_path = np.full(H.shape, np.inf)
    def apply_pad(pd, H):
        if "points" in pd:   # polygon pad: evaluated in its bounding window only
            P = np.array(pd["points"], float)
            m = int(math.ceil((pd.get("blend", 6.0) + 12.0) / res))
            i0, i1 = max(int(P[:, 0].min() / res) - m, 0), min(int(P[:, 0].max() / res) + m + 1, nx)
            j0, j1 = max(int(P[:, 1].min() / res) - m, 0), min(int(P[:, 1].max() / res) + m + 1, nz)
            win = (slice(j0, j1), slice(i0, i1))
            sdf = poly_sdf(X[win], Z[win], P)
            Hw = H[win]
            tgt = pd.get("height", "auto")
            if isinstance(tgt, str):
                inside = sdf < 0
                base = float(Hw[inside].mean()) if inside.any() else float(bilinear(H, res, *P.mean(axis=0)))
                tgt = base + float(tgt[4:] or 0)
            H[win] = Hw + (tgt - Hw) * (1 - smoothstep(sdf / pd.get("blend", 6.0)))
            pad_dist[win] = np.minimum(pad_dist[win], sdf)
            if pd.get("ground", "paved") == "paved":
                pad_path[win] = np.minimum(pad_path[win], sdf)
            pads.append({**pd, "height": round(float(tgt), 3)})
            return H
        sdf = rect_sdf(X, Z, pd["center"], pd["size"], pd.get("yaw_deg", 0.0))
        tgt = pd.get("height", "auto")
        if isinstance(tgt, str):
            tgt = float(H[sdf < 0].mean()) + float(tgt[4:] or 0)
        H = H + (tgt - H) * (1 - smoothstep(sdf / pd.get("blend", 6.0)))
        pad_dist[:] = np.minimum(pad_dist, sdf)
        if pd.get("ground", "paved") == "paved":
            pad_path[:] = np.minimum(pad_path, sdf)
        pads.append({**pd, "height": round(float(tgt), 3)})
        return H

    for pd in layout.get("pads", []):
        if not pd.get("late"):
            H = apply_pad(pd, H)

    # ---- roads
    roads = []
    bridges = []
    bridge_prof = {}
    road_edge = np.full(H.shape, np.inf)
    spans_by_road = {}
    for br in layout.get("bridges", []):
        spans_by_road.setdefault(br["road"], []).append(("bridge", br))
    for fd in layout.get("fords", []):
        if fd.get("road"):
            spans_by_road.setdefault(fd["road"], []).append(("ford", fd))
    for rd in layout.get("roads", []):
        pts, s = sample_path(rd["points"], step)
        hwr = rd["width"] / 2
        shoulder = rd.get("shoulder", 3.0 if rd.get("type", "road") == "road" else 2.0)
        p = smooth1d(bilinear(H, res, pts[:, 0], pts[:, 1]), rd.get("smooth_m", 5.0) / step)
        skip = np.zeros(len(pts), dtype=bool)
        spans = []
        for kind, sp in spans_by_road.get(rd["id"], []):
            if kind == "bridge":
                # abutments: the wet run of the road around "at", plus a land margin on both sides; the deck
                # rests on the higher bank and the road profile ramps up to it (grade-limited, see below)
                k = int(np.argmin(np.hypot(*(pts - np.array(sp["at"])).T)))
                wdm = np.maximum(np.where(river_edge <= 0.3, np.maximum(river_S - H, 0), 0),
                                 np.where(lake_sdf <= 0.3, np.maximum(lake_level - H, 0), 0))
                wet = bilinear(wdm, res, pts[:, 0], pts[:, 1]) > 0.03
                lim_i = int(60 / step)
                cand = [j for j in range(max(k - lim_i, 0), min(k + lim_i, len(pts))) if wet[j]]
                j = min(cand, key=lambda q: abs(q - k)) if cand else k
                w0 = w1 = j
                while w0 > 0 and wet[w0 - 1]:
                    w0 -= 1
                while w1 < len(pts) - 1 and wet[w1 + 1]:
                    w1 += 1
                m = max(1, int(round(sp.get("land_margin", 1.5) / step)))
                arch = BRIDGE_ARCH.get(sp.get("prop"))
                i0, i1 = max(w0 - m, 0), min(w1 + m, len(pts) - 1)
                if arch:   # abutments at the model ends (ground level), the wet run inside the flat middle
                    wl = float(s[w1] - s[w0])
                    sxa = min(max((wl + 2.0) / arch["flat"], arch["sx"][0]), arch["sx"][1])
                    sc_ = float(s[w0] + s[w1]) / 2
                    i0 = int(np.argmin(np.abs(s - (sc_ - arch["length"] * sxa / 2))))
                    i1 = int(np.argmin(np.abs(s - (sc_ + arch["length"] * sxa / 2))))
                jj = (int(pts[j][1] / res), int(pts[j][0] / res))
                surf = float(max(river_S[jj] if river_edge[jj] <= 0.3 else 0.0, lake_level[jj] if lake_sdf[jj] <= 0.3 else 0.0))
                ha = float(bilinear(H, res, *pts[i0]))
                hb = float(bilinear(H, res, *pts[i1]))
                extra = {}
                if arch:
                    base = max(ha, hb, surf + 0.6 - arch["rise"])
                    deck = base + arch["rise"]
                    u = np.abs(s[i0:i1 + 1] - sc_)
                    ramp_l = arch["ramp"] * sxa
                    prof = base + arch["rise"] * np.clip((arch["length"] * sxa / 2 - u) / ramp_l, 0, 1)
                    extra = {"base_y": round(base, 3), "flat_m": round(arch["flat"] * sxa, 2),
                             "ramp_m": round(ramp_l, 2), "sx": round(sxa, 4)}
                else:
                    deck = max(ha, hb, surf + 0.6) + sp.get("deck_lift", 0.15)
                    prof = np.full(i1 - i0 + 1, deck)
                p[i0:i1 + 1] = prof
                skip[i0:i1 + 1] = True
                spans.append({"kind": "bridge", "id": sp["id"], "i0": i0, "i1": i1})
                bridge_prof[sp["id"]] = prof
                bridges.append({**extra, "id": sp["id"], "road": rd["id"], "a": [round(float(pts[i0][0]), 2), round(float(pts[i0][1]), 2)],
                                "b": [round(float(pts[i1][0]), 2), round(float(pts[i1][1]), 2)],
                                "deck_y": round(deck, 3), "width": sp["width"], "prop": sp.get("prop", "bridge_stone")})
            else:
                c = np.array(next(f for f in fords if f["id"] == sp["id"])["pos"])
                idx = np.where(np.hypot(*(pts - c).T) <= sp["length"] / 2)[0]
                skip[idx] = True
                spans.append({"kind": "ford", "id": sp["id"], "i0": int(idx[0]), "i1": int(idx[-1])})
        for key, ei in (("join_start", 0), ("join_end", -1)):
            if not rd.get(key):
                continue
            tgt = next(r for r in roads if r["id"] == rd[key])
            p[ei] = tgt["y"][int(np.argmin(np.hypot(*(tgt["pts"] - pts[ei]).T)))]
            near = np.array([np.hypot(*(tgt["pts"] - q).T).min() for q in pts])
            lim = tgt["width"] / 2 + hwr * 0.5
            skip[near < lim] = True
            half = len(pts) // 2
            jn = np.where(near < lim + shoulder)[0]
            jn = jn[jn < half] if ei == 0 else jn[jn >= half]
            if len(jn):
                spans.append({"kind": "junction", "id": rd[key], "i0": int(jn[0]), "i1": int(jn[-1])})
        p = grade_clamp(p, step, rd["max_grade"] * 0.92)
        lim_g = rd["max_grade"] * 0.92 * step
        for sp_ in spans:
            if sp_["kind"] != "bridge":
                continue
            p[sp_["i0"]:sp_["i1"] + 1] = bridge_prof[sp_["id"]]
            for i in range(sp_["i0"] - 1, -1, -1):
                p[i] = min(max(p[i], p[i + 1] - lim_g), p[i + 1] + lim_g)
            for i in range(sp_["i1"] + 1, len(p)):
                p[i] = min(max(p[i], p[i - 1] - lim_g), p[i - 1] + lim_g)
        ps = pts[~skip]
        # work on the bounding window of the road only (margin covers the blur kernel and the shoulder)
        m = int(math.ceil((hwr + shoulder) / res)) + int(math.ceil(9.0 / res)) + 3
        i0, i1 = max(int(ps[:, 0].min() / res) - m, 0), min(int(ps[:, 0].max() / res) + m + 1, nx)
        j0, j1 = max(int(ps[:, 1].min() / res) - m, 0), min(int(ps[:, 1].max() / res) + m + 1, nz)
        win = (slice(j0, j1), slice(i0, i1))
        off = np.array([i0 * res, j0 * res])
        Hw = H[win]
        Hs = blur(Hw, 3.0 / res)
        pl = ps - off
        w, hf, dl, d = stamp_blend(j1 - j0, i1 - i0, res, pl, hwr, shoulder, p[~skip],
                                   p[~skip] - bilinear(Hs, res, pl[:, 0], pl[:, 1]))
        w = w * smoothstep(np.minimum(river_edge[win], lake_sdf[win]) / 2.0)
        sb = smoothstep((d - hwr) / (shoulder * 1.0))
        tgt = hf + ((Hs + dl) - hf) * np.where(np.isfinite(sb), sb, 0)
        H[win] = Hw + (tgt - Hw) * w
        road_edge[win] = np.minimum(road_edge[win], d - hwr)
        roads.append({"id": rd["id"], "type": rd.get("type", "road"), "width": rd["width"],
                      "max_grade": rd["max_grade"], "pts": pts, "y": p, "step": step, "spans": spans})

    # pads flagged "late" level the ground after the roads (a road ends on them instead of cutting a bowl)
    for pd in layout.get("pads", []):
        if pd.get("late"):
            H = apply_pad(pd, H)

    # ---- island: coast, beach, sea floor
    sea_t = None
    if layout.get("island"):
        H, sea_t, sea_edge, sea_level = apply_island(layout, X, Z, H, res, river_edge, seed)
        T["sea_edge"] = sea_edge

    # ---- water
    depth_r = np.where(river_edge <= 0.3, np.maximum(river_S - H, 0), 0.0)
    depth_l = np.where(lake_sdf <= 0.3, np.maximum(lake_level - H, 0), 0.0)
    surface = np.where(depth_r >= depth_l, river_S, lake_level)
    if sea_t is not None:
        depth_r = np.where(sea_t > 0, 0.0, depth_r)
        depth_l = np.where(sea_t > 0, 0.0, depth_l)
        depth_s = np.where(sea_t > 0, np.maximum(sea_level - H, 0), 0.0)
        surface = np.where(depth_s > 0, sea_level, surface)
    else:
        depth_s = 0.0
    wd = np.maximum(np.maximum(depth_r, depth_l), depth_s)
    wd[wd < 0.02] = 0.0
    T.update(H=H, water_depth=wd, water_surface=surface,
             water_edge=np.minimum(river_edge, lake_sdf), road_edge=road_edge, pad_dist=pad_dist, pad_path=pad_path,
             rivers=rivers, lakes=lakes, fords=fords, pads=pads, roads=roads, bridges=bridges)
    return T
