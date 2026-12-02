"""Shared helpers for headless asset scripts (see docs/ART_GUIDE.md)."""
import argparse
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Vector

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


def export_glb(path: str, animation_mode: str = "ACTIONS") -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        export_yup=True,
        export_apply=True,
        export_image_format="AUTO",
        export_animations=True,
        export_animation_mode=animation_mode,
    )


def tri_count() -> int:
    return sum(sum(len(p.vertices) - 2 for p in o.data.polygons)
               for o in bpy.context.scene.objects if o.type == "MESH")


def painted_vertex_material(name: str, attribute: str = "Col", noise_scale: float = 8.0):
    """Material whose color comes from a vertex color attribute, shaded by a soft top-light gradient."""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.9
    bsdf.inputs["Metallic"].default_value = 0.0
    col = nt.nodes.new("ShaderNodeVertexColor")
    col.layer_name = attribute
    coord = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    rng = nt.nodes.new("ShaderNodeMapRange")
    noise = nt.nodes.new("ShaderNodeTexNoise")
    shade = nt.nodes.new("ShaderNodeMix")
    mul = nt.nodes.new("ShaderNodeMix")
    noise.inputs["Scale"].default_value = noise_scale
    rng.inputs["To Min"].default_value = 0.72
    rng.inputs["To Max"].default_value = 1.0
    shade.data_type = "FLOAT"
    shade.inputs["Factor"].default_value = 0.12
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.inputs["Factor"].default_value = 1.0
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], rng.inputs["Value"])
    nt.links.new(coord.outputs["Object"], noise.inputs["Vector"])
    nt.links.new(rng.outputs["Result"], shade.inputs["A"])
    nt.links.new(noise.outputs["Fac"], shade.inputs["B"])
    nt.links.new(col.outputs["Color"], mul.inputs[6])
    nt.links.new(shade.outputs["Result"], mul.inputs[7])
    nt.links.new(mul.outputs[2], bsdf.inputs["Base Color"])
    return mat


class MeshBuilder:
    """One mesh from tubes/ellipsoids with per-vertex bone weights (max 2 influences) and colors."""

    def __init__(self):
        self.bm = bmesh.new()
        self.deform = self.bm.verts.layers.deform.verify()
        self.groups = []
        self.colors = {}

    def _group(self, bone):
        if bone not in self.groups:
            self.groups.append(bone)
        return self.groups.index(bone)

    @staticmethod
    def _pick(stops, t):
        for upto, value in stops:
            if t <= upto + 1e-6:
                return value
        return stops[-1][1]

    @staticmethod
    def _weights(bones, t):
        if t <= bones[0][0]:
            return {bones[0][1]: 1.0}
        for (ta, ba), (tb, bb) in zip(bones, bones[1:]):
            if t <= tb:
                k = (t - ta) / (tb - ta)
                k = k * k * (3 - 2 * k)
                return {ba: 1.0 - k, bb: k}
        return {bones[-1][1]: 1.0}

    def _vert(self, pos, bones, colors, t):
        v = self.bm.verts.new(pos)
        for bone, w in self._weights(bones, t).items():
            if w > 1e-4:
                v[self.deform][self._group(bone)] = w
        self.colors[v] = rgba(self._pick(colors, t))
        return v

    def tube(self, p0, p1, profile, n, bones, colors, subdiv=1):
        """Elliptical-section tube p0 to p1. profile: [(t, rx, ry)], zero radius makes a pole; a ring
        with radius at either end is capped. bones: [(t, bone)] blended along t. colors: hex or
        [(upto_t, color)] stops. subdiv inserts interpolated rings between profile points."""
        profile = [tuple(a + (b - a) * k / subdiv for a, b in zip(pa, pb))
                   for pa, pb in zip(profile, profile[1:]) for k in range(subdiv)] + [profile[-1]]
        p0, p1 = Vector(p0), Vector(p1)
        d = p1 - p0
        length = d.length
        d.normalize()
        ref = Vector((0, 1, 0)) if abs(d.y) < 0.9 else Vector((1, 0, 0))
        u = d.cross(ref).normalized()
        v = d.cross(u)
        if isinstance(colors, str):
            colors = [(1.0, colors)]
        rings = []
        for t, rx, ry in profile:
            centre = p0 + d * (length * t)
            if rx == 0 and ry == 0:
                rings.append([self._vert(centre, bones, colors, t)])
            else:
                rings.append([self._vert(
                    centre + u * (rx * math.cos(2 * math.pi * i / n)) + v * (ry * math.sin(2 * math.pi * i / n)),
                    bones, colors, t) for i in range(n)])
        if len(rings[0]) > 1:
            rings.insert(0, [self._vert(p0 + d * (length * profile[0][0]), bones, colors, profile[0][0])])
        if len(rings[-1]) > 1:
            rings.append([self._vert(p0 + d * (length * profile[-1][0]), bones, colors, profile[-1][0])])
        for a, b in zip(rings, rings[1:]):
            self._bridge(a, b, n)

    def _bridge(self, a, b, n):
        new = self.bm.faces.new
        for i in range(n):
            j = (i + 1) % n
            if len(a) == 1:
                new((a[0], b[j], b[i]))
            elif len(b) == 1:
                new((a[i], a[j], b[0]))
            else:
                new((a[i], a[j], b[j], b[i]))

    def ellipsoid(self, centre, radii, n, rings, bones, colors):
        """Ellipsoid (radii rx, ry, rz) as a vertical tube; bones as for tube()."""
        cx, cy, cz = centre
        rx, ry, rz = radii
        profile = [(k / rings, rx * math.sin(math.pi * k / rings), ry * math.sin(math.pi * k / rings))
                   for k in range(rings + 1)]
        profile[0] = (0.0, 0, 0)
        profile[-1] = (1.0, 0, 0)
        self.tube((cx, cy, cz - rz), (cx, cy, cz + rz), profile, n, bones, colors)

    def box(self, centre, size, color, taper=0.0, yaw=0.0):
        """Axis box (size x, y, z) with the top face shrunk by `taper` metres per side and yawed (degrees)."""
        cx, cy, cz = centre
        sx, sy, sz = (a / 2 for a in size)
        co, si = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
        verts = []
        for zk in (-1, 1):
            tx, ty = (sx - taper, sy - taper) if zk > 0 else (sx, sy)
            for xk, yk in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                x, y = xk * tx, yk * ty
                v = self.bm.verts.new((cx + x * co - y * si, cy + x * si + y * co, cz + zk * sz))
                self.colors[v] = rgba(color)
                verts.append(v)
        new = self.bm.faces.new
        new(verts[0:4])
        new(verts[4:8][::-1])
        for i in range(4):
            j = (i + 1) % 4
            new((verts[i], verts[j], verts[4 + j], verts[4 + i]))

    def to_object(self, name, color_attribute="Col", skinned=True):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        col = self.bm.loops.layers.float_color.new(color_attribute)
        for face in self.bm.faces:
            for loop in face.loops:
                loop[col] = self.colors[loop.vert]
        mesh = bpy.data.meshes.new(name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        if skinned:
            for bone in self.groups:
                obj.vertex_groups.new(name=bone)
        return obj


def finish_static(mb, name: str, size: int = 512, noise_scale: float = 8.0) -> None:
    """Static (unskinned) vertex-colored asset to a baked single-material GLB at the --out path."""
    obj = mb.to_object(name, skinned=False)
    obj.data.materials.append(painted_vertex_material(f"mat_{name}", noise_scale=noise_scale))
    finalize(obj)
    smart_uv(obj)
    bake_albedo(obj, size)
    obj.data.color_attributes.remove(obj.data.color_attributes["Col"])
    print(f"[hae] tris={tri_count()}")
    export_glb(parse_out())


def make_armature(name: str, bones):
    """bones: [(name, parent|None, head, tail, deform)]; rest pose is the edit-bone pose, roll 0."""
    data = bpy.data.armatures.new(name)
    obj = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for bone, parent, head, tail, deform in bones:
        eb = data.edit_bones.new(bone)
        eb.head, eb.tail = head, tail
        eb.use_deform = deform
        if parent:
            eb.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode="OBJECT")
    return obj


