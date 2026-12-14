"""Living world, phase 1 (LW-A1..A4, docs/PLAYTEST_2026-12-09.md): camps, elites, wildlife and the night layer.

`generate_sites` turns the map (zones, roads, pois, biome, slope and water rasters) into camp sites, once and
deterministically. `CampSystem` keeps the sites of one World: a camp is only made of mob entities while a player is near
(lazy activation), a cleared or engaged camp refills after its respawn delay, and the night layer swaps tiers and brings
night-only packs. All numbers live in shared/data/camps.json.
"""
import math
import random
from dataclasses import dataclass, field
from typing import Any

from .entities import Entity

CELL_M = 64.0  # hash cell of the camp index
ROAD_CELL_M = 8.0
RING = tuple((math.cos(i * math.pi / 4), math.sin(i * math.pi / 4)) for i in range(8))
SAFE_RING = tuple((math.cos(i * math.pi / 8), math.sin(i * math.pi / 8)) for i in range(16))
MAX_TRIES = 12  # random positions tried per pack member before it stands at the camp centre


@dataclass(frozen=True)
class Site:
    id: int
    x: float
    z: float
    template: str
    kind: str  # "camp" | "wildlife"
    tiers: tuple[str, ...]  # mob ids by rising level
    base: int  # index into tiers at day
    size: int
    elite_name: str  # "" = no elite in this camp
    respawn_s: float
    night_only: bool
    day_only: bool
    radius: float
    seed: int
    y: float | None = None  # floor height of a camp on a deck (tree platform); None = on the ground


class _Spots:
    """Everything a camp must keep away from, with distance queries on a coarse hash."""

    def __init__(self, terrain: Any, region: Any, pl: Any) -> None:
        self.t, self.pl = terrain, pl
        self._roads: dict[tuple[int, int], list[tuple[float, float, float]]] = {}
        for r in terrain.roads:
            half = r["width"] / 2
            for x, z, _ in r["samples"]:
                self._roads.setdefault((math.floor(x / ROAD_CELL_M), math.floor(z / ROAD_CELL_M)), []).append((x, z, half))
        self._pois = [(*p["pos"], p["radius"] + (pl["mob_spawn_buffer_m"] if p["type"] == "mob_spawn" else pl["poi_buffer_m"]))
                      for p in terrain.pois]
        self._pois += [(*sp["pos"], sp["radius"] + pl["mob_spawn_buffer_m"]) for sp in region.mob_spawns if not sp.get("parked")]
        self.min_x, self.min_z, self.max_x, self.max_z = region.min_x + 12, region.min_z + 12, region.max_x - 12, region.max_z - 12

    def road_gap(self, x: float, z: float) -> float:
        reach = math.ceil((self.pl["road_buffer_m"] + 4.0) / ROAD_CELL_M)
        cx, cz = math.floor(x / ROAD_CELL_M), math.floor(z / ROAD_CELL_M)
        best = math.inf
        for i in range(cx - reach, cx + reach + 1):
            for j in range(cz - reach, cz + reach + 1):
                for rx, rz, half in self._roads.get((i, j), ()):
                    best = min(best, math.hypot(x - rx, z - rz) - half)
        return best

    def ok(self, x: float, z: float) -> bool:
        """A pack may stand here: on dry, walkable, wild ground clear of roads, the city, pois and hand-placed spawns."""
        pl, t = self.pl, self.t
        if not (self.min_x <= x <= self.max_x and self.min_z <= z <= self.max_z):
            return False
        if t.biome_at(x, z) == "city" or self.road_gap(x, z) < pl["road_buffer_m"]:
            return False
        if any((x - px) ** 2 + (z - pz) ** 2 < r * r for px, pz, r in self._pois):
            return False
        zones = t.zones
        if zones is not None:
            sb = pl["safe_buffer_m"]
            if zones.safe_at(x, z) or any(zones.safe_at(x + dx * k, z + dz * k) for dx, dz in SAFE_RING for k in (sb / 3, sb * 2 / 3, sb)):
                return False
        wb, slope = pl["water_buffer_m"], pl["max_slope_deg"]
        if t.depth(x, z) > 0.05 or t.slope_deg(x, z) > slope:
            return False
        return not any(t.depth(x + dx * wb, z + dz * wb) > 0.05 or t.slope_deg(x + dx * 5, z + dz * 5) > slope for dx, dz in RING)


