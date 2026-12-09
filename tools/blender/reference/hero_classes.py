"""Warrior / Ranger / Cleric T1 and T2 hero previews (static + action pose), via hero_review.py.

python tools/blender/reference/hero_classes.py --glb <hero.glb> --out <dir> [--blender <blender.exe>] [--classes warrior,ranger,cleric]

Plain Python (not run inside Blender). Item ids come from shared/data/sets.json and items.json (read-only).
Blender runs one instance at a time with -t 4 at below-normal priority (shared laptop CPU).
Writes <out>/<class>_<tier>_{front,threequarter,iso20}.png and <class>_<tier>_<clip>_{front,iso20}.png.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
REVIEW = os.path.join(REPO, "tools", "blender", "reference", "hero_review.py")
DEFAULT_BLENDER = r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"
ASSETS = os.path.join(REPO, "client", "assets", "generated")
# class -> (set id, action clip, frame, wears offhand)
CLASSES = {"warrior": ("vanguard_t2", "attack", 5, True),
           "ranger": ("windstalker_t2", "shoot", 12, True),
           "cleric": ("dawnwarden_t2", "cast", 9, False)}
ARMOR = ("helmet", "chest", "gloves", "boots")


def load(name):
    with open(os.path.join(REPO, "shared", "data", name), encoding="utf-8") as f:
        return json.load(f)


def loadout(cls, tier, items, sets):
    """Return GLB paths: T1 uses the *_t1_a armor; T2 uses the class set's armor letter, taking set pieces where present."""
    set_id, _, _, offhand = CLASSES[cls]
    bases = items["bases"]
    pieces = sets[set_id]["pieces"]
    letter = next(p.rsplit("_", 1)[1] for p in pieces if p.split("_")[0] in ARMOR)
    ids = [f"{slot}_t{tier}_{'a' if tier == 1 else letter}" for slot in ARMOR]
    for kind, wanted in (("weapon", True), ("offhand", offhand)):
        if not wanted:
            continue
        cands = [b for b, d in bases.items() if d.get("slot") == kind and d.get("tier") == tier
                 and items["types"][d["type"]].get("class") == cls and d["type"] != "tome"
                 and d["type"] != "staff"]
        ids.append(cands[0])
    paths = []
    for i in ids:
        slot = bases[i]["slot"]
        sub = "weapons" if slot in ("weapon", "offhand") else "armor"
        paths.append(os.path.join(ASSETS, sub, bases[i]["model"] + ".glb"))
    return paths


def blender(exe, tmp, glb, out, views, equip, pose):
    cmd = [exe, "-t", "4", "-b", "--factory-startup", "-P", REVIEW, "--", "--glb", glb, "--out", out,
           "--views", views, "--equip", *equip] + (["--pose", pose] if pose else [])
    flags = subprocess.BELOW_NORMAL_PRIORITY_CLASS if os.name == "nt" else 0
    pre = (lambda: os.nice(10)) if os.name != "nt" else None
    log = os.path.join(tmp, "blender.log")
    with open(log, "w") as lf:
        rc = subprocess.run(cmd, stdout=lf, stderr=subprocess.STDOUT, creationflags=flags, preexec_fn=pre).returncode
    if rc:
        sys.exit(f"blender failed ({rc}), see {log}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--glb", default=os.path.join(ASSETS, "characters", "humanoid_base.glb"))
    p.add_argument("--out", default=os.path.join(REPO, "docs", "art_review", "hero_human", "08_classes"))
    p.add_argument("--blender", default=os.environ.get("BLENDER", DEFAULT_BLENDER))
    p.add_argument("--classes", default=",".join(CLASSES))
    a = p.parse_args()
    items, sets = load("items.json"), load("sets.json")
    os.makedirs(a.out, exist_ok=True)
    tmp = tempfile.mkdtemp(prefix="hero_classes_")
    try:
        for cls in a.classes.split(","):
            _, clip, frame, _ = CLASSES[cls]
            for tier in (1, 2):
                equip = loadout(cls, tier, items, sets)
                print(cls, tier, [os.path.basename(e) for e in equip], flush=True)
                for mode, views, pose, names in (
                        ("static", "front,threequarter,iso20", "", [(v, v) for v in ("front", "threequarter", "iso20")]),
                        ("pose", "front,iso20", f"{clip}:{frame}", [(v, f"{clip}_{v}") for v in ("front", "iso20")])):
                    o = os.path.join(tmp, f"{cls}_{tier}_{mode}")
                    blender(a.blender, tmp, os.path.abspath(a.glb), o, views, equip, pose)
                    for src, dst in names:
                        shutil.copy(os.path.join(o, src + ".png"), os.path.join(a.out, f"{cls}_t{tier}_{dst}.png"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


main()