def bind_mesh(mesh_obj, arm_obj) -> None:
    """Parent the mesh to the armature; weights come from vertex groups named after bones."""
    mesh_obj.parent = arm_obj
    mod = mesh_obj.modifiers.new("Armature", "ARMATURE")
    mod.object = arm_obj


class Clip:
    """One keyframed action. Rotations are degrees about armature-space axes (X lateral, Y depth,
    Z up) applied in the parent's frame; location entries are armature-space deltas in metres."""

    def __init__(self, arm_obj, name: str, interpolation: str = "BEZIER"):
        self.arm = arm_obj
        self.name = name
        self.prev = {}
        self.deform = [b.name for b in arm_obj.data.bones if b.use_deform]
        ad = arm_obj.animation_data_create()
        self.action = bpy.data.actions.new(name)
        ad.action = self.action
        bpy.context.preferences.edit.keyframe_new_interpolation_type = interpolation
        for pb in arm_obj.pose.bones:
            pb.rotation_mode = "QUATERNION"

    def key(self, frame: int, rot=None, loc=None) -> None:
        rot = rot or {}
        loc = loc or {}
        for bone in self.deform:
            pb = self.arm.pose.bones[bone]
            r_rest = pb.bone.matrix_local.to_3x3()
            r_world = Euler([math.radians(a) for a in rot.get(bone, (0, 0, 0))], "XYZ").to_matrix()
            q = (r_rest.inverted() @ r_world @ r_rest).to_quaternion()
            prev = self.prev.get(bone)
            if prev is not None and q.dot(prev) < 0:
                q.negate()
            self.prev[bone] = q.copy()
            pb.rotation_quaternion = q
            pb.keyframe_insert("rotation_quaternion", frame=frame)
            if bone in loc:
                pb.location = r_rest.inverted() @ Vector(loc[bone])
                pb.keyframe_insert("location", frame=frame)

    def push(self, start: int = 0) -> None:
        ad = self.arm.animation_data
        track = ad.nla_tracks.new()
        track.name = self.name
        track.strips.new(self.name, start, self.action)
        ad.action = None