def _tier(cfg: Any, mobs: Any, tiers: tuple[str, ...], band: tuple[int, int], free: bool) -> int | None:
    """Index of the tier whose level fits the level band best; None when none is close enough."""
    mid = (band[0] + band[1]) / 2
    i = min(range(len(tiers)), key=lambda k: abs(mobs[tiers[k]]["level"] - mid))
    return i if free or abs(mobs[tiers[i]]["level"] - mid) <= cfg["level_tolerance"] else None


def _pick(rng: random.Random, cfg: Any, mobs: Any, spots: _Spots, x: float, z: float, kind: str, night_only: bool,
          ) -> tuple[str, int] | None:
    spot = spots.t.zones.at(x, z) if spots.t.zones is not None else None
    if spot is None or spot.level is None:
        return None
    biome = spots.t.biome_at(x, z)
    options: list[tuple[float, str, int]] = []
    for tid, t in cfg["templates"].items():
        if t["kind"] != kind or bool(t.get("night_only")) != night_only or t.get("parked") or t.get("fixed_only"):
            continue
        aw = max((t.get("area_weight", {}).get(a, 0) for a in spot.areas), default=0)
        if biome not in t["biomes"] and not aw:
            continue
        tier = _tier(cfg, mobs, tuple(t["tiers"]), spot.level, bool(t.get("level_free")))
        if tier is not None:
            options.append((t.get("weight", 1) * (aw or 1), tid, tier))
    if not options:
        return None
    _, tid, tier = rng.choices(options, [o[0] for o in options])[0]
    return tid, tier


def generate_sites(terrain: Any, region: Any, cfg: Any, mobs: Any) -> list[Site]:
    """All camp, night-pack and wildlife sites of a region, deterministic for a given map and camps.json."""
    pl = cfg["placement"]
    rng = random.Random(pl["seed"])
    spots = _Spots(terrain, region, pl)
    sites: list[Site] = []
    taken: dict[tuple[int, int], list[tuple[float, float]]] = {}

    def crowded(x: float, z: float, gap: float) -> bool:
        cx, cz = math.floor(x / CELL_M), math.floor(z / CELL_M)
        return any((x - ox) ** 2 + (z - oz) ** 2 < gap * gap for i in (cx - 1, cx, cx + 1) for j in (cz - 1, cz, cz + 1)
                   for ox, oz in taken.get((i, j), ()))

    def add(x: float, z: float, kind: str, night_only: bool) -> None:
        picked = _pick(rng, cfg, mobs, spots, x, z, kind, night_only)
        roll = rng.random()
        if picked is None:
            return
        tid, tier = picked
        t = cfg["templates"][tid]
        size = rng.randint(*t["size"])
        names = t.get("elite_names")
        elite = f"{rng.choice(names['first'])} {rng.choice(names['epithet'])}" \
            if names and roll < cfg["elite"]["chance"] else ""
        sites.append(Site(len(sites), x, z, tid, kind, tuple(t["tiers"]), tier, size, elite,
                          t.get("respawn_s", cfg["respawn_s"]), bool(t.get("night_only")), bool(t.get("day_only")),
                          3.0 + 0.8 * size, rng.getrandbits(32)))
        taken.setdefault((math.floor(x / CELL_M), math.floor(z / CELL_M)), []).append((x, z))

    cell, jit = pl["cell_m"], pl["jitter"]
    nx, nz = math.ceil((region.max_x - region.min_x) / cell), math.ceil((region.max_z - region.min_z) / cell)
    for i in range(nx):
        for j in range(nz):
            x = region.min_x + (i + 0.5 + rng.uniform(-jit, jit)) * cell
            z = region.min_z + (j + 0.5 + rng.uniform(-jit, jit)) * cell
            fill, extra = rng.random() < pl["fill_chance"], rng.random() < pl["night_extra_chance"]
            ex = region.min_x + (i + rng.random()) * cell
            ez = region.min_z + (j + rng.random()) * cell
            if fill and spots.ok(x, z):
                add(x, z, "camp", False)
            if extra and spots.ok(ex, ez) and not crowded(ex, ez, cell * (1 - 2 * jit) * 0.8):
                add(ex, ez, "camp", True)
    wc = pl["wildlife_cell_m"]
    for i in range(math.ceil((region.max_x - region.min_x) / wc)):
        for j in range(math.ceil((region.max_z - region.min_z) / wc)):
            x, z = region.min_x + (i + rng.random()) * wc, region.min_z + (j + rng.random()) * wc
            if rng.random() < pl["wildlife_fill_chance"] and spots.ok(x, z) and not crowded(x, z, 16.0):
                add(x, z, "wildlife", False)
    return sites


