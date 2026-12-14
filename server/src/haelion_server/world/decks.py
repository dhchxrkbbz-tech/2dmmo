"""Multi-level walkable surfaces (S-060, D-53..D-62): `shared/world/<map>/decks.json`.

Height rule (the client implements the same, see `shared/data/deck_vectors.json`): the floor at (x, z) for someone standing
at height `y` is the highest surface (decks and the terrain) whose height is <= y + STEP_UP. A point belongs to a surface when
it is inside its outline or within EPS of its boundary. Kinds: `poly` (planar polygon), `strip` (centreline + width, mitred
quads), `mesh` (triangles)."""
import json
import math
import re
from pathlib import Path
from typing import Any

EPS = 0.02  # inclusive boundary test, metres
STEP_UP = 0.5
STEP_DOWN = 0.5
HEIGHT_TOL = 1e-6  # `h <= y + STEP_UP + HEIGHT_TOL`
MAX_POLY_VERTS = 32
MITRE_MIN = 0.25  # lower bound of 1 + cos(turn) in the mitre length: sharper bends are cut off (the generator keeps bends < 150 deg)
RAIL_HALF_T = 0.1  # rail collider: half thickness
RAIL_H = 1.1  # rail collider: height above the higher end of the edge
LOS_BELOW = 0.3  # a floor this far below the sight ray still blocks it (rising floor)
LOS_THICK = 0.4  # deck thickness: a floor this far above the ray (underside) blocks it
CELL_M = 4.0
MARGIN_M = 0.5  # a piece is registered this far beyond its outline
STEP_M = 0.25  # sight-ray sampling
MATERIALS = ("wood", "stone", "rope", "bark", "moss")
_ID = re.compile(r"[a-z0-9_]+")
_EPS2 = EPS * EPS


class DeckError(ValueError):
    pass


def _seg_d2(px: float, pz: float, ax: float, az: float, bx: float, bz: float) -> float:
    dx, dz = bx - ax, bz - az
    l2 = dx * dx + dz * dz
    t = 0.0 if l2 < 1e-12 else min(max(((px - ax) * dx + (pz - az) * dz) / l2, 0.0), 1.0)
    ex, ez = px - (ax + dx * t), pz - (az + dz * t)
    return ex * ex + ez * ez


