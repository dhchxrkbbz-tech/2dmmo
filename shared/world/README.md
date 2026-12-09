# shared/world – generated world data

One folder per map: `sample/` (200 x 200 m test area) and `haelion/` (the 1536 x 1536 m world, W-007a). Produced by `python tools/worldgen/build.py <map>` from `layout.json` (hand-authored control file). Outputs are deterministic per seed. The client terrain/water code and the server read the same files.

## Conventions
- Ground plane is X-Z, metres, Y up. `yaw` 0 = model front faces +z; forward = (sin yaw, cos yaw). Local +x axis of a model after yaw = (cos yaw, -sin yaw).
- Image row = z, column = x. Pixel centre sampling: `x = (col + 0.5) * resolution_m`, `z = (row + 0.5) * resolution_m`. Origin (0,0) is the top-left corner. All PNG rasters have the same size (`width_px` x `height_px` in `meta.json`), except `splat.png` / `splat2.png`: they are `splat_scale` (layout key, default 1; sample 4) times larger (`splat_width_px` x `splat_height_px`, sample 1600 x 1600 = 0.125 m/px) and are sampled with the same normalised UV 0..1 over `size_m`.
- All encodings are repeated in `meta.json`; read the numbers from there, do not hard-code them.

## Files
| File | Format | Meaning |
|---|---|---|
| `meta.json` | json | (also `object_count`, `object_chunk_m`, `object_stats`, `timing_s`, `binary_encoding`) size_m, resolution_m (sample 0.5), width_px/height_px, height_min/height_max, water_depth_max, water_levels, biomes list, seed, generator_version, sha256 of all files |
| `height.png` | 16-bit gray | `y = height_min + v / 65535 * (height_max - height_min)` |
| `slope.png` | 8-bit gray | slope in degrees x 2 (v / 2 = degrees). Walkable <= 40 deg (D-41) |
| `water.png` | 16-bit gray | water **depth** in metres: `v / 65535 * water_depth_max`; 0 = dry. Water surface y = terrain y + depth. Shallow (< ~1.0 m) is wadeable, deeper is swim |
| `water.json` | json | `rivers`: id, depth, points `[x, z, surface_y, width]` (ordered downstream; surface decreases monotonically); `lakes`: id, polygon, level, depth; `fords`: id, river, pos, length, depth, surface; `bridges`: id, prop, `pos` (span centre; for `bridge_stone_large` also `base_y` = pivot y = ground at the model ends, `flat_m`, `ramp_m`, deck +2 m), `y` = `deck_y` (deck height), `yaw`, `scale`, `a` / `b` (abutment points `[x, z]`, bank to bank along the road, ~1.5 m of land on each side of the wet run), `width`. The deck rests on the higher bank (`deck_y` = max(bank heights, water + 0.6 m) + 0.15) and the road ramps up to it within its max grade; walkers on the deck are the points within `width / 2` of the segment a-b. |
| `height.r16`, `water.r16` | raw | little-endian uint16, row-major (row = z), `width_px` x `height_px`; the same values as `height.png` / `water.png` (same encodings). No header; load with a straight byte copy. `meta.height_sha256` = sha256 of `height.r16` |
| `slope.r8`, `grass.r8` | raw | uint8, row-major, same values as `slope.png` / `grass.png` |
| `objects_chunks.json` | json | spatial index of `objects.json`: `{"chunk_m":64,"cols","rows","chunks":{"cx,cz":[object indices]}}`; chunk = `floor(x / 64), floor(z / 64)` (edge objects clamp to the last chunk). Lets the client stream props per chunk without scanning the whole list |
| `splat.png` | RGBA 8-bit | terrain layer weights R = grass, G = dirt, B = rock/cliff, A = path/road/paved pad |
| `splat2.png` | RGBA 8-bit | R = sand/river bank, G = snow (only above layout `snow_height`), B = unused (0), A = 255. The six weights (splat RGBA + splat2 R,G) sum to 255 per pixel |
| `grass.png` | 8-bit gray | instanced-grass density 0..255 (already zero on water, steep slopes, roads, paved pads; thinner in forest) |
| `biome.png` | 8-bit gray | index into `meta.biomes` (meadow, forest, hills, city) |
| `objects.json` | json | placed props, see below |
| `features.json` | json | `zones` (safe/pvp/level), `pois` (spawn, mob_spawn, dungeon_portal, poi), `pads` (flattened building pads with final height), `walk_bounds` (haelion: closed polygon `[[x, z], ...]`, ~120 vertices, the coast + 25 m, movement outside is forbidden; see `tools/worldgen/island.py`), `roads` (centreline samples `[x, z, y]` at `step_m`, width, max_grade, `spans` = bridge/ford sample ranges) |
| `layout.json` | json | the input; the only hand-edited file |
| `preview.png` | png | shaded-relief preview (not used by the game) |

