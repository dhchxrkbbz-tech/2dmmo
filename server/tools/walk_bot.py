"""Tick-level walking bot for forest_isle: a real World ticks while one player follows the road / trail polylines of the
map's features.json from player_spawn to a site (routes: Dijkstra over the polylines, joined where they touch).

    python server/tools/walk_bot.py [site ...]     # default: every outpost, camp, the boss site and crypt_entrance
"""
import heapq
from collections import deque
import json
import math
import random
import sys
from pathlib import Path

from haelion_server.data import load_game_data
from haelion_server.world.realm import Realm

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "shared" / "data"
MAP = ROOT / "shared" / "world" / "forest_isle"
JOIN_M = 6.0
LOOKAHEAD_M = 1.2
ARRIVE_M = 3.0


class Quiet:
    player = None
    account_id = None

    def send_nowait(self, t, d, rid=None):
        pass


def features() -> dict:
    return json.loads((MAP / "features.json").read_text(encoding="utf-8"))


SITE_JOIN_M = 40.0


def _along(pts: list[tuple[float, float]], f: float) -> tuple[float, float]:
    """The point at fraction f of the polyline's length."""
    ls = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    t = f * sum(ls)
    for (a, b), l in zip(zip(pts, pts[1:]), ls):
        if t <= l or (a, b) == (pts[-2], pts[-1]):
            u = min(t / l, 1.0) if l else 0.0
            return a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u
        t -= l
    return pts[-1]


def _deck_axes(feat_dir: Path) -> list[list[tuple[float, float]]]:
    return [[(p[0], p[2]) for p in sf["pts"]] for sf in json.loads((feat_dir / "decks.json").read_text(encoding="utf-8"))["surfaces"]
            if sf["kind"] == "strip"]