def _segs_d2(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float], d: tuple[float, float]) -> float:
    """Squared distance of two segments in x/z (0 when they cross)."""
    def side(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    if side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0:
        return 0.0
    return min(_seg_d2(*a, *c, *d), _seg_d2(*b, *c, *d), _seg_d2(*c, *a, *b), _seg_d2(*d, *a, *b))


def _strip_overlaps_itself(pts: list[tuple[float, float, float]], width: float) -> bool:
    """A strip whose centreline comes back within `width` of itself in x/z (a spiral passing over itself): the height
    lookup would hide one of the two layers. Neighbours closer than 2 widths along the line are a bend, not an overlap."""
    xz = [(p[0], p[2]) for p in pts]
    arc = [0.0]
    for i in range(1, len(xz)):
        arc.append(arc[-1] + math.dist(xz[i - 1], xz[i]))
    w2 = width * width
    for i in range(len(xz) - 1):
        for j in range(i + 2, len(xz) - 1):
            if arc[j] - arc[i + 1] >= 2 * width and _segs_d2(xz[i], xz[i + 1], xz[j], xz[j + 1]) < w2:
                return True
    return False


def _inside(px: float, pz: float, xz: list[tuple[float, float]]) -> bool:
    """Inside the polygon or within EPS of its boundary."""
    inside, j = False, len(xz) - 1
    for i in range(len(xz)):
        ax, az = xz[j]
        bx, bz = xz[i]
        if (az > pz) != (bz > pz) and px < (bx - ax) * (pz - az) / (bz - az) + ax:
            inside = not inside
        j = i
    if inside:
        return True
    j = len(xz) - 1
    for i in range(len(xz)):
        if _seg_d2(px, pz, *xz[j], *xz[i]) <= _EPS2:
            return True
        j = i
    return False


def _plane(p: list[tuple[float, float, float]]) -> tuple[float, float, float, float, float]:
    """Plane through the first vertices that are not collinear in xz: (h0, dh/dx, dh/dz, x0, z0)."""
    x0, y0, z0 = p[0]
    for i in range(1, len(p)):
        for j in range(i + 1, len(p)):
            ux, uy, uz = p[i][0] - x0, p[i][1] - y0, p[i][2] - z0
            vx, vy, vz = p[j][0] - x0, p[j][1] - y0, p[j][2] - z0
            ny = uz * vx - ux * vz
            if abs(ny) > 1e-9:
                nx, nz = uy * vz - uz * vy, ux * vy - uy * vx
                return y0, -nx / ny, -nz / ny, x0, z0
    raise DeckError("polygon has no area")


def _edge(v: Any, ids: set[str], where: str) -> str:
    if v in ("rail", "open"):
        return v
    if isinstance(v, dict) and set(v) == {"link"} and isinstance(v["link"], str):
        return "link"
    raise DeckError(f"{where}: edge must be 'rail', 'open' or {{\"link\": id}}")


def _pt3(p: Any, where: str) -> tuple[float, float, float]:
    if not (isinstance(p, (list, tuple)) and len(p) == 3 and all(isinstance(c, (int, float)) and not isinstance(c, bool)
                                                                  and math.isfinite(c) for c in p)):
        raise DeckError(f"{where}: points must be [x, y, z] numbers")
    return float(p[0]), float(p[1]), float(p[2])


def _rail(a: tuple[float, float], ya: float, b: tuple[float, float], yb: float) -> tuple[float, ...] | None:
    """Rail collider of one edge: a box centred on the edge, long axis along it, half length = edge/2 + RAIL_HALF_T
    (so consecutive rails overlap at corners), half thickness RAIL_HALF_T, y from the lower end to the higher end + RAIL_H.
    Layout of Colliders: (1, cx, cz, half_w, half_d, cos, sin, y0, y1) with local x = (cos, -sin), i.e. cos = ux, sin = -uz."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dz)
    if n < 1e-6:
        return None
    return (1, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, n / 2 + RAIL_HALF_T, RAIL_HALF_T, dx / n, -dz / n,
            min(ya, yb), max(ya, yb) + RAIL_H)


def strip_quads(pts: list[tuple[float, float, float]], width: float) -> tuple[list, list]:
    """Offset polylines of a strip: side 0 ('left') is the centreline direction (dx, dz) turned to (-dz, dx); the corners
    are mitred: offset = half width * (n1 + n2) / max(1 + n1.n2, MITRE_MIN) with n1, n2 the unit normals of the neighbours."""
    hw, n = width / 2, len(pts)
    norms = []
    for i in range(n - 1):
        dx, dz = pts[i + 1][0] - pts[i][0], pts[i + 1][2] - pts[i][2]
        d = math.hypot(dx, dz)
        if d < 1e-6:
            raise DeckError("strip has two coincident points")
        norms.append((-dz / d, dx / d))
    left, right = [], []
    for i, (x, _, z) in enumerate(pts):
        if i == 0 or i == n - 1:
            ox, oz = norms[0 if i == 0 else -1]
            ox, oz = ox * hw, oz * hw
        else:
            (ax, az), (bx, bz) = norms[i - 1], norms[i]
            k = hw / max(1 + ax * bx + az * bz, MITRE_MIN)
            ox, oz = (ax + bx) * k, (az + bz) * k
        left.append((x + ox, z + oz))
        right.append((x - ox, z - oz))
    return left, right


class Surface:
    """One deck surface: its pieces (outline + height function) and the rail colliders its `rail` edges make."""

    def __init__(self, d: dict[str, Any], ids: set[str]) -> None:
        sid = d.get("id")
        if not isinstance(sid, str) or not _ID.fullmatch(sid):
            raise DeckError(f"surface id must match [a-z0-9_]+ (got {sid!r})")
        self.id = sid
        where = f"surface '{sid}'"
        self.mat = d.get("mat")
        if self.mat is not None and self.mat not in MATERIALS:
            raise DeckError(f"{where}: 'mat' must be one of {', '.join(MATERIALS)}")
        self.pieces: list[tuple[list[tuple[float, float]], tuple[float, ...]]] = []  # (outline xz, height spec)
        self.rails: list[tuple[float, ...]] = []
        self.links: list[str] = []
        self.grade = 0.0  # steepest tan(slope)
        kind = d.get("kind")
        pts_raw = d.get("pts")
        if kind == "poly":
            self._poly(d, pts_raw, where, ids)
        elif kind == "strip":
            self._strip(d, pts_raw, where, ids)
        elif kind == "mesh":
            self._mesh(d, d.get("tris"), where)
        else:
            raise DeckError(f"{where}: kind must be poly, strip or mesh")
        if not self.pieces:
            raise DeckError(f"{where}: no area")

    def _link(self, v: Any, where: str, ids: set[str]) -> str:
        kind = _edge(v, ids, where)
        if kind == "link":
            self.links.append(v["link"])
        return kind

    def _poly(self, d: dict[str, Any], pts_raw: Any, where: str, ids: set[str]) -> None:
        if not isinstance(pts_raw, list) or not 3 <= len(pts_raw) <= MAX_POLY_VERTS:
            raise DeckError(f"{where}: poly needs 3..{MAX_POLY_VERTS} points")
        pts = [_pt3(p, where) for p in pts_raw]
        edges = d.get("edges")
        if not isinstance(edges, list) or len(edges) != len(pts):
            raise DeckError(f"{where}: 'edges' must have one entry per vertex")
        h0, gx, gz, x0, z0 = _plane(pts)
        for x, y, z in pts:
            if abs(h0 + gx * (x - x0) + gz * (z - z0) - y) > EPS:
                raise DeckError(f"{where}: polygon is not planar (> {EPS} m)")
        self.grade = math.hypot(gx, gz)
        xz = [(p[0], p[2]) for p in pts]
        self.pieces.append((xz, ("p", h0, gx, gz, x0, z0)))
        for i, e in enumerate(edges):
            if self._link(e, where, ids) == "rail":
                j = (i + 1) % len(pts)
                if (r := _rail(xz[i], pts[i][1], xz[j], pts[j][1])) is not None:
                    self.rails.append(r)

    def _strip(self, d: dict[str, Any], pts_raw: Any, where: str, ids: set[str]) -> None:
        if not isinstance(pts_raw, list) or len(pts_raw) < 2:
            raise DeckError(f"{where}: strip needs 2+ points")
        pts = [_pt3(p, where) for p in pts_raw]
        w = d.get("width")
        if isinstance(w, bool) or not isinstance(w, (int, float)) or w <= 0:
            raise DeckError(f"{where}: 'width' must be > 0")
        sides, ends = d.get("sides"), d.get("ends")
        if not (isinstance(sides, list) and len(sides) == 2 and isinstance(ends, list) and len(ends) == 2):
            raise DeckError(f"{where}: 'sides' and 'ends' must have two entries")
        sk = [self._link(v, where, ids) for v in sides]
        ek = [self._link(v, where, ids) for v in ends]
        if _strip_overlaps_itself(pts, float(w)):
            raise DeckError(f"{where}: strip overlaps itself in x/z; split it into linked strips (each turn < 360 deg)")
        left, right = strip_quads(pts, float(w))
        for i in range(len(pts) - 1):
            a, b = pts[i], pts[i + 1]
            dx, dz = b[0] - a[0], b[2] - a[2]
            l2 = dx * dx + dz * dz
            quad = [left[i], left[i + 1], right[i + 1], right[i]]
            self.pieces.append((quad, ("s", a[0], a[1], a[2], dx, dz, l2, b[1] - a[1])))
            self.grade = max(self.grade, abs(b[1] - a[1]) / math.sqrt(l2))
            for chain, k in ((left, sk[0]), (right, sk[1])):
                if k == "rail" and (r := _rail(chain[i], a[1], chain[i + 1], b[1])) is not None:
                    self.rails.append(r)
        n = len(pts) - 1
        for k, (p, q, y) in zip(ek, ((right[0], left[0], pts[0][1]), (left[n], right[n], pts[n][1]))):
            if k == "rail" and (r := _rail(p, y, q, y)) is not None:
                self.rails.append(r)

    def _mesh(self, d: dict[str, Any], tris: Any, where: str) -> None:
        if not isinstance(tris, list) or not tris:
            raise DeckError(f"{where}: mesh needs 'tris'")
        opened = set()
        for o in d.get("open", []):
            if not (isinstance(o, list) and len(o) == 2 and o[0] in range(len(tris)) and o[1] in (0, 1, 2)):
                raise DeckError(f"{where}: 'open' entries must be [triangle, edge 0..2]")
            opened.add((o[0], o[1]))
        count: dict[tuple, int] = {}
        keyed = []
        for ti, t in enumerate(tris):
            if not isinstance(t, list) or len(t) != 3:
                raise DeckError(f"{where}: a triangle has 3 points")
            p = [_pt3(v, where) for v in t]
            h0, gx, gz, x0, z0 = _plane(p)
            self.grade = max(self.grade, math.hypot(gx, gz))
            xz = [(v[0], v[2]) for v in p]
            self.pieces.append((xz, ("p", h0, gx, gz, x0, z0)))
            for e in range(3):
                a, b = (round(xz[e][0] * 100), round(xz[e][1] * 100)), (round(xz[(e + 1) % 3][0] * 100), round(xz[(e + 1) % 3][1] * 100))
                k = (min(a, b), max(a, b))
                count[k] = count.get(k, 0) + 1
                keyed.append((ti, e, k, p))
        for ti, e, k, p in keyed:
            if count[k] == 1 and (ti, e) not in opened:
                a, b = p[e], p[(e + 1) % 3]
                if (r := _rail((a[0], a[2]), a[1], (b[0], b[2]), b[1])) is not None:
                    self.rails.append(r)


def _height(spec: tuple[float, ...], x: float, z: float) -> float:
    if spec[0] == "p":
        _, h0, gx, gz, x0, z0 = spec
        return h0 + gx * (x - x0) + gz * (z - z0)
    _, ax, ay, az, dx, dz, l2, dy = spec
    t = min(max(((x - ax) * dx + (z - az) * dz) / l2, 0.0), 1.0)
    return ay + dy * t


class DeckMap:
    def __init__(self, surfaces: list[Surface]) -> None:
        self.surfaces = {s.id: s for s in surfaces}
        self._grid: dict[tuple[int, int], list[tuple[str, list, tuple, tuple]]] = {}
        for s in sorted(surfaces, key=lambda s: s.id):
            for xz, spec in s.pieces:
                x0, x1 = min(p[0] for p in xz) - EPS, max(p[0] for p in xz) + EPS
                z0, z1 = min(p[1] for p in xz) - EPS, max(p[1] for p in xz) + EPS
                item = (s.id, xz, spec, (x0, z0, x1, z1))
                for i in range(math.floor((x0 - MARGIN_M) / CELL_M), math.floor((x1 + MARGIN_M) / CELL_M) + 1):
                    for j in range(math.floor((z0 - MARGIN_M) / CELL_M), math.floor((z1 + MARGIN_M) / CELL_M) + 1):
                        self._grid.setdefault((i, j), []).append(item)

    @classmethod
    def from_dict(cls, d: Any) -> "DeckMap":
        if not isinstance(d, dict) or d.get("version") != 1 or not isinstance(d.get("surfaces"), list):
            raise DeckError("decks.json: needs 'version': 1 and a 'surfaces' list")
        ids: set[str] = set()
        out = []
        for sd in d["surfaces"]:
            s = Surface(sd, ids)
            if s.id in ids:
                raise DeckError(f"duplicate surface id '{s.id}'")
            ids.add(s.id)
            out.append(s)
        for s in out:
            for ln in s.links:
                if ln not in ids or ln == s.id:
                    raise DeckError(f"surface '{s.id}': link to unknown surface '{ln}'")
        return cls(out)

    @classmethod
    def load(cls, path: Path) -> "DeckMap":
        try:
            return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, ValueError) as e:
            raise DeckError(f"{path}: {e}") from None

    def steepest_deg(self) -> float:
        """Steepest slope of any surface, degrees (the generator checks it against `balance.terrain.max_slope_deg`)."""
        return max((math.degrees(math.atan(s.grade)) for s in self.surfaces.values()), default=0.0)

    def rail_boxes(self) -> list[tuple[float, ...]]:
        return [r for s in sorted(self.surfaces.values(), key=lambda s: s.id) for r in s.rails]

    def near(self, x: float, z: float) -> bool:
        return (math.floor(x / CELL_M), math.floor(z / CELL_M)) in self._grid

    def at(self, x: float, z: float) -> list[tuple[float, str]]:
        """(height, id) of every deck surface at (x, z), one entry per surface (its highest), ordered by id."""
        found: dict[str, float] = {}
        for sid, xz, spec, (x0, z0, x1, z1) in self._grid.get((math.floor(x / CELL_M), math.floor(z / CELL_M)), ()):
            if x0 <= x <= x1 and z0 <= z <= z1 and _inside(x, z, xz):
                h = _height(spec, x, z)
                if sid not in found or h > found[sid]:
                    found[sid] = h
        return [(h, sid) for sid, h in sorted(found.items())]

    def floor(self, x: float, z: float, y: float, ground: float) -> tuple[float, str | None] | None:
        """The floor rule: the highest surface (decks, then the terrain at height `ground`) at or below y + STEP_UP; a deck
        wins a tie. None when every surface is higher."""
        lim = y + STEP_UP + HEIGHT_TOL
        best: tuple[float, str | None] | None = None
        for h, sid in self.at(x, z):
            if h <= lim and (best is None or h > best[0]):
                best = (h, sid)
        if ground <= lim and (best is None or ground > best[0]):
            best = (ground, None)
        return best

    def land(self, x: float, z: float, y: float, ground: float) -> tuple[float, str | None]:
        """Where something falling at height y lands: the highest surface at or below y (no step-up)."""
        best: tuple[float, str | None] = (ground, None)
        for h, sid in self.at(x, z):
            if h <= y + HEIGHT_TOL and h > best[0]:
                best = (h, sid)
        return best

    def step(self, y: float, x: float, z: float, ground: float) -> tuple[str, float, str | None]:
        """Classify a step by someone at height y onto (x, z): ('walk' | 'fall' | 'block', floor height, surface id)."""
        f = self.floor(x, z, y, ground)
        if f is None:
            return "block", ground, None
        return ("walk" if f[0] >= y - STEP_DOWN - HEIGHT_TOL else "fall"), f[0], f[1]

    def sight_blocked(self, x0: float, z0: float, y0: float, x1: float, z1: float, y1: float) -> bool:
        """Does a deck floor or underside cut the ray between two eyes? The ray height is interpolated linearly; at each
        sample a deck whose height lies in [lowest ray height - LOS_BELOW, highest ray height + LOS_THICK] over the sampled step blocks."""
        dist = math.hypot(x1 - x0, z1 - z0)
        n = max(1, math.ceil(dist / STEP_M))
        prev = y0
        for i in range(1, n + 1):
            t = i / n
            x, z, y = x0 + (x1 - x0) * t, z0 + (z1 - z0) * t, y0 + (y1 - y0) * t
            if self.near(x, z):
                lo, hi = min(prev, y) - LOS_BELOW, max(prev, y) + LOS_THICK
                if any(lo <= h <= hi for h, _ in self.at(x, z)):
                    return True
            prev = y
        return False
