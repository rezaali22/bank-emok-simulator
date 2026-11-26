"""Ruangan patokan: ruang tamu rumah ketua kelompok (lokasi kumpulan).

Jalankan:  tools/blender/build.sh room_ruang_tamu
Output  :  assets/models/environment/room_ruang_tamu.glb
           assets/blend/environment/room_ruang_tamu.blend
           docs/images/models/room_ruang_tamu*.png

Ini PATOKAN untuk semua aset lingkungan berikutnya (lihat docs/analisa/12-pipeline-aset-3d.md):
- skala 1 unit = 1 m, grid lantai 0.5 m, tinggi dinding 2.8 m, tebal dinding 0.15 m
- diorama potong: hanya dinding belakang (+Y) & kiri (-X) agar kamera isometrik bisa melihat isi
- pintu 0.78 x 2.04 m, jendela ambang 0.9 m, tinggi 1.2 m
- tiap furnitur = objek sendiri dengan pivot di lantai (bisa dipindah di Godot)
- suffix nama objek -> hint import Godot: -col (trimesh), -convcol (convex)
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # noqa: E402
from bemok import ASSETS, MODELS, PREVIEWS, scene  # noqa: E402
from bemok.mesh import MeshBuilder  # noqa: E402

# ---------------------------------------------------------------- dimensi
X0, X1 = -3.0, 3.0      # dalam ruangan
Y0, Y1 = -2.5, 2.5
T = 0.15                # tebal dinding
H = 2.8                 # tinggi dinding
BAND = 1.0              # cat bawah (lambri)
TILE = 0.5
GROUT = 0.02

WIN_X = (-1.6, -0.2)    # jendela di dinding belakang
WIN_Z = (0.9, 2.1)
DOOR_Y = (-1.6, -0.7)   # pintu di dinding kiri
DOOR_H = 2.1


def wall_box(b, mn, mx):
    """Kotak dinding, dipecah di ketinggian BAND (bawah: wall_lower, atas: wall_paint)."""
    (x0, y0, z0), (x1, y1, z1) = mn, mx
    if z0 < BAND < z1:
        b.box_minmax((x0, y0, z0), (x1, y1, BAND), "wall_lower")
        b.box_minmax((x0, y0, BAND), (x1, y1, z1), "wall_paint")
    else:
        b.box_minmax(mn, mx, "wall_lower" if z1 <= BAND else "wall_paint")


FURNITURE_BEVEL = 0.015  # tepi furnitur membulat (m)


def build_floor(mat):
    b = MeshBuilder()
    b.box_minmax((X0 - T, Y0, -0.16), (X1, Y1 + T, -0.02), "grey")
    nx, ny = int((X1 - X0) / TILE), int((Y1 - Y0) / TILE)
    for i in range(nx):
        for j in range(ny):
            cx = X0 + (i + 0.5) * TILE
            cy = Y0 + (j + 0.5) * TILE
            b.box((cx, cy, -0.01), (TILE - GROUT, TILE - GROUT, 0.02),
                  "floor_a" if (i + j) % 2 == 0 else "floor_b")
    # teras / undakan di luar pintu
    b.box_minmax((X0 - T - 0.8, DOOR_Y[0] - 0.3, -0.16), (X0 - T, DOOR_Y[1] + 0.3, -0.06), "grey")
    return b.to_object("Floor-col", mat)


def build_walls(mat):
    b = MeshBuilder()
    yb0, yb1 = Y1, Y1 + T            # dinding belakang
    xl0, xl1 = X0 - T, X0            # dinding kiri
    # belakang (dengan lubang jendela)
    wall_box(b, (xl0, yb0, 0), (WIN_X[0], yb1, H))
    wall_box(b, (WIN_X[1], yb0, 0), (X1, yb1, H))
    wall_box(b, (WIN_X[0], yb0, 0), (WIN_X[1], yb1, WIN_Z[0]))
    wall_box(b, (WIN_X[0], yb0, WIN_Z[1]), (WIN_X[1], yb1, H))
    # kiri (dengan lubang pintu)
    wall_box(b, (xl0, Y0, 0), (xl1, DOOR_Y[0], H))
    wall_box(b, (xl0, DOOR_Y[1], 0), (xl1, Y1, H))
    wall_box(b, (xl0, DOOR_Y[0], DOOR_H), (xl1, DOOR_Y[1], H))
    # tutup atas dinding (potongan diorama)
    b.box_minmax((xl0, yb0, H), (X1, yb1, H + 0.02), "wall_top")
    b.box_minmax((xl0, Y0, H), (xl1, yb0, H + 0.02), "wall_top")

    # kusen & kaca jendela
    f = 0.06
    wx0, wx1 = WIN_X
    wz0, wz1 = WIN_Z
    for mn, mx in (((wx0, yb0, wz0), (wx0 + f, yb1, wz1)),
                   ((wx1 - f, yb0, wz0), (wx1, yb1, wz1)),
                   ((wx0, yb0, wz0), (wx1, yb1, wz0 + f)),
                   ((wx0, yb0, wz1 - f), (wx1, yb1, wz1)),
                   (((wx0 + wx1) / 2 - 0.025, yb0, wz0), ((wx0 + wx1) / 2 + 0.025, yb1, wz1)),
                   ((wx0, yb0, 1.75), (wx1, yb1, 1.79))):
        b.box_minmax(mn, mx, "wood")
    b.box_minmax((wx0, yb0 + 0.07, wz0), (wx1, yb0 + 0.08, wz1), "glass")
    b.box_minmax((wx0 - 0.1, yb0 - 0.08, wz0 - 0.04), (wx1 + 0.1, yb0, wz0), "wood_light")  # ambang

    # kusen pintu
    dy0, dy1 = DOOR_Y
    for mn, mx in (((xl0 - 0.01, dy0, 0), (xl1 + 0.01, dy0 + 0.06, DOOR_H)),
                   ((xl0 - 0.01, dy1 - 0.06, 0), (xl1 + 0.01, dy1, DOOR_H)),
                   ((xl0 - 0.01, dy0, DOOR_H - 0.06), (xl1 + 0.01, dy1, DOOR_H))):
        b.box_minmax(mn, mx, "wood_dark")
    # saklar lampu
    b.box((X0 + 0.005, dy1 + 0.2, 1.35), (0.015, 0.08, 0.12), "plastic_white")
    return b.to_object("Walls-col", mat)


def build_door(mat):
    """Daun pintu terbuka 75 derajat ke dalam, pivot di engsel."""
    hinge = (X0, DOOR_Y[1] - 0.06, 0.0)
    width = (DOOR_Y[1] - 0.06) - (DOOR_Y[0] + 0.06)
    ang = 75.0
    d = (math.sin(math.radians(ang)), -math.cos(math.radians(ang)))
    n = (-d[1], d[0])
    c = (hinge[0] + d[0] * width / 2, hinge[1] + d[1] * width / 2)
    b = MeshBuilder(bevel=FURNITURE_BEVEL)
    b.box((c[0], c[1], 1.0), (0.04, width, 1.99), "wood", rot=(0, 0, ang))
    for z, hgt in ((0.5, 0.7), (1.42, 0.8)):
        b.box((c[0], c[1], z), (0.05, width - 0.2, hgt), "wood_light", rot=(0, 0, ang))
    kx, ky = hinge[0] + d[0] * (width - 0.08), hinge[1] + d[1] * (width - 0.08)
    for s in (1, -1):
        b.sphere((kx + n[0] * 0.04 * s, ky + n[1] * 0.04 * s, 1.0), 0.022, "gold", segments=8, rings=6)
    return b.to_object("Door-convcol", mat, origin=hinge)


def build_curtains(mat):
    b = MeshBuilder()
    y = Y1 - 0.08
    b.limb((WIN_X[0] - 0.3, y, 2.25), (WIN_X[1] + 0.3, y, 2.25), 0.015, 0.015, "metal",
           segments=8, smooth=False)
    for xs in (WIN_X[0] - 0.28, WIN_X[1] - 0.12):
        for k in range(4):
            yy = y - (0.025 if k % 2 else 0.0)
            b.box((xs + 0.05 + k * 0.1, yy, 1.62), (0.1, 0.03, 1.26), "curtain")
    return b.to_object("Curtains", mat)


def build_tikar(mat):
    cx, cy, w, d = 0.3, 0.0, 2.4, 1.8
    b = MeshBuilder()
    b.box((cx, cy, 0.006), (w, d, 0.012), "tikar")
    bw = 0.07
    for mn, mx in (((cx - w / 2, cy - d / 2), (cx + w / 2, cy - d / 2 + bw)),
                   ((cx - w / 2, cy + d / 2 - bw), (cx + w / 2, cy + d / 2)),
                   ((cx - w / 2, cy - d / 2), (cx - w / 2 + bw, cy + d / 2)),
                   ((cx + w / 2 - bw, cy - d / 2), (cx + w / 2, cy + d / 2))):
        b.box_minmax((*mn, 0.0), (*mx, 0.016), "tikar_stripe")
    for k in (-1, 0, 1):
        x = cx + k * 0.6
        b.box((x, cy, 0.008), (0.04, d - 2 * bw, 0.016), "tikar_stripe")
    return b.to_object("Tikar", mat, origin=(cx, cy, 0))


def build_meja(mat):
    """Meja lesehan pendek + perlengkapan kumpulan."""
    cx, cy = 0.3, 0.05
    top_z = 0.34
    b = MeshBuilder(bevel=FURNITURE_BEVEL)
    b.box((cx, cy, top_z - 0.02), (1.0, 0.6, 0.04), "wood")
    b.box((cx, cy, top_z - 0.07), (0.9, 0.5, 0.06), "wood_dark")
    for sx in (-1, 1):
        for sy in (-1, 1):
            b.box((cx + sx * 0.42, cy + sy * 0.22, (top_z - 0.04) / 2), (0.05, 0.05, top_z - 0.04),
                  "wood_dark")
    meja = b.to_object("Meja-convcol", mat, origin=(cx, cy, 0))

    # barang di atas meja (tanpa collision)
    i = MeshBuilder()
    z = top_z
    i.box((cx - 0.2, cy - 0.05, z + 0.0125), (0.18, 0.25, 0.025), "red", rot=(0, 0, 12))   # buku angsuran
    i.box((cx - 0.2, cy - 0.05, z + 0.026), (0.16, 0.23, 0.003), "white", rot=(0, 0, 12))
    i.limb((cx - 0.08, cy - 0.12, z + 0.006), (cx - 0.02, cy + 0.04, z + 0.006), 0.005, 0.005,
           "black", segments=6, smooth=False)                                             # pulpen
    for gx, gy in ((0.25, -0.15), (0.32, 0.12), (-0.38, 0.17)):
        i.cylinder((cx + gx, cy + gy, z + 0.045), 0.03, 0.09, "glass", segments=10,
                   radius_top=0.034)
        i.cylinder((cx + gx, cy + gy, z + 0.035), 0.027, 0.065, "wood_dark", segments=10)  # teh
    i.sphere((cx + 0.05, cy + 0.15, z + 0.07), (0.075, 0.075, 0.07), "plastic_white",
             segments=12, rings=8)                                                        # teko
    i.limb((cx + 0.12, cy + 0.15, z + 0.06), (cx + 0.2, cy + 0.15, z + 0.12), 0.015, 0.009,
           "plastic_white", segments=6)
    i.sphere((cx + 0.05, cy + 0.15, z + 0.14), 0.025, "red", segments=8, rings=6)
    i.cylinder((cx + 0.3, cy - 0.12 + 0.12, z + 0.008), 0.11, 0.016, "white", segments=14)  # piring
    for k, (gx, gy) in enumerate(((0.27, -0.02), (0.33, 0.02), (0.3, 0.05))):
        i.sphere((cx + gx, cy + gy, z + 0.035), (0.04, 0.025, 0.02), "gold", segments=8, rings=5,
                 rot=(0, 0, k * 50))                                                      # gorengan
    items = i.to_object("Meja_Items", mat, origin=(cx, cy, top_z))
    return [meja, items]


def build_bench(mat):
    x0, x1 = X0 + 0.05, X0 + 0.55
    y0, y1 = 0.2, 1.9
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    b = MeshBuilder(bevel=FURNITURE_BEVEL)
    b.box_minmax((x0, y0, 0.42), (x1, y1, 0.46), "wood")
    for y in (y0 + 0.05, y1 - 0.05):
        for x in (x0 + 0.05, x1 - 0.05):
            b.box((x, y, 0.21), (0.05, 0.05, 0.42), "wood_dark")
        b.box((x0 + 0.03, y, 0.68), (0.05, 0.05, 0.5), "wood_dark")     # tiang sandaran
        b.box((cx, y, 0.62), (x1 - x0, 0.05, 0.04), "wood_dark")         # sandaran tangan
    for z in (0.62, 0.82):
        b.box((x0 + 0.03, cy, z), (0.03, y1 - y0 - 0.1, 0.1), "wood")
    b.box((cx + 0.02, cy, 0.48), (0.4, y1 - y0 - 0.2, 0.04), "hijab_dark")  # bantal duduk
    return b.to_object("Bench-convcol", mat, origin=(cx, cy, 0))


def build_bufet(mat):
    x0, x1 = 0.5, 2.5
    y0, y1 = Y1 - 0.45, Y1 - 0.01
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    b = MeshBuilder(bevel=FURNITURE_BEVEL)
    b.box_minmax((x0, y0, 0.06), (x1, y1, 0.8), "wood_dark")
    b.box_minmax((x0 - 0.02, y0 - 0.02, 0.8), (x1 + 0.02, y1, 0.83), "wood")
    for x in (x0 + 0.06, x1 - 0.06):
        for y in (y0 + 0.06, y1 - 0.06):
            b.box((x, y, 0.03), (0.05, 0.05, 0.06), "wood_dark")
    dw = (x1 - x0 - 0.08) / 3
    for k in range(3):
        dx = x0 + 0.04 + dw * (k + 0.5)
        b.box((dx, y0 - 0.008, 0.42), (dw - 0.04, 0.02, 0.6), "wood_light")
        b.sphere((dx + (dw / 2 - 0.08) * (1 if k % 2 else -1), y0 - 0.025, 0.45), 0.018, "gold",
                 segments=8, rings=6)
    # TV tabung + taplak
    tz = 0.83
    b.box((1.2, cy, tz + 0.003), (0.8, 0.4, 0.006), "white")
    b.box((1.2, cy + 0.03, tz + 0.235), (0.62, 0.4, 0.46), "grey")
    b.box((1.2, cy + 0.18, tz + 0.2), (0.4, 0.2, 0.36), "grey")
    b.box((1.2, y0 + 0.015, tz + 0.25), (0.46, 0.01, 0.34), "screen")
    b.box((1.43, y0 + 0.015, tz + 0.07), (0.1, 0.012, 0.04), "black")
    # vas bunga
    b.cylinder((2.15, cy, tz + 0.1), 0.06, 0.2, "pot", segments=10, radius_top=0.045, smooth=True)
    for k, (ox, oz) in enumerate(((-0.05, 0.28), (0.05, 0.3), (0.0, 0.36), (0.07, 0.24))):
        b.sphere((2.15 + ox, cy, tz + oz), (0.06, 0.05, 0.07), "plant" if k % 2 else "plant_dark",
                 segments=12, rings=8)
    return b.to_object("Bufet-convcol", mat, origin=(cx, cy, 0))


def build_dispenser(mat):
    cx, cy = X0 + 0.35, Y1 - 0.25
    b = MeshBuilder(bevel=FURNITURE_BEVEL)
    b.box((cx, cy, 0.45), (0.32, 0.32, 0.9), "plastic_white")
    b.box((cx, cy - 0.165, 0.68), (0.24, 0.01, 0.2), "grey")
    for dx, col in ((-0.05, "galon"), (0.05, "red")):
        b.box((cx + dx, cy - 0.18, 0.72), (0.035, 0.03, 0.05), col)
    b.box((cx, cy - 0.15, 0.5), (0.22, 0.04, 0.02), "grey")       # tatakan gelas
    b.cylinder((cx, cy, 0.925), 0.05, 0.05, "galon", segments=10)
    b.cylinder((cx, cy, 1.175), 0.14, 0.45, "galon", segments=14, smooth=True)
    b.sphere((cx, cy, 1.40), (0.14, 0.14, 0.04), "galon", segments=14, rings=6)
    return b.to_object("Dispenser-convcol", mat, origin=(cx, cy, 0))


def build_fan(mat):
    cx, cy = 2.55, 1.0
    yaw = -125.0   # menghadap ke tengah ruangan
    b = MeshBuilder(bevel=FURNITURE_BEVEL)
    b.cylinder((cx, cy, 0.02), 0.17, 0.04, "black", segments=14)
    b.cylinder((cx, cy, 0.55), 0.018, 1.0, "metal", segments=8)
    b.sphere((cx, cy, 1.08), (0.07, 0.09, 0.07), "plastic_white", segments=10, rings=8,
             rot=(0, 0, yaw))
    a = math.radians(yaw)
    fx, fy = cx - math.sin(a) * 0.1, cy + math.cos(a) * 0.1
    b.cylinder((fx, fy, 1.08), 0.2, 0.08, "metal", segments=16, rot=(90, 0, yaw))
    b.cylinder((fx - math.sin(a) * 0.045, fy + math.cos(a) * 0.045, 1.08), 0.045, 0.02, "galon",
               segments=10, rot=(90, 0, yaw))
    return b.to_object("Fan-convcol", mat, origin=(cx, cy, 0))


def build_plant(mat):
    cx, cy = 2.75, 2.22
    b = MeshBuilder(bevel=FURNITURE_BEVEL)
    b.cylinder((cx, cy, 0.17), 0.14, 0.34, "pot", segments=12, radius_top=0.18)
    b.cylinder((cx, cy, 0.335), 0.165, 0.01, "wood_dark", segments=12)
    for k, (ox, oy, oz, r) in enumerate(((0, 0, 0.6, 0.2), (0.12, -0.05, 0.48, 0.14),
                                         (-0.1, 0.06, 0.5, 0.15), (0.03, -0.1, 0.78, 0.13),
                                         (-0.06, 0.08, 0.82, 0.11))):
        b.sphere((cx + ox, cy + oy, oz), (r, r, r * 1.2), "plant" if k % 2 == 0 else "plant_dark",
                 segments=12, rings=8)
    return b.to_object("Plant-convcol", mat, origin=(cx, cy, 0))


def build_decor(mat):
    b = MeshBuilder()
    wy = Y1 - 0.012
    # jam dinding
    b.cylinder((1.9, wy, 2.15), 0.155, 0.025, "black", segments=16, rot=(90, 0, 0))
    b.cylinder((1.9, wy - 0.008, 2.15), 0.14, 0.025, "white", segments=16, rot=(90, 0, 0))
    b.box((1.9, wy - 0.025, 2.19), (0.012, 0.006, 0.09), "black")
    b.box((1.93, wy - 0.025, 2.15), (0.07, 0.006, 0.012), "black")
    # kalender
    b.box((0.25, wy, 1.6), (0.32, 0.01, 0.46), "white")
    b.box((0.25, wy - 0.003, 1.79), (0.32, 0.012, 0.1), "red")
    for r in range(4):
        b.box((0.25, wy - 0.006, 1.66 - r * 0.07), (0.26, 0.006, 0.012), "grey")
    # lukisan pemandangan di dinding kiri
    wx = X0 + 0.012
    b.box((wx, 1.05, 1.65), (0.02, 0.72, 0.52), "gold")
    b.box((wx + 0.005, 1.05, 1.68), (0.02, 0.62, 0.36), "sky")
    b.box((wx + 0.007, 1.05, 1.52), (0.02, 0.62, 0.14), "plant")
    b.sphere((wx + 0.01, 0.9, 1.6), (0.012, 0.22, 0.12), "plant_dark", segments=8, rings=5)
    b.sphere((wx + 0.012, 1.25, 1.78), (0.01, 0.04, 0.04), "yellow", segments=8, rings=5)
    # keset di depan pintu
    b.box((X0 + 0.25, (DOOR_Y[0] + DOOR_Y[1]) / 2, 0.006), (0.4, 0.7, 0.012), "red")
    return b.to_object("Decor", mat)


def main():
    scene.reset()
    mat = scene.palette_material()
    col = scene.collection("Room_RuangTamu")
    objs = [build_floor(mat), build_walls(mat), build_door(mat), build_curtains(mat),
            build_tikar(mat), *build_meja(mat), build_bench(mat), build_bufet(mat),
            build_dispenser(mat), build_fan(mat), build_plant(mat), build_decor(mat)]
    for o in objs:
        for c in o.users_collection:
            c.objects.unlink(o)
        col.objects.link(o)

    scene.export_glb(objs, MODELS / "environment" / "room_ruang_tamu.glb")
    scene.save_blend(ASSETS / "blend" / "environment" / "room_ruang_tamu.blend")

    # preview: ruangan saja, lalu dengan karakter untuk cek skala
    out = PREVIEWS / "models"
    scene.iso_camera((0, 0.2, 0.9), 8.5)
    scene.render_preview(out / "room_ruang_tamu.png", (1400, 1000))

    woman = MODELS / "characters" / "woman.glb"
    if woman.exists():
        bpy.ops.import_scene.gltf(filepath=str(woman))
        arm = next(o for o in bpy.context.selected_objects if o.type == "ARMATURE")
        arm.location = (-0.35, 0.55, 0)
        arm.rotation_euler = (0, 0, math.radians(200))
        sit = bpy.data.actions.get("Sit_Emok")
        if sit:
            ad = arm.animation_data or arm.animation_data_create()
            ad.action = sit
            if sit.slots:
                ad.action_slot = sit.slots[0]
            bpy.context.scene.frame_set(0)
        scene.render_preview(out / "room_ruang_tamu_scale.png", (1400, 1000))


if __name__ == "__main__":
    main()