def graph(feat: dict, start: tuple[float, float]):
    """Nodes = road samples (x, z); edges along each polyline and between samples of different polylines within JOIN_M;
    the start joins the nearest sample. Returns (nodes, adjacency)."""
    nodes, adj = [], []
    first = {}
    for rd in feat["roads"]:
        base = len(nodes)
        first[rd["id"]] = base
        for i, s in enumerate(rd["samples"]):
            nodes.append((s[0], s[1]))
            adj.append([])
            if i:
                a, b = base + i - 1, base + i
                d = math.dist(nodes[a], nodes[b])
                adj[a].append((b, d))
                adj[b].append((a, d))
    axes = _deck_axes(MAP)  # inside a span the road follows the deck's own (curved) axis, as a player walking the root does
    for rd in feat["roads"]:
        for ia, ib in rd["spans"]:
            a, b = nodes[first[rd["id"]] + ia], nodes[first[rd["id"]] + ib]
            for ax in axes:
                for pts in (ax, ax[::-1]):
                    if math.dist(pts[0], a) < 8.0 and math.dist(pts[-1], b) < 8.0:
                        for k in range(ia, ib + 1):
                            nodes[first[rd["id"]] + k] = _along(pts, (k - ia) / (ib - ia))
    cell = {}
    for i, n in enumerate(nodes):
        cell.setdefault((int(n[0] // JOIN_M), int(n[1] // JOIN_M)), []).append(i)
    owner = [None] * len(nodes)
    for rd in feat["roads"]:
        for i in range(len(rd["samples"])):
            owner[first[rd["id"]] + i] = rd["id"]
    for i, n in enumerate(nodes):
        cx, cz = int(n[0] // JOIN_M), int(n[1] // JOIN_M)
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                for j in cell.get((cx + a, cz + b), ()):
                    if j > i and owner[j] != owner[i] and math.dist(n, nodes[j]) <= JOIN_M:
                        d = math.dist(n, nodes[j])
                        adj[i].append((j, d))
                        adj[j].append((i, d))
    ends = [first[rd["id"]] + k for rd in feat["roads"] for k in (0, len(rd["samples"]) - 1)]
    for pos in sites(feat).values():  # a site joins the road / trail ends within SITE_JOIN_M: trails meet across a camp clearing
        k = len(nodes)
        nodes.append(pos)
        adj.append([])
        for j in ends:
            d = math.dist(pos, nodes[j])
            if d <= SITE_JOIN_M:
                adj[k].append((j, d))
                adj[j].append((k, d))
    s = min(range(len(nodes)), key=lambda i: math.dist(start, nodes[i]))
    return nodes, adj, s


def route(nodes, adj, s: int, goal: tuple[float, float]) -> list[tuple[float, float]]:
    g = min(range(len(nodes)), key=lambda i: math.dist(goal, nodes[i]))  # the site's own node (distance 0)
    dist, prev, heap = {s: 0.0}, {}, [(0.0, s)]
    while heap:
        d, u = heapq.heappop(heap)
        if u == g:
            break
        if d > dist[u]:
            continue
        for v, w in adj[u]:
            if d + w < dist.get(v, 1e18):
                dist[v], prev[v] = d + w, u
                heapq.heappush(heap, (d + w, v))
    if g not in dist:
        raise ValueError(f"no road route to {goal}")
    path = [g]
    while path[-1] != s:
        path.append(prev[path[-1]])
    return [nodes[i] for i in reversed(path)]


def world_with_player(seed: int = 1, level: int = 10):
    data = load_game_data(DATA_DIR)
    realm = Realm(data, rng=random.Random(seed))
    world = realm.worlds["forest_isle"]
    char = {"id": 1, "name": "Walker", "class": "warrior", "level": level, "entered": True, "region": "forest_isle",
            "pos_x": world.region.spawn[0], "pos_z": world.region.spawn[1], "yaw": 0.0, "hp": 1}
    p, _ = realm.enter(Quiet(), char)
    p.hp = p.hp_max = 10 ** 6
    p.refresh_sig()
    return realm, world, p


def walk(realm, world, p, path, tick0: int = 1, max_ticks: int = 12000, on_tick=None) -> dict:
    """Follow `path` (points) until within ARRIVE_M of its end. Returns ticks, distance walked, fall events, the longest
    stretch without progress (ticks) and the final distance to the goal."""
    tick, i, walked, still, worst_still = tick0, 0, 0.0, 0, 0
    falls = []
    goal = path[-1]
    px, pz = p.x, p.z
    seq = 0
    while tick < tick0 + max_ticks:
        while i < len(path) - 1 and math.dist((p.x, p.z), path[i]) < LOOKAHEAD_M:
            i += 1
        tx, tz = path[i]
        dx, dz = tx - p.x, tz - p.z
        d = math.hypot(dx, dz) or 1.0
        seq += 1
        p.window_count = 0  # the flood guard counts wall-clock seconds; the bot runs faster than real time
        world.queue_input(p, seq, (dx / d, dz / d), math.atan2(dx, dz))
        realm.tick(tick)
        tick += 1
        if on_tick is not None:
            on_tick(tick, i)
        moved = math.hypot(p.x - px, p.z - pz)
        walked += moved
        still = still + 1 if moved < 0.02 else 0
        worst_still = max(worst_still, still)
        px, pz = p.x, p.z
        if p.fall is not None or p.state == "fall":
            falls.append((tick, round(p.x, 1), round(p.z, 1)))
        if math.dist((p.x, p.z), goal) <= ARRIVE_M and i >= len(path) - 1:
            break
    return {"ticks": tick - tick0, "walked_m": walked, "falls": falls, "worst_still_ticks": worst_still,
            "left_m": math.dist((p.x, p.z), goal), "tick": tick}


def sites(feat: dict) -> dict[str, tuple[float, float]]:
    ids = {p["id"]: tuple(p["pos"]) for p in feat["pois"]}
    want = [i for i in ids if i.startswith("outpost_")] + [
        c for c in ("goblin_hollow", "bone_mound", "goblin_logworks", "raider_ford", "cutthroat_ledge", "bandit_treecamp",
                    "brute_stumps", "cultist_grove", "cultist_treecamp", "hollow_giant", "crypt_entrance",
                    "cave_goblin", "cave_crystal_1", "cave_crystal_2")]
    return {i: ids[i] for i in want if i in ids}


def deck_route(world, start: tuple[float, float], targets: set[str], cell: float = 0.75, reach: float = 95.0):
    """Breadth-first search over (grid cell, surface) states with the server's own step rules (DeckMap.step, colliders, ground
    slope): the waypoints from `start` on the ground to the first cell standing on one of the deck surface ids `targets`
    (ramps, arcs, plaza, hall pad...). Raises ValueError when none is reachable within `reach` metres."""
    reg = world.region
    terrain, ds = reg.terrain, reg.decks
    cx, cz = start
    first = (0, 0, None)
    seen = {first: terrain.height(cx, cz)}
    prev: dict = {}
    q = deque([first])
    while q:
        st = q.popleft()
        i, j, sid = st
        if sid in targets:
            out = [st]
            while out[-1] in prev:
                out.append(prev[out[-1]])
            return [(cx + a * cell, cz + b * cell) for a, b, _ in reversed(out)]
        y, x, z = seen[st], cx + i * cell, cz + j * cell
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                nx, nz = x + di * cell, z + dj * cell
                if (di or dj) and math.hypot(nx - cx, nz - cz) <= reach:
                    kind, h, nsid = ds.step(y, nx, nz, terrain.height(nx, nz))
                    n = (i + di, j + dj, nsid)
                    if kind != "walk" or n in seen or reg.blocked(nx, nz, 0.4, h):
                        continue
                    if sid is None and nsid is None and not terrain.can_step(x, z, nx, nz, False):
                        continue
                    seen[n], prev[n] = h, st
                    q.append(n)
    raise ValueError(f"no deck route to {sorted(targets)[:3]}")


def main(argv: list[str]) -> None:
    feat = features()
    realm, world, p = world_with_player()
    start = (p.x, p.z)
    nodes, adj, s = graph(feat, start)
    for sid, pos in sites(feat).items():
        if argv and sid not in argv:
            continue
        realm2, world2, p2 = world_with_player()
        path = [start] + route(nodes, adj, s, pos)
        r = walk(realm2, world2, p2, path)
        print(sid, {k: (round(v, 1) if isinstance(v, float) else v) for k, v in r.items() if k != "falls"}, "falls", r["falls"][:3])


if __name__ == "__main__":
    main(sys.argv[1:])
