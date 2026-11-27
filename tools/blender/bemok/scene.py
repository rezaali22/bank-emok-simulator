"""Utilitas scene: reset, material palet, export glb, render preview."""
import math
from pathlib import Path

import bpy
from mathutils import Euler, Vector

from . import MODELS, palette

PALETTE_PNG = MODELS / "palette.png"


def reset(fps=30):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = fps
    sc.unit_settings.system = "METRIC"
    sc.unit_settings.scale_length = 1.0
    return sc


def palette_material():
    """Satu material untuk semua aset: Principled BSDF + palette.png (filter Closest)."""
    palette.write_png(PALETTE_PNG)
    palette.write_png(PALETTE_PNG.with_name("palette_pbr.png"), palette.pbr)
    mat = bpy.data.materials.get("M_Palette")
    if mat:
        return mat
    mat = bpy.data.materials.new("M_Palette")
    nt = mat.node_tree
    if nt is None:  # Blender < 5
        mat.use_nodes = True
        nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = 0.85
    bsdf.inputs["Metallic"].default_value = 0.0
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(PALETTE_PNG), check_existing=True)
    tex.interpolation = "Closest"
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    return mat


def collection(name):
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def select_only(objs):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def export_glb(objs, path: Path, animations=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    select_only(objs)
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_yup=True,
        export_materials="EXPORT",
        export_image_format="AUTO",
        export_animations=animations,
        export_animation_mode="ACTIONS",
        export_nla_strips=True,
        export_force_sampling=True,
        # kunci mulai di frame 1: tanpa ini waktu kunci pertama 1/fps, Godot menahan pose awal 1 frame
        # setiap putaran loop (langkah tersendat sekali per siklus)
        export_anim_slide_to_zero=True,
        # simpan semua kunci: pembuangan kunci "hampir sama" meratakan puncak ayunan (gerak tersendat)
        export_optimize_animation_size=False,
        export_reset_pose_bones=True,
        export_def_bones=False,
        export_skins=animations,
    )
    print(f"[bemok] exported {path}")


def save_blend(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True)
    print(f"[bemok] saved {path}")


def iso_camera(target, ortho_scale, yaw=45.0, pitch=35.0, name="PreviewCam"):
    """Kamera ortografis isometrik, sama dengan kamera game (Godot rot -35, 45, 0)."""
    cam_data = bpy.data.cameras.new(name)
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = ortho_scale
    cam = bpy.data.objects.new(name, cam_data)
    bpy.context.scene.collection.objects.link(cam)
    cam.rotation_euler = Euler((math.radians(90 - pitch), 0, math.radians(yaw)), "XYZ")
    fwd = cam.rotation_euler.to_matrix() @ Vector((0, 0, -1))
    cam.location = Vector(target) - fwd * 30
    cam_data.clip_end = 100
    bpy.context.scene.camera = cam
    return cam


def render_preview(path: Path, res=(1000, 1000)):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading
    sh.light = "STUDIO"
    sh.color_type = "TEXTURE"
    sh.show_shadows = True
    sh.show_cavity = True
    sh.cavity_type = "WORLD"
    sh.show_object_outline = False
    sh.show_backface_culling = True  # sama seperti Godot: face terbalik akan terlihat bolong
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    sc.world = sc.world or bpy.data.worlds.new("World")
    sc.render.filepath = str(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.render.render(write_still=True)
    print(f"[bemok] preview {path}")
