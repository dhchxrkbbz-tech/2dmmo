"""Writes the hero rig rest frames (hae.humanoid.make_rig) to JSON for the numpy retargeter (retarget.py).
blender -b --factory-startup -P tools/blender/mocap/dump_rest.py -- <out.json>"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from hae import common as c  # noqa: E402
from hae import humanoid as h  # noqa: E402

c.reset_scene()
rig = h.make_rig()
out = {}
for b in rig.data.bones:
    out[b.name] = {
        "parent": b.parent.name if b.parent else None,
        "head": list(b.head_local), "tail": list(b.tail_local), "deform": b.use_deform,
        "matrix": [list(r) for r in b.matrix_local.to_3x3()],
    }
with open(sys.argv[sys.argv.index("--") + 1], "w") as f:
    json.dump(out, f, indent=1)
print("[hae] rest bones", len(out))