def fixed_sites(region: Any, cfg: Any) -> list[Site]:
    """The hand-placed camps of a region (`camps` in the region file: site, template, mob, size, elite, optional y and
    respawn_s). The elite's name is drawn deterministically from the template's names."""
    sites = []
    for i, c in enumerate(region.camps):
        t = cfg["templates"][c["template"]]
        tiers = tuple(t["tiers"])
        rng = random.Random(f"{region.id}|{c['site']}")
        names = t["elite_names"]
        elite = f"{rng.choice(names['first'])} {rng.choice(names['epithet'])}" if c.get("elite") else ""
        sites.append(Site(i, *c["pos"], c["template"], "camp", tiers, tiers.index(c["mob"]), c["size"], elite,
                          c.get("respawn_s", t.get("respawn_s", cfg["respawn_s"])), False, False,
                          3.0 + 0.8 * c["size"], rng.getrandbits(32), c.get("y")))
    return sites


def sites_for(world: Any, cfg: Any) -> list[Site]:
    """The sites of the world's region: its hand-placed camps, else generated once per terrain and camps.json."""
    if world.region.camps:
        return fixed_sites(world.region, cfg)
    t = world.region.terrain
    key = f"{world.region.id}|{cfg['placement']!r}|{cfg['templates']!r}|{cfg['elite']['chance']}|{cfg['level_tolerance']}"
    cache = t.__dict__.setdefault("_camp_sites", {})
    if key not in cache:
        cache[key] = generate_sites(t, world.region, cfg, world.data.mobs)
    return cache[key]


@dataclass(eq=False)
class Camp:
    site: Site
    members: list[Entity] = field(default_factory=list)
    active: bool = False
    ready_tick: int = 0
    seen: int = 0
    near2: float = math.inf  # squared distance to the nearest player at the last check
    night: bool = False  # the layer the members were spawned for
    stale_since: int = -1
    spawns: int = 0
    kills: int = 0


