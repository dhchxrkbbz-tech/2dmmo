"""Merge the per-prop sidecars (docs/art_review/forest/data/*.json) into docs/art_review/forest/forest_kit.json.
Run with the system python after building the props:  python tools/blender/hae/forest_export.py"""
import json
from pathlib import Path

D = Path(__file__).resolve().parents[3] / "docs" / "art_review" / "forest"


def main():
    items = [json.loads(p.read_text()) for p in sorted((D / "data").glob("*.json"))]
    kit = {"version": 1, "units": "metres, y up, ground y=0, origin at the trunk axis (trees) or piece centre",
           "note": "profile = [[y, r], ...] circle collider (PROTOCOL 3.1 profile); walk = deck strips (pts [x,y,z] centreline of the walkable top, width m)",
           "trees": [i for i in items if "profile" in i], "walkables": [i for i in items if "walk" in i],
           "glow_giants": [i for i in items if i.get("kind") == "glow_mushroom_giant"],
           "undergrowth": [i for i in items if i.get("kind", "").startswith("undergrowth") or i.get("kind") == "glow_mushroom"]}
    (D / "forest_kit.json").write_text(json.dumps(kit, indent=1))
    print("wrote", D / "forest_kit.json", len(items), "items")


if __name__ == "__main__":
    main()
