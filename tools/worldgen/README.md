# worldgen

Deterministic terrain/world generator (D-42). Input: `shared/world/<map>/layout.json`. Output: the data files described in `shared/world/README.md` (format, encodings, collision shapes).

## Run
```
python -m venv tools/worldgen/.venv
tools/worldgen/.venv/Scripts/python -m pip install -r tools/worldgen/requirements.txt   # numpy + Pillow
tools/worldgen/.venv/Scripts/python tools/worldgen/build.py sample                     # ~2 s, writes shared/world/sample/*
tools/worldgen/.venv/Scripts/python tools/worldgen/build.py sample --out DIR --no-preview
tools/worldgen/.venv/Scripts/python tools/worldgen/preview.py shared/world/sample      # re-render preview.png only
```
Single-threaded numpy, no GPU, no windows. Same layout + seed gives byte-identical rasters and `objects.json` on the same machine (`meta.json` stores `height_sha256` and per-file sha256; `server/tests/test_worldgen.py` regenerates and compares).

## haelion
```
tools/worldgen/.venv/Scripts/python tools/worldgen/design_haelion.py          # writes shared/world/haelion/layout.json
tools/worldgen/.venv/Scripts/python tools/worldgen/build.py haelion           # ~90 s, ~1 GB RAM peak; preview.png 2048 px
tools/worldgen/.venv/Scripts/python tools/worldgen/build.py haelion --res 4 --out DIR --no-preview   # ~7 s layout iteration
```
`design_haelion.py` generates the repetitive parts of the layout (wall node paths, house rows, mob branch paths); `layout.json` is the committed input. Timing (meta `timing_s` is cumulative): terrain ~50 s (erosion, rivers, roads), base maps ~10 s, objects ~3 s, splat 3072² in 256-row bands ~25 s.

## Pipeline
1. fBm base noise + hills (optional anisotropic `cliff`: steeper falloff on one side) + ridged ridge lines.
2. Droplet hydraulic erosion (vectorised, result low-passed) + thermal erosion.
3. Rivers (spline, width/depth, monotonically falling surface, banks, floodplain), lakes (polygon), fords (raised bed).
4. Flat pads (rectangles, `height` number or `"auto"`, smooth `blend`; `ground`: `paved` splats as road, `dirt` does not).
5. Roads/paths (bridges: span = the wet run of the road + land margin, deck on the higher bank, grade-limited approach ramps; pads with `late: true` are levelled after the roads): spline polyline (an item `{"serpentine": {"to":[x,z],"legs":n,"amplitude":m}}` expands to switchbacks), profile smoothed and clamped to `max_grade`, cut into terrain with `shoulder` blend; bridge and ford spans are not carved; `join_end` anchors a path to another road.
6. Water depth, slope, splat, grass, biome rasters; objects by biome density rules (instances per 100 m^2) with keep-outs, cliff walls on slopes >= 45 deg (`src: "cliff"`), explicit `structures` (`wall` = `nodes` with a tower each and `gaps` = node indices without wall (gates), `house`, `fill` (grid of props inside a polygon, field tiles), `terrace_wall` (retaining-wall pieces along a terrace polygon, faces outward, `skip` circles for ramps, `stairs` positions), `row` (`chain` = pieces tile the line exactly, `surface` = pivot at water level), `prop` incl. `on_water`/`surface`); bridges with prop `bridge_stone_large` use the kit geometry (abutments at the model ends, deck +2 m over the flat middle) and bridges/ford stones.

## layout.json keys
`biome_set` (`sample` | `world`), `biome_warp` {amp, wavelength} (domain warp of all biome zones; a zone may set `warp` factor, `height_bias` [ref_y, gain] to follow contour lines, `edge_blend` m), `soft_forest_splat` (m), `parcels` [{points, dirt}] (tilled-soil splat), pads may be `{points: [...]}` polygons (windowed evaluation) and `late`, `cliff_cap`, `kit_assets`, `needs_assets`, `name, seed, size_m, resolution_m, splat_scale (int, default 1: splat maps at that multiple of the height resolution; weights are evaluated on the fine grid from bilinearly upsampled inputs plus small-scale boundary noise, path edges stay crisp), noise, erosion, default_biome, biome_zones[circle|polygon + biome + edge_blend], hills, ridges, rivers, lakes, fords, bridges, pads, roads, structures, zones, pois, snow_height`. See `shared/world/sample/layout.json` for a working example. Biome density tables live in `scatter.py` (`BIOMES`).

## needs_assets
None beyond the props the client session already listed (cliff_wall, cliff_wall_b, boulder_river, ford_stones, grass_clump). Not placed yet: `cliff_corner`, `grass_tall` (grass is instanced client-side from `grass.png`).