class CampSystem:
    """The camps of one World: lazy activation by player distance, respawn, elites, wildlife and the night layer."""

    def __init__(self, world: Any, cfg: Any, sites: list[Site]) -> None:
        self.w, self.cfg = world, cfg
        self.camps = [Camp(s) for s in sites]
        self.active: dict[int, Camp] = {}
        self.cells: dict[tuple[int, int], list[Camp]] = {}
        for c in self.camps:
            self.cells.setdefault((math.floor(c.site.x / CELL_M), math.floor(c.site.z / CELL_M)), []).append(c)
        self.phase_fn: Any = None  # tests: replaces the realm's clock
        self._check = 0

    @classmethod
    def create(cls, world: Any) -> "CampSystem | None":
        cfg = world.data.camps
        if not cfg or world.region.terrain is None:
            return None
        if not world.region.camps and (world.region.id not in cfg["regions"] or world.region.terrain.biome is None):
            return None
        return cls(world, cfg, sites_for(world, cfg))

    def is_night(self) -> bool:
        if self.phase_fn is not None:
            return self.phase_fn() == "night"
        return self.w.realm is not None and self.w.realm.env.phase(region_id=self.w.region.id) == "night"

    def _ticks(self, seconds: float) -> int:
        return round(seconds * self.w.tick_rate)

    def _allowed(self, c: Camp, night: bool) -> bool:
        return not (c.site.night_only and not night) and not (c.site.day_only and night)

    def _fights(self, c: Camp, tick: int) -> bool:
        recent = self._ticks(self.cfg["activation"]["in_combat_s"])
        return any(m.state != "dead" and (m.threat or tick - m.combat_tick < recent) for m in c.members)

    def tick(self, tick: int) -> None:
        ac = self.cfg["activation"]
        if tick % ac["check_ticks"]:
            return
        self._check += 1
        night = self.is_night()
        act2, deact = ac["activate_m"] ** 2, ac["deactivate_m"]
        reach = math.ceil(deact / CELL_M)
        for p in self.w.players.values():
            cx, cz = math.floor(p.x / CELL_M), math.floor(p.z / CELL_M)
            for i in range(cx - reach, cx + reach + 1):
                for j in range(cz - reach, cz + reach + 1):
                    for c in self.cells.get((i, j), ()):
                        d2 = (c.site.x - p.x) ** 2 + (c.site.z - p.z) ** 2
                        if d2 > deact * deact:
                            continue
                        c.near2 = d2 if c.seen != self._check else min(c.near2, d2)
                        c.seen = self._check
                        if d2 <= act2 and not c.active and tick >= c.ready_tick and self._allowed(c, night):
                            self._spawn(c, night, tick)
        for c in list(self.active.values()):
            if c.seen != self._check:
                if not self._fights(c, tick):
                    self._despawn(c, tick)
                continue
            if self._allowed(c, night) and c.night == (c.site.kind == "camp" and night):
                c.stale_since = -1
                continue
            if c.stale_since < 0:
                c.stale_since = tick
            unseen = c.near2 > (self.w.aoi + 5) ** 2
            if not self._fights(c, tick) and (unseen or tick - c.stale_since >= self._ticks(ac["dawn_grace_s"])):
                self._despawn(c, tick)

    def _spawn(self, c: Camp, night: bool, tick: int) -> None:
        s, cfg = c.site, self.cfg
        rng = random.Random(s.seed * 1_000_003 + c.spawns)
        c.spawns += 1
        layer = s.kind == "camp" and night
        c.night, c.stale_since, c.kills = layer, -1, 0
        tier = min(s.base + (cfg["night"]["tier_bonus"] if layer else 0), len(s.tiers) - 1)
        for i in range(s.size):
            proto = s.tiers[tier - 1 if tier > 0 and i > 0 and rng.random() < 0.3 else tier]
            c.members.append(self._make(c, proto, rng, layer, bool(s.elite_name) and i == 0))
        c.active = True
        self.active[s.id] = c

    def _make(self, c: Camp, proto: str, rng: random.Random, night: bool, elite: bool) -> Entity:
        w, s, cfg = self.w, c.site, self.cfg
        d = w.data.mobs[proto]
        x, z = s.x, s.z
        for _ in range(MAX_TRIES):
            a, r = rng.uniform(0, math.tau), s.radius * math.sqrt(rng.random())
            px, pz = s.x + math.cos(a) * r, s.z + math.sin(a) * r
            on_deck = s.y is not None and w.region.stand(px, pz, s.y)[0] is not None and not w.region.blocked(px, pz, 0.5, s.y)
            if on_deck or (s.y is None and w._standable(px, pz)):
                x, z = px, pz
                break
        hp_mult = dmg_mult = 1.0
        if night:
            hp_mult, dmg_mult = cfg["night"]["hp_mult"], cfg["night"]["dmg_mult"]
        if elite:
            el = cfg["elite"]
            hp_mult, dmg_mult = hp_mult * el["hp_mult"], dmg_mult * el["dmg_mult"]
        hp = round(d["hp"] * hp_mult)
        m = Entity(w._new_id(), "mob", proto, x, z, rng.uniform(-math.pi, math.pi), hp, hp, level=d["level"],
                   atk=d["attack"] * dmg_mult, defense=d["defense"], spawn={"pos": (s.x, s.z), "radius": s.radius},
                   home=(x, z), body_r=w.data.balance["body"]["mob_radius_m"] * d.get("scale", 1), camp=c, night=night)
        if s.y is not None:
            m.deck, m.fy = w.region.stand(x, z, s.y)
            m.home_fy = m.fy if m.deck is not None else None
        m.wait_until = w.tick_no + round(rng.uniform(0, 16) * w.tick_rate)  # a fresh camp does not start moving all at once
        if elite:
            m.elite, m.name = True, s.elite_name
            m.xp_mult, m.loot_mult = cfg["elite"]["xp_mult"], cfg["elite"]["loot_mult"]
        w._add(m)
        w.mobs.append(m)
        return m

    def _despawn(self, c: Camp, tick: int) -> None:
        """Take the camp out of the simulation. One that was fought in refills only after its respawn delay, so
        walking away does not reset it."""
        for m in c.members:
            c.kills += m.state == "dead"
            self.w.remove_mob(m)
        c.members.clear()
        c.active = False
        self.active.pop(c.site.id, None)
        if c.kills:
            c.ready_tick = tick + self._ticks(c.site.respawn_s)

    def reap(self, m: Entity) -> None:
        """A dead member's body is gone; the last one gone starts the camp's respawn delay."""
        c = m.camp
        self.w.remove_mob(m)
        c.members.remove(m)
        c.kills += 1
        if not c.members:
            c.active = False
            self.active.pop(c.site.id, None)
            c.ready_tick = self.w.tick_no + self._ticks(c.site.respawn_s)
