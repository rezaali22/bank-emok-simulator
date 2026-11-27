"""Motor kampung (tanpa merek): 6 jenis, masing-masing satu .glb dengan slot cat bodi.

Jalankan:  tools/blender/build.sh motor            (semua jenis)
           MOTOR_ONLY=matic_kecil WSLENV=MOTOR_ONLY tools/blender/build.sh motor      (satu jenis, Blender Windows)
           MOTOR_REF_OUT=<folder> ...   render tambahan dari sudut foto acuan (REF_VIEW) untuk membandingkan bentuk
Output  :  assets/models/vehicles/motor_<jenis>.glb, motor_atlas*.png
           assets/blend/vehicles/motor.blend
           docs/images/models/motor_<jenis>.png, motor_warna.png (semua jenis x 5 warna cat)

Jenis yang punya model sumber CC BY 4.0 di assets/source (bemok/vehicle_sources.py) dikonversi dari sumbernya
(bentuk asli, detail diubah sedikit, tanpa merek); tanpa sumber: model buatan sendiri (bemok/motor.py).
Warna cat (hitam, putih, abu, silver, cokelat) dipasang per motor di Godot (scripts/world/motor.gd).
"""
import math
import os
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # noqa: E402
from bemok import ASSETS, MODELS, PREVIEWS, ROOT, motor, motor_spec, scene, vehicle_import, vehicle_sources  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

OUT = MODELS / "vehicles"
# sudut kamera yang menyerupai foto acuan tiap jenis: (yaw, pitch, jarak, lensa mm); yaw 90 = sisi kiri
REF_VIEW = {
    "matic_kecil": (86, 20, 1.75, 24),
    "matic_sporty": (-42, 8, 1.9, 24),
    "skuter_modern": (35, 6, 2.4, 30),
    "skuter_klasik": (100, 6, 3.0, 35),
    "sport_naked": (-68, 12, 3.2, 35),
    "sport_fairing": (-35, 9, 3.0, 40),
}
ONLY = [t for t in os.environ.get("MOTOR_ONLY", "").split(",") if t]
# render pembanding dari sudut foto acuan (iterasi bentuk), hanya bila MOTOR_REF_OUT diisi
REF_OUT = Path(os.environ["MOTOR_REF_OUT"]) if os.environ.get("MOTOR_REF_OUT") else None


def pose(body, steer, lean, steer_deg, loc=(0, 0, 0), yaw=0.0):
    """Pose parkir: miring ke kiri (standar samping) + setang menoleh."""
    body.matrix_world = (Matrix.Translation(loc) @ Matrix.Rotation(math.radians(yaw), 4, "Z")
                         @ Matrix.Rotation(math.radians(-lean), 4, "X"))
    head = steer.matrix_basis.to_translation()
    steer.matrix_basis = (Matrix.Translation(head) @ Matrix.Rotation(-steer["rake"], 4, "Y")
                          @ Matrix.Rotation(math.radians(steer_deg), 4, "Z"))


def paint(objs, color):
    m = motor.paint_material(color)
    for o in objs:
        if len(o.material_slots) > 1:
            o.material_slots[1].link = "OBJECT"
            o.material_slots[1].material = m


def studio(res):
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            sc.render.engine = eng
            break
        except TypeError:
            continue
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = False
    w = bpy.data.worlds.get("Studio") or bpy.data.worlds.new("Studio")
    sc.world = w
    if w.node_tree is None:
        w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (0.55, 0.65, 0.8, 1)
    bg.inputs["Strength"].default_value = 0.9
    if not bpy.data.objects.get("Sun"):
        sun = bpy.data.lights.new("Sun", "SUN")
        sun.energy = 4.0
        sun.angle = math.radians(3)
        o = bpy.data.objects.new("Sun", sun)
        sc.collection.objects.link(o)
        o.rotation_euler = (math.radians(50), 0, math.radians(-35))
        mat = bpy.data.materials.new("Lantai")
        mat.diffuse_color = (0.35, 0.35, 0.34, 1)
        nt = mat.node_tree or (setattr(mat, "use_nodes", True) or mat.node_tree)
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (0.3, 0.3, 0.29, 1)
        bsdf.inputs["Roughness"].default_value = 0.8
        bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
        bpy.context.object.data.materials.append(mat)


