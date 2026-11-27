"""Mobil kampung (tanpa merek) dari model sumber CC BY 4.0 (bemok/vehicle_sources.py CARS).

Jalankan:  tools/blender/build.sh mobil
Output  :  assets/models/vehicles/mobil_<jenis>.glb, assets/licenses/mobil_<jenis>.txt
           docs/images/models/mobil_<jenis>.png, mobil_<jenis>_samping.png, mobil_warna.png
Sumber (assets/source/mobil/..., tidak di git) wajib ada; jenis tanpa sumber dilewati (glb lama dipertahankan).
Warna cat dipasang per mobil di Godot (scripts/world/mobil.gd): hitam, putih, abu, silver, cokelat.
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # noqa: E402
from bemok import ASSETS, MODELS, PREVIEWS, ROOT, motor, scene, vehicle_import, vehicle_sources  # noqa: E402
from build_motor import camera, paint, render  # noqa: E402
from mathutils import Matrix  # noqa: E402

OUT = MODELS / "vehicles"


def main():
    scene.reset()
    mats = motor.materials()
    built = {}
    for t, src in vehicle_sources.CARS.items():
        if not vehicle_import.available(src):
            print(f"[mobil] {t}: sumber {src['path']} tidak ada, dilewati")
            continue
        body, _, _ = vehicle_import.build(t, src, mats)
        scene.export_glb([body], OUT / f"mobil_{t}.glb")
        lic = ASSETS / "licenses"
        lic.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / Path(src["path"]).parent / "license.txt", lic / f"mobil_{t}.txt")
        body.name = body.data.name = f"Mobil_{t}"
        built[t] = body
    img = PREVIEWS / "models"
    for i, (t, body) in enumerate(built.items()):
        for o in built.values():
            o.hide_render = o is not body
        paint([body], list(motor.PAINTS)[(i + 1) % len(motor.PAINTS)])
        camera((0, 0, 0.75), 8.5, 35, 14, lens=50, name=f"Cam_{t}")
        render(img / f"mobil_{t}.png", (1200, 800))
        camera((0, 0, 0.75), 8.0, -90, 4, lens=50, name=f"CamS_{t}")
        render(img / f"mobil_{t}_samping.png", (1200, 800))
    # tiap jenis x 5 warna
    for o in built.values():
        o.hide_render = False
    colors = list(motor.PAINTS)
    for row, (t, body) in enumerate(built.items()):
        for col, color in enumerate(colors):
            b = body if col == 0 else body.copy()
            if col:
                bpy.context.scene.collection.objects.link(b)
            paint([b], color)
            b.matrix_world = Matrix.Translation((col * 2.4, -row * 5.5, 0)) @ Matrix.Rotation(1.5708, 4, "Z")
    if built:
        camera((4.8, -(len(built) - 1) * 2.75, 0.5), 14 + 4 * len(built), -60, 35, lens=50, name="CamGrid")
        render(img / "mobil_warna.png", (1600, 1000))


if __name__ == "__main__":
    main()
