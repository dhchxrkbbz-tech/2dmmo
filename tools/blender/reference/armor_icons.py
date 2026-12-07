"""Armor icons: python tools/blender/reference/armor_icons.py [item_base_filter ...]

Runs icons/render_icons.py unchanged, but after each GLB import makes the base-colour image node active,
so glowing armor (which also carries an emissive texture) is drawn with its albedo in the workbench render.
Default filters: the 22 armor bases (helmet_, chest_, gloves_, boots_). Set BLENDER to override the executable.
"""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BLENDER = r"C:\Program Files\Blender Foundation\Blender 4.5\blender.exe"


def driver() -> int:
    filters = sys.argv[1:] or ["helmet_", "chest_", "gloves_", "boots_"]
    cmd = [os.environ.get("BLENDER", DEFAULT_BLENDER), "-b", "--factory-startup", "-noaudio", "--python-exit-code",
           "1", "--python-expr", f"import sys; sys.path.insert(0, {str(ROOT)!r})", "-P", __file__, "--", *filters]
    r = subprocess.run(cmd, capture_output=True, text=True)
    print("\n".join(l for l in r.stdout.splitlines() if l.startswith("[hae]")))
    if r.returncode:
        print("\n".join(r.stderr.splitlines()[-15:]))
    return r.returncode


def blender_main():
    src = (ROOT / "icons" / "render_icons.py").read_text(encoding="utf8")
    body, call = src.rstrip().rsplit("\n", 1)
    assert call.strip() == "main()"
    ns = {"__file__": str(ROOT / "icons" / "render_icons.py"), "__name__": "render_icons"}
    exec(compile(body, ns["__file__"], "exec"), ns)
    orig = ns["import_glb"]

    def import_glb(path):
        meshes = orig(path)
        for o in meshes:
            for slot in o.material_slots:
                nt = slot.material.node_tree if slot.material and slot.material.use_nodes else None
                bsdf = nt and next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
                links = bsdf.inputs["Base Color"].links if bsdf else ()
                if links and links[0].from_node.type == "TEX_IMAGE":
                    nt.nodes.active = links[0].from_node
        return meshes

    ns["import_glb"] = import_glb
    ns["main"]()


if __name__ == "__main__":
    try:
        import bpy  # noqa: F401
        blender_main()
    except ImportError:
        sys.exit(driver())
