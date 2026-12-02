"""Shared helpers for headless asset scripts (see docs/ART_GUIDE.md)."""
import argparse
import os
import sys

import bpy

PALETTE = {
    "skin_light": "#F1C8A0", "skin_mid": "#C98E63", "skin_dark": "#7A4E35",
    "metal": "#8A8F99", "metal_shadow": "#4B4F5C", "gold": "#D9A441",
    "leather": "#7B4A2A", "cloth_red": "#A6402F", "cloth_blue": "#2F5D8A",
    "cloth_green": "#4E7A3A", "wood": "#8B5A2B", "stone": "#9C9182",
    "grass": "#6E9A3D", "grass_light": "#A7B54A", "darkest": "#1E1A22",
    "lightest": "#F4EAD5",
}


def parse_out() -> str:
    """Return the --out path passed after `--` on the Blender command line."""
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    return p.parse_args(argv).out


def rgba(key_or_hex: str, alpha: float = 1.0) -> tuple:
    h = PALETTE.get(key_or_hex, key_or_hex).lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    return (*lin, alpha)


def reset_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.unit_settings.system = "METRIC"
    s.unit_settings.scale_length = 1.0
    s.render.fps = 30


def painted_material(name: str, dark: str, light: str, noise_scale: float = 6.0):
    """Procedural hand-painted look: bottom-dark to top-light gradient plus soft noise."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.9
    bsdf.inputs["Metallic"].default_value = 0.0
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    rng = nt.nodes.new("ShaderNodeMapRange")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    mix = nt.nodes.new("ShaderNodeMix")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    noise.inputs["Scale"].default_value = noise_scale
    mix.data_type = "FLOAT"
    mix.inputs["Factor"].default_value = 0.25
    ramp.color_ramp.elements[0].color = rgba(dark)
    ramp.color_ramp.elements[1].color = rgba(light)
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], rng.inputs["Value"])
    nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(rng.outputs["Result"], mix.inputs["A"])
    nt.links.new(noise.outputs["Fac"], mix.inputs["B"])
    nt.links.new(mix.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def smart_uv(obj) -> None:
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")


def bake_albedo(obj, size: int = 512) -> None:
    """Bake the procedural material into one packed image and rewire it as the only input."""
    mat = obj.active_material
    img = bpy.data.images.new(f"{obj.name}_albedo", size, size)
    nt = mat.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    nt.nodes.active = tex
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 8
    scene.render.bake.use_pass_direct = False
    scene.render.bake.use_pass_indirect = False
    scene.render.bake.margin = 4
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"})
    img.pack()
    bsdf = nt.nodes["Principled BSDF"]
    for n in [n for n in nt.nodes if n not in (bsdf, tex, nt.nodes["Material Output"])]:
        nt.nodes.remove(n)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])


def finalize(obj, smooth_angle: float = 0.698) -> None:
    """Apply transforms and auto-smooth (40 degrees) per the art guide."""
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bpy.ops.object.shade_auto_smooth(angle=smooth_angle)


def export_glb(path: str) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_image_format="AUTO",
        export_animations=True,
    )


def tri_count() -> int:
    return sum(sum(len(p.vertices) - 2 for p in o.data.polygons)
               for o in bpy.context.scene.objects if o.type == "MESH")