## objects.json
`{"version":1,"count":N,"objects":[...]}`; each object:
`id` (prop id -> `client/assets/generated/props/prop_<id>.glb`), `kind` (tree / rock / bush / decor / building), `pos [x, z]`, `y` (ground height at pos, or deck height for bridges), `yaw` (radians), `scale` (number, or `[sx, sy, sz]` for stretched wall/bridge pieces), `src` (`proc` = density rules, `layout` = explicit structure/bridge/ford stones, `cliff` = cliff_wall pieces on slopes >= 45 deg, front facing downhill), `collision`.

`collision` is `null` (no body: flowers, ferns, mushrooms), one shape, or a list of shapes:
- `{"shape":"circle","r":m,"solid":true}`; bushes are `"solid":false` with `"slow":0.6` (movement factor, D-44).
- `{"shape":"box","size":[w,d],"offset":[ox,oz],"solid":true}`: size and offset in the object's local axes (before yaw), world metres (scale already applied). Gate collision is two pillar boxes so the passage stays open; bridge collision is two railing boxes; sizes are estimated from model bounding boxes and may need a tweak.

Model orientation notes: `city_wall`, `bridge_*` have their long axis on local X (yaw = atan2(-dz, dx) of the run direction, already applied); `city_gate` passage runs along local z, width along x. Bridge `scale` stretches the model to the span: `[(|ab| + 1) / model_len, 1, width / 2.5]` with model_len 4.93 (`bridge_stone`) or 4.6 (`bridge_wood`). Walls: `city_wall` pieces run from tower edge to tower edge (tower radius = collision r 2.6), tiled to the exact length (`scale[0]` = piece length / 4 m, ends meet within 0.01 m); every wall node has a `tower_round`, and both sides of a gate do.

## Binary and chunk files
`height.r16`, `water.r16` (uint16 LE) and `slope.r8`, `grass.r8` (uint8) are raw row-major copies of the PNG data: no header, `width_px * height_px` samples, same encodings (`meta.json`: `binary_encoding`, sha256 per file; `height_sha256` is the hash of `height.r16`). Load these in the game, the PNGs are for tools and previews. `objects_chunks.json` indexes `objects.json` by 64 m chunk (`"cx,cz": [object indices]`, `cx = floor(x / 64)`) so the client can build props per chunk. `meta.object_stats` lists the object count per id and the busiest chunk.

