# shared/world – generated world data

One folder per map (`sample/`, later the 1.5 km map). Produced by `python tools/worldgen/build.py <map>` from `layout.json` (hand-authored control file). Outputs are deterministic per seed. The client terrain/water code and the server read the same files.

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
| `water.json` | json | `rivers`: id, depth, points `[x, z, surface_y, width]` (ordered downstream; surface decreases monotonically); `lakes`: id, polygon, level, depth; `fords`: id, river, pos, length, depth, surface; `bridges`: id, pos, y (deck height), yaw, scale |
| `height.r16`, `water.r16` | raw | little-endian uint16, row-major (row = z), `width_px` x `height_px`; the same values as `height.png` / `water.png` (same encodings). No header; load with a straight byte copy. `meta.height_sha256` = sha256 of `height.r16` |
| `slope.r8`, `grass.r8` | raw | uint8, row-major, same values as `slope.png` / `grass.png` |
| `objects_chunks.json` | json | spatial index of `objects.json`: `{"chunk_m":64,"cols","rows","chunks":{"cx,cz":[object indices]}}`; chunk = `floor(x / 64), floor(z / 64)` (edge objects clamp to the last chunk). Lets the client stream props per chunk without scanning the whole list |
| `splat.png` | RGBA 8-bit | terrain layer weights R = grass, G = dirt, B = rock/cliff, A = path/road/paved pad |
| `splat2.png` | RGBA 8-bit | R = sand/river bank, G = snow (only above layout `snow_height`), B = unused (0), A = 255. The six weights (splat RGBA + splat2 R,G) sum to 255 per pixel |
| `grass.png` | 8-bit gray | instanced-grass density 0..255 (already zero on water, steep slopes, roads, paved pads; thinner in forest) |
| `biome.png` | 8-bit gray | index into `meta.biomes` (meadow, forest, hills, city) |
| `objects.json` | json | placed props, see below |
| `features.json` | json | `zones` (safe/pvp/level), `pois` (spawn, mob_spawn, dungeon_portal, poi), `pads` (flattened building pads with final height), `roads` (centreline samples `[x, z, y]` at `step_m`, width, max_grade, `spans` = bridge/ford sample ranges) |
| `layout.json` | json | the input; the only hand-edited file |
| `preview.png` | png | shaded-relief preview (not used by the game) |

## objects.json
`{"version":1,"count":N,"objects":[...]}`; each object:
`id` (prop id -> `client/assets/generated/props/prop_<id>.glb`), `kind` (tree / rock / bush / decor / building), `pos [x, z]`, `y` (ground height at pos, or deck height for bridges), `yaw` (radians), `scale` (number, or `[sx, sy, sz]` for stretched wall/bridge pieces), `src` (`proc` = density rules, `layout` = explicit structure/bridge/ford stones, `cliff` = cliff_wall pieces on slopes >= 45 deg, front facing downhill), `collision`.

`collision` is `null` (no body: flowers, ferns, mushrooms), one shape, or a list of shapes:
- `{"shape":"circle","r":m,"solid":true}`; bushes are `"solid":false` with `"slow":0.6` (movement factor, D-44).
- `{"shape":"box","size":[w,d],"offset":[ox,oz],"solid":true}`: size and offset in the object's local axes (before yaw), world metres (scale already applied). Gate collision is two pillar boxes so the passage stays open; bridge collision is two railing boxes; sizes are estimated from model bounding boxes and may need a tweak.

Model orientation notes: `city_wall`, `bridge_*` have their long axis on local X (yaw = atan2(-dz, dx) of the run direction, already applied); `city_gate` passage runs along local z, width along x. Bridge `scale` stretches the model to the span (`[length/4.93, 1, width/2.5]` for `bridge_stone`).

## Keep-outs honoured by procedural objects
Roads (width/2 + margin), water, flattened pads, spawn / mob-spawn circles, slopes > 38 deg (except rocks placed deliberately on cliffs).

## needs_assets
None new; see `tools/worldgen/README.md`. Ford stones: `ford_stones` object at the ford, long axis across the river.
