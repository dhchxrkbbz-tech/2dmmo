"""Asset check of forest_isle: every visible object id of shared/world/forest_isle/objects.json and of the part files
(parts/forest_isle/*.json) needs client/assets/generated/props/prop_<id>.glb and its .glb.import (the client loads
`res://assets/generated/props/prop_%s.glb` for every object with `vis` true, see LevelBuilder.PROP_DIR / TerrainProps).

    python tools/worldgen/check_assets.py [--map DIR] [--parts DIR]

Prints the missing ids with their object counts; exit code 1 when any is missing."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROPS = ROOT / "client" / "assets" / "generated" / "props"
EXEMPT = {"capital_wall", "capital_trunk_col"}  # collider-only objects of the capital part (also vis false)


def ids_of(objects):
    return Counter(o["id"] for o in objects if o.get("vis", True) and o["id"] not in EXEMPT)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--map", default=str(ROOT / "shared" / "world" / "forest_isle"))
    ap.add_argument("--parts", default=str(Path(__file__).parent / "parts" / "forest_isle"))
    a = ap.parse_args()
    src = {"objects.json": ids_of(json.loads((Path(a.map) / "objects.json").read_text(encoding="utf8"))["objects"])}
    for f in sorted(Path(a.parts).glob("*.json")):
        src[f.name] = ids_of(json.loads(f.read_text(encoding="utf8")).get("objects", ()))
    missing = {}
    for name, ids in src.items():
        for i, n in ids.items():
            lack = [s for s in (f"prop_{i}.glb", f"prop_{i}.glb.import") if not (PROPS / s).is_file()]
            if lack:
                m = missing.setdefault(i, {"count": 0, "files": set(), "lack": lack})
                m["count"] += n
                m["files"].add(name)
    total = len(set().union(*src.values()))
    if not missing:
        print(f"[ok] {total} object ids, all have prop_<id>.glb and .glb.import")
        return 0
    print(f"[FAIL] {len(missing)} of {total} object ids lack assets:")
    for i, m in sorted(missing.items()):
        print(f"  {i}: {m['count']} objects, missing {', '.join(m['lack'])}, in {', '.join(sorted(m['files']))}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