def camera(target, dist, yaw, pitch, lens=50, name="Cam"):
    cd = bpy.data.cameras.new(name)
    cd.lens = lens
    cam = bpy.data.objects.new(name, cd)
    bpy.context.scene.collection.objects.link(cam)
    yaw, pitch = math.radians(yaw), math.radians(pitch)
    d = Vector((math.cos(pitch) * math.cos(yaw), math.cos(pitch) * math.sin(yaw), math.sin(pitch)))
    cam.location = Vector(target) + d * dist
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cd.clip_end = 200
    bpy.context.scene.camera = cam
    return cam


def render(path, res):
    sc = bpy.context.scene
    studio(res)
    sc.render.filepath = str(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.render.render(write_still=True)
    print(f"[motor] preview {path}")


def main():
    scene.reset()
    mats = motor.materials()
    types = [t for t in motor.MODELS_MOTOR if not ONLY or t in ONLY]
    built = {}
    for t in types:
        src = vehicle_sources.MOTORS.get(t)
        if src and vehicle_import.available(src):
            body, steer, _ = vehicle_import.build(t, src, mats)
            body["motor_type"] = t
            spec = motor_spec.TYPES[t]
            kit = SimpleNamespace(name=t, lean=spec["lean"], stand=spec["stand"])
            lic = ASSETS / "licenses"
            lic.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / Path(src["path"]).parent / "license.txt", lic / f"motor_{t}.txt")
        else:
            kit = motor.MODELS_MOTOR[t]()
            body, steer = motor.to_objects(kit, mats)
        n = sum(len(o.data.vertices) for o in (body, steer))
        print(f"[motor] {t}: {n} vertex")
        scene.export_glb([body, steer], OUT / f"motor_{t}.glb")
        for o in (body, steer):  # nama "Bodi"/"Kemudi" bebas untuk jenis berikutnya
            o.name = o.data.name = f"{o.name}_{t}"
        built[t] = (kit, body, steer)
    if not ONLY:
        scene.save_blend(ASSETS / "blend" / "vehicles" / "motor.blend")

    img = PREVIEWS / "models"
    # preview per jenis: pose parkir, 3/4 depan-kiri & samping kanan
    for i, (t, (kit, body, steer)) in enumerate(built.items()):
        for o in bpy.data.objects:
            if o.get("motor_type") and o is not body:
                o.hide_render = True
                for c in o.children:
                    c.hide_render = True
        body.hide_render = steer.hide_render = False
        paint([body, steer], list(motor.PAINTS)[(i + 1) % len(motor.PAINTS)])
        pose(body, steer, kit.lean, 18 if kit.stand == "samping" else 0)
        camera((0, 0, 0.55), 3.6, 35, 14, lens=50, name=f"Cam_{t}")
        render(img / f"motor_{t}.png", (1200, 800))
        camera((0, 0, 0.55), 3.4, -90, 4, lens=50, name=f"CamS_{t}")
        render(img / f"motor_{t}_samping.png", (1200, 800))
        if REF_OUT and t in REF_VIEW:
            paint([body, steer], "putih")
            yaw, pitch, dist, lens = REF_VIEW[t]
            camera((0, 0, 0.5), dist, yaw, pitch, lens=lens, name=f"CamR_{t}")
            render(REF_OUT / f"ref_{t}.png", (1200, 900))
    # semua jenis x 5 warna
    if len(built) > 1 or ONLY:
        for o in bpy.data.objects:
            o.hide_render = False
        colors = list(motor.PAINTS)
        for row, (t, (kit, body, steer)) in enumerate(built.items()):
            for col, color in enumerate(colors):
                if col == 0:
                    b2, s2 = body, steer
                else:
                    b2, s2 = body.copy(), steer.copy()
                    bpy.context.scene.collection.objects.link(b2)
                    bpy.context.scene.collection.objects.link(s2)
                    s2.parent = b2
                paint([b2, s2], color)
                pose(b2, s2, kit.lean, 15 if kit.stand == "samping" else 0,
                     loc=(col * 1.25, -row * 2.4, 0), yaw=90)
        cx, cy = 2 * 1.25, -(len(built) - 1) * 1.2
        camera((cx, cy, 0.3), 6 + 2.6 * len(built), -60, 38, lens=50, name="CamGrid")
        render(img / "motor_warna.png", (1600, 1100))


if __name__ == "__main__":
    main()