## haelion (W-007a)
1536 x 1536 m, 1.0 m/px (`height.r16` 1536², 4.7 MB), splat 3072² (0.5 m/px, `splat_scale` 2). x east, z south. Authored by `tools/worldgen/design_haelion.py` -> `layout.json`.
- South centre: river valley, irregular field parcels (crop tiles, fallow, pasture with fences/hedges) and the hill-town capital: an organic wall loop (~700 m, `gate_lower` at north, south and the bridge gate at the east), lower town + market plaza `(748,1335)` (= `player_spawn`) near the river quay (river x ~ 852) with `great_bridge` (`bridge_stone_large`), upper town on a natural hill (centre `(612,1330)`): terraces `upper_terrace` (natural slope) and three nested polygon terraces in 3 m steps (`keep_terrace`, `high_terrace`, `keep_yard`) with `retaining_wall_*` pieces, stair pieces and radial ramp roads (`ramp_t1..t4`, ring links `link_t1..t3`), keep on the top.
- North of it the wooded hill country (Greenvale content: all `mob_spawn` POIs of `greenvale.json` mapped with `x = 700 + 3 gx`, `z = 900 + 3 gz`; ruins + crypt portal at `(598,768)`), the main river (`main`, from `mirror_lake` through the hills to the city and out east) with tributaries `west_brook`, `east_brook`, `south_creek`, fords (`ford_main`) and bridges (`great_bridge`, `creek_bridge`).
- North: mountains (snow above `snow_height` 118 m), `mirror_lake` (level 100), serpentine passes `north_pass` (to the lake and `sunken_bastion` portal) and `sanctum_road` (to the `ashen_sanctum` portal), waterfall on the lake outflow.
- North-east corner: Ember Wastes (biome `volcanic`, pvp zone polygon along a rim; the only walkable entry is the pass at `(1330,528)` with `ember_gate`; safe arrival circle at `(1330,484)`; the 8 `mob_spawn` groups of `ember_wastes.json` mapped with `x = 1330 + 3.2 rx`, `z = 300 - 3.4 rz`).
- `features.json` zones: `safe` (polygon `haelion`, circle `wastes_arrival`), `pvp` (`ember_wastes`), `level` bands `range [lo, hi]` (polygons; the last matching zone wins where they overlap), named `area` zones (`id`): `haelion_city`, `haelion_upper_town`, `haelion_quay`, `old_ruins`, `eastern_watch`, `greenvale_crossroads`, `mirror_lake`, `grey_peaks`, `greenvale`, `haelion_fields`, `ember_wastes`. Zone shapes: `polygon` (`points`), `circle` (`center`, `radius`), `rect`.
- POI types: `spawn`, `respawn`, `waypoint`, `poi`, `npc` (`npc` = id in `npcs.json`), `mob_spawn` (`mob`, `count`, `spawn_radius`; `radius` = cleared forest radius), `dungeon_portal` (`dungeon`), `reserved` (flat pads kept free for future content).
- `needs_assets.json`: props used but not in `client/assets/generated/props/` yet (`assets`: description, collision `footprint`, `size_m`, `count`) and `kit_promised` (ids the client kits will deliver; collision footprints used here are assumptions to be confirmed).

## Use by the server (W-007c)
`haelion` is the only world region (`shared/data/regions/haelion.json`, `terrain: "haelion"`): the server reads `zones` for the rules (`safe` = no combat, `pvp` = players may fight outside safe spots, `level` bands, named `area` zones for the `zone` event, `explore` / `pvp_kill` quests and the weather zones of `shared/data/weather.json`; the smallest area around a spot wins) and copies POIs into data: waypoints (`waypoint`), NPC positions (`npc`), dungeon portals (`dungeon_portal`), mob groups (`mob_spawn`; a few moved up to 10 m so that the whole spawn disc is walkable). `tests/test_zones.py` checks that the data and the map still agree.

## Map images (W-008, D-51)
`python tools/worldgen/map_render.py shared/world/<map> [--detail=4096]` (worldgen venv, numpy + Pillow, ~30 s) renders a stylised north-up top-down map of the whole map square: hillshade, ground colour from the splat weights (grass / dirt / rock / path / sand / snow), water (depth shaded, pale shore), roads (tan with a dark casing), bridge decks, building / wall / tower footprints (stone grey, roofs red-brown, small drop shadow), trees as soft canopies (forest = mass) plus dark centre dots, a faint red tint + border on `pvp` zones. Deterministic.
- `map_2048.png`: lossless, 2048² (haelion 1.33 px/m, 5.7 MB; sample 10 px/m, 1.8 MB). World map and minimap fallback.
- `map_4096.webp` (haelion only, `--detail=4096`): 4096² = 2.67 px/m, lossy quality 92, 2.2 MB. Minimap zoom detail. Total per map <= 12 MB (a lossless 4096² PNG would be 15.6 MB).
- Mapping: the image covers `[0, size_m]²`; `u = x / size_m`, `v = z / size_m` (row = z, north up). The client uses `map_4096.webp` if it exists, else `map_2048.png`, else the old drawing (regions without a terrain map).

## Keep-outs honoured by procedural objects
Roads (width/2 + margin), water, flattened pads, spawn / mob-spawn circles, slopes > 38 deg (except rocks placed deliberately on cliffs).

## needs_assets
None new; see `tools/worldgen/README.md`. Ford stones: `ford_stones` object at the ford, long axis across the river.
