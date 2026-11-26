"""Karakter utama: perempuan petugas lapangan Bank Emok.

Jalankan:  tools/blender/build.sh character_woman
Output  :  assets/models/characters/woman.glb  (mesh + armature + animasi)
           assets/blend/characters/woman.blend
           docs/images/models/woman_*.png      (preview)

Gaya: low-poly stylized, tinggi ±1.62 m, menghadap -Y (Godot: +Z).
Pakaian: hijab + khimar, tunik, celana panjang, sepatu flat, tas selempang.
Rig: rigid skinning (tiap bagian 100% ke satu tulang) - cukup untuk gaya low-poly.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bemok import ASSETS, MODELS, PREVIEWS, rig, scene  # noqa: E402
from bemok.mesh import MeshBuilder  # noqa: E402
from mathutils import Vector  # noqa: E402

NAME = "Woman"

# ---------------------------------------------------------------- skeleton
# (nama, head, tail, parent, connected)
BONES = [
    ("root", (0, 0, 0), (0, 0, 0.15), None, False),
    ("hips", (0, 0, 0.88), (0, 0, 1.02), "root", False),
    ("spine", (0, 0, 1.02), (0, 0, 1.18), "hips", True),
    ("chest", (0, 0, 1.18), (0, 0, 1.36), "spine", True),
    ("neck", (0, 0, 1.36), (0, 0, 1.44), "chest", True),
    ("head", (0, 0, 1.44), (0, 0, 1.66), "neck", True),
]
for s, x in (("L", 1), ("R", -1)):
    BONES += [
        (f"upper_arm.{s}", (0.19 * x, 0, 1.33), (0.23 * x, 0, 1.08), "chest", False),
        (f"forearm.{s}", (0.23 * x, 0, 1.08), (0.26 * x, -0.02, 0.86), f"upper_arm.{s}", True),
        (f"hand.{s}", (0.26 * x, -0.02, 0.86), (0.27 * x, -0.03, 0.74), f"forearm.{s}", True),
        (f"thigh.{s}", (0.09 * x, 0, 0.88), (0.095 * x, 0, 0.47), "hips", False),
        (f"shin.{s}", (0.095 * x, 0, 0.47), (0.10 * x, 0, 0.08), f"thigh.{s}", True),
        (f"foot.{s}", (0.10 * x, 0, 0.08), (0.10 * x, -0.13, 0.03), f"shin.{s}", True),
    ]

def build_mesh(mat):
    b = MeshBuilder(bevel=0.012)  # sepatu & tas membulat

    # --- hijab: bola kepala + volume belakang. Wajah = ellipsoid yang menonjol keluar
    #     dari hijab, sehingga garis potong hijab-wajah otomatis berbentuk oval.
    b.sphere((0, 0.02, 1.56), (0.122, 0.13, 0.14), "hijab", "head", segments=18, rings=14)
    b.sphere((0, 0.055, 1.565), (0.112, 0.105, 0.125), "hijab", "head", segments=14, rings=10)

    # --- wajah
    b.sphere((0, -0.04, 1.535), (0.088, 0.088, 0.105), "skin", "head", segments=16, rings=12)
    b.sphere((0, -0.125, 1.525), 0.011, "skin_shade", "head", segments=8, rings=6)      # hidung
    for x in (0.035, -0.035):
        b.sphere((x, -0.117, 1.548), (0.016, 0.008, 0.021), "eye", "head", segments=10, rings=6)
        b.box((x * 1.06, -0.108, 1.578), (0.034, 0.01, 0.008), "brow", "head",
              rot=(0, -10 if x > 0 else 10, 0))
        b.sphere((x * 1.72, -0.099, 1.512), (0.017, 0.006, 0.011), "blush", "head",
                 segments=8, rings=5)
    b.box((0, -0.117, 1.49), (0.028, 0.01, 0.008), "lip", "head")

    # khimar (kain yang menjuntai menutup bahu & dada)
    b.loft([
        (1.17, 0.238, 0.160, 0.02),
        (1.27, 0.262, 0.168, 0.02),
        (1.36, 0.250, 0.158, 0.015),
        (1.43, 0.158, 0.126, 0.012),
        (1.49, 0.085, 0.095, 0.01),
    ], "hijab", "chest", segments=18, cap_bottom=False, cap_top=False)
    b.loft([(1.165, 0.240, 0.162, 0.02), (1.175, 0.240, 0.162, 0.02)],
           "hijab_dark", "chest", segments=18, cap_bottom=False, cap_top=False)

    # --- torso (tunik), rigid per ketinggian
    def torso_group(z):
        return "chest" if z > 1.18 else ("spine" if z > 1.02 else "hips")
    b.loft([
        (0.76, 0.19, 0.122),
        (0.90, 0.175, 0.112),
        (1.02, 0.155, 0.10),
        (1.17, 0.142, 0.095),
        (1.30, 0.170, 0.112, -0.005),
        (1.40, 0.130, 0.090),
    ], "tunic", segments=14, group_fn=torso_group)
    b.loft([(0.755, 0.192, 0.124), (0.78, 0.192, 0.124)], "tunic_dark", "hips",
           segments=14, cap_bottom=True, cap_top=False)  # list bawah tunik

    # --- lengan
    for s, x in (("L", 1), ("R", -1)):
        sh = Vector((0.19 * x, 0, 1.33))
        el = Vector((0.23 * x, 0, 1.08))
        wr = Vector((0.26 * x, -0.02, 0.86))
        b.sphere(sh, 0.05, "tunic", f"upper_arm.{s}", segments=14, rings=10)
        b.limb(sh, el, 0.053, 0.045, "tunic", f"upper_arm.{s}", segments=14)
        b.sphere(el, 0.045, "tunic", f"forearm.{s}", segments=14, rings=10)
        b.limb(el, wr, 0.044, 0.039, "tunic", f"forearm.{s}", segments=14)
        b.limb(wr + (el - wr).normalized() * 0.02, wr, 0.042, 0.042, "tunic_dark",
               f"forearm.{s}", segments=14)  # manset
        b.sphere((0.268 * x, -0.027, 0.81), (0.03, 0.024, 0.052), "skin", f"hand.{s}",
                 segments=10, rings=8)

    # --- kaki (celana) & sepatu
    for s, x in (("L", 1), ("R", -1)):
        hp = Vector((0.09 * x, 0, 0.92))
        kn = Vector((0.095 * x, 0, 0.47))
        an = Vector((0.10 * x, 0, 0.09))
        b.limb(hp, kn, 0.085, 0.06, "trousers", f"thigh.{s}", segments=16)
        b.sphere(kn, 0.059, "trousers", f"shin.{s}", segments=16, rings=10)
        b.limb(kn, an, 0.058, 0.05, "trousers", f"shin.{s}", segments=16)
        b.sphere((0.10 * x, 0, 0.08), 0.038, "skin", f"foot.{s}", segments=8, rings=6)
        b.box((0.10 * x, -0.04, 0.035), (0.085, 0.2, 0.07), "shoes", f"foot.{s}")
        b.sphere((0.10 * x, -0.135, 0.035), (0.042, 0.04, 0.035), "shoes", f"foot.{s}",
                 segments=12, rings=8)

    # --- tas selempang (tali muncul dari bawah khimar ke pinggul kiri)
    b.limb((-0.07, -0.118, 1.20), (0.185, -0.03, 0.99), 0.013, 0.013, "bag", "spine",
           segments=6)
    b.box((0.205, -0.02, 0.92), (0.055, 0.17, 0.15), "bag", "hips")
    b.box((0.233, -0.02, 0.955), (0.01, 0.172, 0.08), "wood_dark", "hips")  # tutup tas

    return b.to_object(NAME + "_Mesh", mat)


# ---------------------------------------------------------------- poses
def pose_stand(arm, hips_dz=0.0, spine=0.0, nod=0.0,
               l_thigh=0.0, l_knee=0.0, l_foot=0.0, r_thigh=0.0, r_knee=0.0, r_foot=0.0,
               l_arm=0.0, l_elbow=8.0, r_arm=0.0, r_elbow=8.0):
    R = lambda b: rig.rest_dir(arm, b)  # noqa: E731
    arm.pose.bones["hips"].location = (0, hips_dz, 0)  # sumbu Y lokal hips = Z dunia
    rig._update()
    # tulang menghadap ke atas: condong ke depan = sudut negatif di swing()
    rig.aim(arm, "spine", rig.swing(R("spine"), -spine))
    rig.aim(arm, "head", rig.swing(R("head"), -nod))
    for s, th, kn, ft, ua, el in (("L", l_thigh, l_knee, l_foot, l_arm, l_elbow),
                                   ("R", r_thigh, r_knee, r_foot, r_arm, r_elbow)):
        rig.aim(arm, f"thigh.{s}", rig.swing(R(f"thigh.{s}"), th))
        rig.aim(arm, f"shin.{s}", rig.swing(R(f"shin.{s}"), th - kn))
        rig.aim(arm, f"foot.{s}", rig.swing(R(f"foot.{s}"), ft))
        rig.aim(arm, f"upper_arm.{s}", rig.swing(R(f"upper_arm.{s}"), ua))
        rig.aim(arm, f"forearm.{s}", rig.swing(R(f"forearm.{s}"), ua + el))


def pose_sit_emok(arm, lean=6.0, nod=0.0):
    """Duduk bersila (emok) di lantai; tangan di atas lutut."""
    arm.pose.bones["hips"].location = (0, -0.74, 0)
    rig._update()
    rig.aim(arm, "spine", rig.swing(rig.rest_dir(arm, "spine"), -lean))
    rig.aim(arm, "head", rig.swing(rig.rest_dir(arm, "head"), -nod))
    for s, x, front in (("L", 1, True), ("R", -1, False)):
        rig.aim(arm, f"thigh.{s}", (0.62 * x, -0.78, -0.06))
        shin = (-0.95 * x, 0.12, -0.03) if front else (-0.9 * x, 0.40, -0.16)
        rig.aim(arm, f"shin.{s}", shin)
        rig.aim(arm, f"foot.{s}", (-0.35 * x, -0.35, -0.85))
        rig.aim(arm, f"upper_arm.{s}", (0.22 * x, -0.32, -0.92))
        rig.aim(arm, f"forearm.{s}", (0.18 * x, -0.88, -0.44))


def walk_key(side_l=True, phase="contact"):
    a, b = ("l", "r") if side_l else ("r", "l")
    if phase == "contact":
        return {f"{a}_thigh": 24, f"{a}_knee": 4, f"{a}_foot": 14,
                f"{b}_thigh": -18, f"{b}_knee": 22, f"{b}_foot": -22,
                f"{a}_arm": -20, f"{a}_elbow": 10, f"{b}_arm": 20, f"{b}_elbow": 28,
                "hips_dz": -0.02, "spine": 3}
    return {f"{a}_thigh": 0, f"{a}_knee": 0, f"{a}_foot": 0,
            f"{b}_thigh": 18, f"{b}_knee": 58, f"{b}_foot": -10,
            f"{a}_arm": 0, f"{a}_elbow": 12, f"{b}_arm": 0, f"{b}_elbow": 12,
            "hips_dz": 0.015, "spine": 3}


ANIMS = {
    "Idle": (pose_stand, [
        (0, {}),
        (30, {"spine": -1.5, "nod": 3, "hips_dz": -0.004, "l_arm": 2, "r_arm": -2}),
        (60, {}),
    ]),
    "Walk": (pose_stand, [
        (0, walk_key(True, "contact")),
        (8, walk_key(True, "passing")),
        (16, walk_key(False, "contact")),
        (24, walk_key(False, "passing")),
        (32, walk_key(True, "contact")),
    ]),
    "Sit_Emok": (pose_sit_emok, [
        (0, {}),
        (40, {"lean": 9, "nod": 6}),
        (80, {}),
    ]),
}


def main():
    sc = scene.reset(fps=30)
    mat = scene.palette_material()
    arm = rig.create_armature(NAME, BONES)
    mesh = build_mesh(mat)
    rig.bind(mesh, arm)

    actions = {}
    for name, (fn, keys) in ANIMS.items():
        actions[name] = rig.build_action(arm, name, keys, fn, sc.render.fps)

    scene.export_glb([arm, mesh], MODELS / "characters" / "woman.glb", animations=True)
    scene.save_blend(ASSETS / "blend" / "characters" / "woman.blend")

    # preview
    out = PREVIEWS / "models"
    scene.iso_camera((0, 0, 0.85), 2.2)
    scene.render_preview(out / "woman_rest.png", (700, 900))
    for name, frame in (("Walk", 0), ("Sit_Emok", 0)):
        rig.preview_action(arm, actions[name], frame)
        scene.render_preview(out / f"woman_{name.lower()}.png", (700, 900))
    arm.animation_data.action = None
    rig.reset_pose(arm)
    cam = scene.iso_camera((0, 0, 1.5), 0.55, yaw=15, pitch=8, name="FaceCam")
    sc.camera = cam
    scene.render_preview(out / "woman_face.png", (600, 600))


if __name__ == "__main__":
    main()
