"""Regions whose positions are named map sites (S-062b): `requires_world` regions, like the giant-forest island.

The region, NPC and dungeon-entrance JSON name a site (`"site": "<poi id>"`, optional `"offset": [dx, dz]`) instead of
copying coordinates. `resolve_sites` turns them into positions from the map's `shared/world/<terrain>/features.json` POIs
before the data is validated, so a site that shifts on the map moves its content with it. A region whose map does not exist
yet is skipped with a warning, together with the NPCs, the dungeon and the instance template that belong to it. A map that
exists but lacks a site, or has no deck floor where a camp stands on a deck, is a load error. `finish_sites` runs once the
terrains are loaded: deck floor heights (`"deck": true` items get `y`) and the zone checks.
"""
import json
import logging
from pathlib import Path
from typing import Any

from . import DataError

log = logging.getLogger(__name__)

DECK_TOLERANCE_M = 6.0  # a deck floor this far from the layout's `deck_height_m` above the ground is not the one meant
LEVEL_SLACK = 1  # a camp's mob level may exceed its zone's level band by this much


def terrain_folder(root: Path, name: str) -> Path | None:
    """Terrain folder next to the data folder (shared/world), else the repo's own copy."""
    return next((p for p in (root.parent / "world" / name, Path(__file__).resolve().parents[4] / "shared" / "world" / name)
                 if p.is_dir()), None)


def _read_pois(folder: Path | None) -> dict[str, tuple[float, float]] | None:
    if folder is None or not (folder / "features.json").is_file():
        return None
    try:
        feats = json.loads((folder / "features.json").read_text(encoding="utf-8"))
        return {p["id"]: (float(p["pos"][0]), float(p["pos"][1])) for p in feats.get("pois", ()) if "id" in p}
    except (OSError, ValueError, KeyError, TypeError, IndexError) as e:
        raise DataError(f"{folder / 'features.json'}: unreadable pois ({e})") from None


class _Sites:
    def __init__(self, rid: str, pois: dict[str, tuple[float, float]]) -> None:
        self.rid, self.pois, self.missing = rid, pois, set()

    def xz(self, ref: Any, what: str, key: str = "offset") -> list[float]:
        if not isinstance(ref, dict) or not isinstance(ref.get("site"), str):
            raise DataError(f"regions: {self.rid}: {what} needs a 'site' id")
        off = ref.get(key, (0, 0))
        if not (isinstance(off, (list, tuple)) and len(off) == 2 and all(isinstance(v, (int, float)) for v in off)):
            raise DataError(f"regions: {self.rid}: {what}: '{key}' must be [dx, dz]")
        p = self.pois.get(ref["site"])
        if p is None:
            self.missing.add(ref["site"])
            return [0.0, 0.0]
        return [round(p[0] + off[0], 2), round(p[1] + off[1], 2)]


def _drop(rid: str, regions: dict[str, Any], npcs: dict[str, Any], dungeons: dict[str, Any]) -> None:
    del regions[rid]
    for nid in [n for n, v in npcs.items() if v.get("region") == rid]:
        del npcs[nid]
    for did in [d for d, v in dungeons.items() if v.get("entrance", {}).get("region") == rid]:
        regions.pop(dungeons.pop(did).get("region"), None)


def resolve_sites(root: Path, regions: dict[str, Any], npcs: dict[str, Any], dungeons: dict[str, Any]) -> set[str]:
    """Resolve the site references of every `requires_world` region in place; drop the regions that have no map yet
    (their ids are returned: other files, like weather.json, may list them too)."""
    skipped: set[str] = set()
    for rid in [r for r, v in regions.items() if v.get("requires_world")]:
        reg = regions[rid]
        name = reg.get("terrain")
        if not isinstance(name, str):
            raise DataError(f"regions: {rid}: 'requires_world' needs a 'terrain'")
        pois = _read_pois(terrain_folder(root, name))
        if pois is None:
            log.warning("region '%s' skipped: its map shared/world/%s/features.json does not exist yet", rid, name)
            _drop(rid, regions, npcs, dungeons)
            skipped.add(rid)
            continue
        s = _Sites(rid, pois)
        for key in ("spawn", "respawn"):
            reg[key] = s.xz(reg.get(key), f"'{key}'")
        for key in ("waypoints", "mob_spawns", "camps"):
            for i, it in enumerate(reg.get(key, ())):
                if "site" in it:
                    it["pos"] = s.xz(it, f"{key}[{i}]")
        for nid, n in npcs.items():
            if n.get("region") == rid and "site" in n:
                n["pos"] = s.xz(n, f"npc '{nid}'")
        for did, d in dungeons.items():
            ent = d.get("entrance", {})
            if ent.get("region") == rid and "site" in ent:
                ent["pos"] = s.xz(ent, f"dungeon '{did}' entrance")
                ent["arrive"] = s.xz({"site": ent["site"], "offset": [a + b for a, b in zip(
                    ent.get("offset", (0, 0)), ent.get("arrive_offset", (0, 0)))]}, f"dungeon '{did}' arrive")
        if s.missing:
            raise DataError(f"regions: {rid}: sites missing from shared/world/{name}/features.json pois: {sorted(s.missing)}")
    return skipped


def deck_y(terrain: Any, x: float, z: float, height_m: float | None, what: str) -> float:
    """Floor height of the deck at (x, z): the one whose height above the ground is nearest `height_m` (it must be within
    DECK_TOLERANCE_M), or the highest deck floor when no height is given."""
    ground = terrain.height(x, z)
    floors = sorted(h for h, _ in terrain.decks.at(x, z)) if terrain.decks is not None else []
    if not floors:
        raise DataError(f"{what}: no deck floor at ({x}, {z}) in decks.json")
    if height_m is None:
        return round(floors[-1], 3)
    best = min(floors, key=lambda h: abs(h - ground - height_m))
    if abs(best - ground - height_m) > DECK_TOLERANCE_M:
        raise DataError(f"{what}: nearest deck floor at ({x}, {z}) is {best - ground:.1f} m above the ground, "
                        f"expected about {height_m} m")
    return round(best, 3)


def finish_sites(regions: dict[str, Any], terrains: dict[str, Any], mobs: dict[str, Any]) -> None:
    """After the terrains are loaded: deck heights and zone consistency of the `requires_world` regions."""
    for rid, reg in regions.items():
        if not reg.get("requires_world"):
            continue
        t = terrains[reg["terrain"]]
        for key in ("spawn", "respawn"):
            if not t.zones.safe_at(*reg[key]):
                raise DataError(f"regions: {rid}: '{key}' {reg[key]} is not inside a safe zone of the map")
        for key in ("camps", "mob_spawns"):
            for i, it in enumerate(reg.get(key, ())):
                what = f"regions: {rid}: {key}[{i}] ({it.get('site', it['pos'])})"
                x, z = it["pos"]
                if it.get("deck"):
                    it["y"] = deck_y(t, x, z, it.get("deck_height_m"), what)
                lv = mobs[it["mob"]]["level"]
                if "wildlife" in mobs[it["mob"]]:
                    continue
                band = t.zones.at(x, z).level
                if band is None:
                    raise DataError(f"{what}: no level zone at ({x}, {z})")
                if not band[0] - LEVEL_SLACK <= lv <= band[1] + LEVEL_SLACK:
                    raise DataError(f"{what}: mob '{it['mob']}' (level {lv}) does not fit the level band {list(band)}")
