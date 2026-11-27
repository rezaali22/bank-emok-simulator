"""Karakter utama realistis: petugas lapangan Bank Emok (perempuan, rambut kuncir kuda).

Tubuh, kulit, mata, alis, rambut, pakaian & sepatu dari MPFB/MakeHuman (aset CC0, lihat bemok/mpfb_loader.py).
Wajah dibentuk dengan target MakeHuman (FACE), kulit diberi riasan natural (bibir, pipi).
Seragam agak longgar: kemeja kerah lengan panjang dikeluarkan (atasan male_casualsuit03) + celana bahan lurus
(bawahan male_elegantsuit01), sepatu pantofel hitam. Warna seragam lewat UNIFORM_RGB / TROUSERS_RGB.
Animasi Idle / Walk / Sit_Emok dibuat procedural untuk rig `game_engine` (nama tulang gaya UE).

Output: assets/models/characters/woman_realistic.glb (+ preview di docs/images/models/).
Jalankan: tools/blender/build.sh character_human
"""
import math
import sys
from importlib import import_module
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bemok import ASSETS, MODELS, PREVIEWS, ROOT, mpfb_loader, rig, scene  # noqa: E402

NAME = "WomanRealistic"
OUT = MODELS / "characters" / "woman_realistic.glb"
WORK = ROOT / "tools" / "cache" / "character"
FPS = 30

# Perempuan Asia Tenggara ±25 tahun, ±1.55 m (gender 0 = perempuan pada MakeHuman)
MACRO = {"gender": 0.0, "age": 0.5, "muscle": 0.45, "weight": 0.55, "proportions": 0.65, "height": 0.52,
         "cupsize": 0.45, "firmness": 0.5, "race": {"asian": 0.6, "caucasian": 0.25, "african": 0.15}}
# Wajah: target MakeHuman (bobot 0..1) di atas MACRO. "lr:" = kiri & kanan.
# Oval, mata besar berkelopak lipat, hidung kecil, bibir penuh, dagu kecil.
FACE = {"lr:eye-scale-incr": 0.35, "lr:eye-height2-incr": 0.4, "lr:eye-epicanthus-in": 0.4, "lr:eye-eyefold-up": 0.5,
        "mouth-upperlip-volume-incr": 0.3, "mouth-lowerlip-volume-incr": 0.45, "mouth-cupidsbow-incr": 0.5,
        "nose-point-width-decr": 0.2, "nose-scale-horiz-decr": 0.15, "head-oval": 0.6, "chin-width-decr": 0.3}
EYEBROWS = "eyebrow008"           # aset alis MakeHuman (001..012): tebal natural
EYELASHES = "eyelashes02"
BROW_RGB = (0.20, 0.15, 0.12)     # alis cokelat tua (sRGB; None = asli)
IRIS_RGB = (0.30, 0.19, 0.12)     # iris cokelat tua (aset brown agak kemerahan)
HAIR = "ponytail01"               # aset rambut MakeHuman: kuncir kuda (rapi untuk petugas, tidak menabrak bahu)
HAIR_RGB = (0.11, 0.08, 0.065)    # hitam kecokelatan (sRGB)
SHIRT = "male_casualsuit03"       # kemeja kerah lengan panjang, potongan lurus & dikeluarkan (longgar)
TROUSERS = "male_elegantsuit01"   # celana bahan kaki lurus (lebih longgar dari jeans/legging)
SHOES = "shoes03"                 # pantofel hitam
UNIFORM_RGB = (0.30, 0.50, 0.48)  # kemeja seragam hijau toska (warna papan Bank Emok, sRGB)
TROUSERS_RGB = (0.15, 0.16, 0.20) # abu arang (sRGB)
SKIN_TONE = (0.98, 0.9, 0.84)     # pengali warna kulit: kuning langsat
# Riasan di atlas kulit young_lightskinned_female_diffuse3 (2048 px, wajah diputar 90°; x, y dari kiri-atas)
LIP_BOX = (1815, 1000, 1925, 1110)          # kotak bibir; piksel bibir dipilih dari kemerahan (r - g)
LIP_MUL = (0.95, 0.70, 0.76)                # pengali warna bibir: merah muda alami
BLUSH = (((1785, 935), 55.0), ((1785, 1140), 55.0))   # pipi: (pusat, jari-jari px)
BLUSH_MUL = (1.0, 0.92, 0.92)
JOINTS = {"l_eye": "joint-l-eye", "r_eye": "joint-r-eye", "mouth": "joint-mouth", "jaw": "joint-jaw",
          "neck": "joint-neck", "head": "joint-head", "head2": "joint-head-2"}


def D(*parts):
    return str(mpfb_loader.data_dir(*parts))


def srgb_to_linear(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


# ------------------------------------------------------------------ tubuh & aset MakeHuman
def _face_targets():
    """FACE -> [(nama target MakeHuman, bobot)]; kunci "lr:x" = l-x dan r-x."""
    out = []
    for name, w in FACE.items():
        out += [(f"{s}-{name[3:]}", w) for s in "lr"] if name.startswith("lr:") else [(name, w)]
    return out


def build_body(svc):
    hs, ts, es = svc.HumanService, svc.TargetService, svc.ExportService
    body = hs.create_human(macro_detail_dict=MACRO)
    for name, w in _face_targets():
        path = ts.target_full_path(name)
        if path is None:
            raise RuntimeError(f"target MakeHuman tidak ada: {name}")
        ts.load_target(body, path, weight=w)
    ts.bake_targets(body)
    hs.add_builtin_rig(body, "game_engine", import_weights=True)
    hs.set_character_skin(D("skins", "young_asian_female", "young_asian_female.mhmat"), body,
                          skin_type="GAMEENGINE", material_instances=False)
    assets = [
        (D("eyes", "high-poly", "high-poly.mhclo"), "Eyes"),
        (D("eyebrows", EYEBROWS, f"{EYEBROWS}.mhclo"), "Eyebrows"),
        (D("eyelashes", EYELASHES, f"{EYELASHES}.mhclo"), "Eyelashes"),
        (D("hair", HAIR, f"{HAIR}.mhclo"), "Hair"),
        (D("clothes", SHIRT, f"{SHIRT}.mhclo"), "Clothes"),
        (D("clothes", TROUSERS, f"{TROUSERS}.mhclo"), "Clothes"),
        (D("clothes", SHOES, f"{SHOES}.mhclo"), "Clothes"),
    ]
    for path, kind in assets:
        hs.add_mhclo_asset(path, body, asset_type=kind, subdiv_levels=0, material_type="GAMEENGINE")
    joints = {k: _group_center(body, g) for k, g in JOINTS.items()}
    es.bake_modifiers_remove_helpers(body, bake_masks=True, remove_helpers=True)
    arm = body.parent
    return body, arm, joints


def _group_center(obj, group):
    gi = obj.vertex_groups[group].index
    pts = [obj.matrix_world @ v.co for v in obj.data.vertices if any(g.group == gi and g.weight > 0.5 for g in v.groups)]
    return sum(pts, Vector()) / len(pts)


def children(arm):
    return [o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm]


def split_outfit(arm, pelvis_z):
    """Kemeja (SHIRT) tanpa jeans-nya, celana (TROUSERS) tanpa jas/kemeja/dasi: pisahkan per pulau mesh."""
    for obj in children(arm):
        n = obj.name.lower()
        if SHIRT in n:
            _keep_islands(obj, lambda c: c.z > pelvis_z - 0.05)
        elif TROUSERS in n:
            _keep_islands(obj, lambda c: c.z < pelvis_z + 0.05)


def tuck_under(inner, outer, gap=0.008):
    """Bagian `inner` (pinggang celana bahan yang tinggi) yang tertutup `outer` (kemeja dikeluarkan) ditarik
    ke sisi dalam kemeja, supaya tidak menembus keluar sebagai bercak gelap (juga saat badan bergerak).
    Tertutup = titik kemeja terdekat setinggi vertex itu (bukan di ujung bawah kemeja, di atasnya)."""
    dg = bpy.context.evaluated_depsgraph_get()
    tree = BVHTree.FromObject(outer, dg)
    Mo, Mi = outer.matrix_world, inner.matrix_world
    Moi, Mii = Mo.inverted(), Mi.inverted()
    n = 0
    for v in inner.data.vertices:
        p = Mi @ v.co
        hit, nrm, _, dist = tree.find_nearest(Moi @ p)
        if hit is None or dist > 0.05:
            continue
        q = Mo @ hit
        nw = (Mo.to_3x3() @ nrm).normalized()
        if abs(q.z - p.z) > 0.012 or (p - q).dot(nw) < -gap:
            continue  # di bawah ujung kemeja, atau sudah cukup di dalam
        v.co = Mii @ (q - nw * gap)
        n += 1
    inner.data.update()
    print(f"[manusia] {inner.name}: {n} vertex diselipkan ke dalam {outer.name}")


def _keep_islands(obj, keep):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    seen, kill = set(), []
    for v in bm.verts:
        if v.index in seen:
            continue
        stack, island = [v], []
        seen.add(v.index)
        while stack:
            cur = stack.pop()
            island.append(cur)
            for e in cur.link_edges:
                o = e.other_vert(cur)
                if o.index not in seen:
                    seen.add(o.index)
                    stack.append(o)
        c = sum((obj.matrix_world @ x.co for x in island), Vector()) / len(island)
        if not keep(c):
            kill += island
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    bm.to_mesh(obj.data)
    bm.free()
    print(f"[manusia] {obj.name}: {len(obj.data.vertices)} vertex setelah dipisah")


# ------------------------------------------------------------------ material
def parse_mhmat(path):
    d = {}
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if line and not line.startswith(("#", "//")):
            k, _, v = line.partition(" ")
            d[k] = v.strip()
    return d


def pbr_material(name, diffuse, normal=None, rough=0.6, alpha=False, double_sided=False):
    """Principled BSDF sederhana yang diekspor glTF apa adanya (albedo, alpha, normal, roughness)."""
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = rough
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(diffuse), check_existing=True)
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if alpha:
        nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
        mat.surface_render_method = "BLENDED"
    if normal:
        nt_ = nt.nodes.new("ShaderNodeTexImage")
        nt_.image = bpy.data.images.load(str(normal), check_existing=True)
        nt_.image.colorspace_settings.name = "Non-Color"
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(nt_.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    mat.use_backface_culling = not double_sided
    return mat


def remove_cornea(obj):
    """Kornea mata MakeHuman = lapisan luar transparan (UV di lingkaran pojok kanan-bawah tekstur). Tanpa
    alpha ia menutupi iris sehingga mata tampak hitam; dibuang, kilau basah dari roughness rendah bola mata."""
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    uv = bm.loops.layers.uv.active
    kill = []
    for f in bm.faces:
        c = sum((lp[uv].uv for lp in f.loops), Vector((0.0, 0.0))) / len(f.loops)
        if c.x > 0.82 and c.y < 0.18:
            kill.append(f)
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    bm.to_mesh(obj.data)
    bm.free()
    print(f"[manusia] kornea dibuang: {len(kill)} face")


def rebuild_materials(arm):
    """Ganti material MPFB (node group, tidak terbaca eksporter glTF) dengan Principled dari .mhmat."""
    table = [  # (potongan nama objek, mhmat, warna pengganti, roughness, alpha)
        ("eyebrow", D("eyebrows", EYEBROWS, f"{EYEBROWS}.mhmat"), BROW_RGB, 0.7, True),
        ("eyelash", D("eyelashes", EYELASHES, f"{EYELASHES}.mhmat"), None, 0.7, True),
        ("high-poly", D("eyes", "materials", "brown.mhmat"), None, 0.15, False),
        (HAIR, D("hair", HAIR, f"{HAIR}.mhmat"), HAIR_RGB, 0.45, True),
        (SHIRT, D("clothes", SHIRT, f"{SHIRT}.mhmat"), UNIFORM_RGB, 0.8, False),
        (TROUSERS, D("clothes", TROUSERS, f"{TROUSERS}.mhmat"), TROUSERS_RGB, 0.85, False),
        (SHOES, D("clothes", SHOES, f"{SHOES}.mhmat"), None, 0.4, False),
    ]
    # nama material tetap (dipakai Godot: player.gd mengatur transparansi rambut, smoke test)
    names = {HAIR: "M_Rambut", SHIRT: "M_Seragam", TROUSERS: "M_Celana"}
    for obj in children(arm):
        n = obj.name.lower()
        row = next((r for r in table if r[0] in n), None)
        if row is None:  # tubuh
            mh = D("skins", "young_asian_female", "young_asian_female.mhmat")
            diff = Path(mh).parent / parse_mhmat(mh)["diffuseTexture"]
            diff = tint_image(diff, SKIN_TONE, WORK / "skin_diffuse.png", size=2048, multiply=True, edit=makeup)
            mat = pbr_material("M_Kulit", diff, rough=0.52)
        else:
            key, mh, rgb, rough, alpha = row
            info = parse_mhmat(mh)
            folder = Path(mh).parent
            diff = folder / info["diffuseTexture"]
            if key == "high-poly":
                remove_cornea(obj)
                diff = tint_image(diff, None, WORK / "eye_diffuse.png", edit=iris_color)
            if key == "eyebrow" and rgb:  # helai alis abu -> cokelat tua (kali, detail helai tetap)
                diff = tint_image(diff, (rgb[0] * 2.2, rgb[1] * 2.2, rgb[2] * 2.2), WORK / "eyebrow_diffuse.png",
                                  multiply=True)
            elif rgb:
                # kain seragam polos: motif garis kemeja asli (garis terang di kain gelap) dihapus total,
                # lipatan tetap dari normal map & geometri; rambut tetap berhelai
                contrast = {SHIRT: 0.0, TROUSERS: 0.25, HAIR: 0.9}.get(key, 0.35)
                diff = tint_image(diff, rgb, WORK / f"{key}_diffuse.png", size=1024, contrast=contrast)
            nrm = folder / info["normalmapTexture"] if "normalmapTexture" in info else None
            mat = pbr_material(names.get(key, f"M_{key}"), diff, nrm, rough, alpha, double_sided=alpha)
        obj.data.materials.clear()
        obj.data.materials.append(mat)


def tint_image(src, rgb, dst, size=None, multiply=False, contrast=1.0, edit=None):
    """Ganti warna: luminansi gambar asli x warna target (pola & lipatan tetap).
    multiply=True: warna asli x rgb (untuk menggelapkan kulit tanpa menghilangkan detail warnanya).
    edit(px): ubah piksel (h, w, 4) baris ATAS dulu, nilai sRGB 0..1 (riasan, warna iris)."""
    img = bpy.data.images.load(str(src))
    if size and img.size[0] > size:
        img.scale(size, size)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    if multiply:
        px[:, :3] = np.clip(px[:, :3] * np.array(rgb, np.float32), 0.0, 1.0)
    elif rgb is not None:
        lum = px[:, :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        opaque = px[:, 3] > 0.5  # rata-rata dari piksel terlihat saja (tekstur ber-alpha: alis)
        mean = lum[opaque].mean() if opaque.any() else lum.mean()
        lum = 1.0 + (lum / max(mean, 1e-4) - 1.0) * contrast
        px[:, :3] = np.clip(np.outer(lum, rgb), 0.0, 1.0)
    if edit is not None:
        top = px.reshape(h, w, 4)[::-1].copy()
        edit(top)
        px = top[::-1].reshape(-1, 4)
    out = bpy.data.images.new(dst.stem, w, h, alpha=True)
    out.pixels.foreach_set(px.ravel())
    dst.parent.mkdir(parents=True, exist_ok=True)
    out.filepath_raw = str(dst)
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(img)
    return dst


def makeup(px):
    """Riasan natural di atlas kulit: bibir merah muda (piksel bibir = kemerahan r-g tinggi di LIP_BOX),
    rona pipi lembut. Koordinat untuk atlas 2048 px; diskalakan bila ukurannya lain."""
    k = px.shape[1] / 2048.0
    x0, y0, x1, y1 = (int(round(c * k)) for c in LIP_BOX)
    box = px[y0:y1, x0:x1]
    red = (box[..., 0] - box[..., 1]) * 255.0
    m = np.clip((red - 60.0) / 25.0, 0.0, 1.0)
    m = m * m * (3 - 2 * m)
    yy, xx = np.mgrid[0:y1 - y0, 0:x1 - x0]
    edge = np.minimum(np.minimum(xx, x1 - x0 - 1 - xx), np.minimum(yy, y1 - y0 - 1 - yy))
    m *= np.clip(edge / (8.0 * k), 0.0, 1.0)
    box[..., :3] *= 1.0 + (np.array(LIP_MUL, np.float32) - 1.0) * m[..., None]
    yy, xx = np.mgrid[0:px.shape[0], 0:px.shape[1]]
    for (cx, cy), r in BLUSH:
        g = np.exp(-(((xx - cx * k) ** 2 + (yy - cy * k) ** 2) / (r * k) ** 2))[..., None] * 0.6
        px[..., :3] *= 1.0 + (np.array(BLUSH_MUL, np.float32) - 1.0) * g


def iris_color(px):
    """Iris aset MakeHuman `brown` agak kemerahan -> cokelat tua (sklera & urat tidak diubah)."""
    rgb = px[..., :3]
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    m = np.clip((sat - 0.12) / 0.1, 0.0, 1.0) * np.clip((0.5 - lum) / 0.12, 0.0, 1.0)
    target = np.array(IRIS_RGB, np.float32) * (lum / 0.2)[..., None] ** 0.9
    px[..., :3] = rgb * (1 - m[..., None]) + np.clip(target, 0, 1) * m[..., None]


def limit_textures(max_size=1024, skin_size=2048):
    for img in bpy.data.images:
        if img.size[0] == 0:
            continue
        lim = skin_size if "young_asian" in img.name.lower() else max_size
        if img.size[0] > lim:
            img.scale(lim, int(img.size[1] * lim / img.size[0]))


# ------------------------------------------------------------------ animasi (rig game_engine)
def rx(v, deg):
    return Matrix.Rotation(math.radians(deg), 3, "X") @ Vector(v)


def pose(arm, pelvis_dz=0.0, lean=0.0, nod=0.0, l_leg=0.0, l_knee=3.0, l_foot=0.0, r_leg=0.0, r_knee=3.0,
         r_foot=0.0, l_arm=0.0, l_elbow=12.0, r_arm=0.0, r_elbow=12.0, sit=False, breathe=0.0,
         pelvis_dx=0.0, pelvis_yaw=0.0, pelvis_roll=0.0, thorax_yaw=0.0, l_clav=0.0, r_clav=0.0):
    """Pose dari sudut sederhana (derajat). leg/arm positif = ke depan; knee/elbow = tekuk.

    Gerak tubuh saat melangkah (semua 0 = pose tegak simetris):
      pelvis_dx    geser panggul ke samping (m, +X = kiri) menuju kaki tumpu
      pelvis_yaw   putar panggul mengelilingi sumbu tegak (+ = sisi kiri mundur)
      pelvis_roll  miring panggul (+ = sisi kiri turun)
      thorax_yaw   putar dada (dunia), biasanya berlawanan panggul; kepala tetap menghadap depan
      l/r_clav     tulang selangka maju (+) / mundur (-) mengikuti ayunan lengan
    """
    pb = arm.pose.bones["pelvis"]
    m = pb.matrix.copy()
    m.translation.z += pelvis_dz
    m.translation.x += pelvis_dx
    pb.matrix = m
    rig._update()
    up = Vector((0, 0, 1))
    rig.turn(arm, "pelvis", (0, 1, 0), pelvis_roll)
    rig.turn(arm, "pelvis", up, pelvis_yaw)
    rig.aim(arm, "spine_01", rx(up, lean * 0.4))
    rig.aim(arm, "spine_02", rx(up, lean * 0.7 - breathe))
    rig.aim(arm, "spine_03", rx(up, lean + breathe))
    # pilinan tulang belakang terutama di ruas dada (seperti anatomi aslinya), hampir tidak di pinggang:
    # tepi bawah baju (ikut spine_01) tetap sejajar pinggang celana (ikut panggul), tidak membuka celah
    twist = thorax_yaw - pelvis_yaw
    for bone, k in (("spine_01", 0.05), ("spine_02", 0.4), ("spine_03", 0.55)):
        rig.turn(arm, bone, up, twist * k)
        rig.turn(arm, bone, (0, 1, 0), -pelvis_roll * k)
    rig.aim(arm, "neck_01", rx(up, lean * 0.5 + nod * 0.4))
    rig.aim(arm, "head", rx(up, nod))
    rig.turn(arm, "neck_01", up, -thorax_yaw * 0.6)  # pandangan tetap lurus ke depan
    rig.turn(arm, "head", up, -thorax_yaw * 0.4)
    for s, x, c in (("l", 1, l_clav), ("r", -1, r_clav)):
        # selangka maju = ujung bahu bergerak ke depan (-Y): putar arah sekarang (sudah ikut pilinan dada)
        d = Matrix.Rotation(math.radians(-c * x), 3, "Z") @ rig.bone_dir(arm, f"clavicle_{s}")
        d.z += math.sin(math.radians(0.04 * c * c))  # bahu sedikit naik saat maju/mundur penuh (mulus di 0)
        rig.aim(arm, f"clavicle_{s}", d)
    if sit:
        for s, x in (("l", 1), ("r", -1)):
            # bersila: paha ke depan-samping, betis menyilang ke dalam, telapak tangan di lutut
            rig.aim(arm, f"thigh_{s}", Vector((0.62 * x, -0.78, -0.08)))
            rig.aim(arm, f"calf_{s}", Vector((-0.86 * x, 0.12 if x > 0 else 0.22, -0.12)))
            rig.aim(arm, f"foot_{s}", Vector((-0.5 * x, -0.3, -0.6)))
            rig.aim(arm, f"upperarm_{s}", Vector((0.25 * x, -0.45, -0.86)))
            rig.aim(arm, f"lowerarm_{s}", Vector((0.25 * x, -0.95, -0.2)))
        return
    down = Vector((0, 0, -1))
    for s, x, leg, knee, foot, a, el in (("l", 1, l_leg, l_knee, l_foot, l_arm, l_elbow),
                                         ("r", -1, r_leg, r_knee, r_foot, r_arm, r_elbow)):
        thigh = rx(Vector((0.03 * x, 0, -1)), -leg)
        rig.aim(arm, f"thigh_{s}", thigh)
        rig.aim(arm, f"calf_{s}", rx(thigh, knee))
        rest = rig.rest_dir(arm, f"foot_{s}")
        rig.aim(arm, f"foot_{s}", rx(Vector((rest.x, rest.y, rest.z)), -foot))
        upper = rx(Vector((0.17 * x, 0.02, -1)).normalized(), -a)
        rig.aim(arm, f"upperarm_{s}", upper)
        rig.aim(arm, f"lowerarm_{s}", rx(upper, -el))
        rig.aim(arm, f"hand_{s}", rx(upper, -el - 4))
    del down


def body_sway(p, P, T, R, D, C, lag=0.03):
    """Gerak tubuh per fase langkah p (0 = tumit kiri menapak, kaki kiri di depan).

    Panggul berputar mengikuti kaki depan (P°), dada berputar berlawanan (T°) & sedikit tertinggal,
    panggul sisi kaki ayun turun (R°) & berat badan bergeser ke kaki tumpu (D m), selangka maju-mundur
    bersama lengan (C°). Semua sinus murni: mulus & menyambung di ujung siklus."""
    c = math.cos(2 * math.pi * p)
    cl = math.cos(2 * math.pi * (p - lag))
    s = math.sin(2 * math.pi * p)
    return dict(pelvis_yaw=-P * c, thorax_yaw=T * cl, pelvis_roll=-R * s, pelvis_dx=D * s,
                l_clav=-C * cl, r_clav=C * cl)


def cycle_frames(T):
    """Satu kunci per frame, siklus pas di frame utuh (tanpa pembulatan waktu kunci yang membuat
    gerak mempercepat/melambat tak teratur). Return (jumlah frame, durasi siklus sebenarnya)."""
    n = max(8, round(T * FPS))
    return n, n / FPS


def walk_keys(T):
    n, _ = cycle_frames(T)
    keys = []
    for i in range(n + 1):
        p = i / n

        def leg(ph):
            ph %= 1.0
            ang = 21 * math.cos(2 * math.pi * ph)
            knee = (4 + 14 * math.exp(-((ph - 0.12) / 0.08) ** 2) + 58 * math.exp(-((ph - 0.7) / 0.12) ** 2)
                    + 58 * math.exp(-((ph + 0.3) / 0.12) ** 2))
            foot = 12 * math.exp(-(min(ph, 1 - ph) / 0.07) ** 2) - 22 * math.exp(-((ph - 0.58) / 0.07) ** 2)
            return ang, knee, foot

        la, lk, lf = leg(p)
        ra, rk, rf = leg(p + 0.5)
        arm_c = math.cos(2 * math.pi * (p - 0.03))  # lengan sedikit tertinggal dari tubuh
        keys.append((1 + i, dict(
            pelvis_dz=-0.022 * math.cos(4 * math.pi * p) - 0.008, lean=4.0,
            l_leg=la, l_knee=lk, l_foot=lf, r_leg=ra, r_knee=rk, r_foot=rf,
            l_arm=-17 * arm_c, r_arm=17 * arm_c,
            # siku menekuk lebih saat lengan di depan; kurva mulus (bukan max(0, cos) yang bertekuk)
            l_elbow=15 + 12 * (0.5 + 0.5 * math.cos(2 * math.pi * (p - 0.56))),
            r_elbow=15 + 12 * (0.5 + 0.5 * math.cos(2 * math.pi * (p - 0.06))),
            **body_sway(p, P=5.0, T=6.0, R=3.0, D=0.015, C=4.0))))
    return keys


RUN_AMP = 30.0     # derajat ayunan paha saat lari kecil
RUN_FLIGHT = 1.3   # langkah lari lebih panjang dari tali busur ayunan kaki (fase melayang)


def run_keys(T):
    """Lari kecil (jog): ayunan paha lebih lebar, lutut menekuk tinggi saat mengayun, tubuh condong,
    lengan menekuk ±80° berayun kuat, panggul memantul dua kali per siklus, pilinan tubuh lebih besar."""
    n, _ = cycle_frames(T)
    keys = []
    for i in range(n + 1):
        p = i / n

        def leg(ph):
            ph %= 1.0
            ang = RUN_AMP * math.cos(2 * math.pi * ph) + 4
            knee = (22 + 18 * math.exp(-((ph - 0.1) / 0.07) ** 2) + 80 * math.exp(-((ph - 0.68) / 0.13) ** 2)
                    + 80 * math.exp(-((ph + 0.32) / 0.13) ** 2))
            foot = 10 * math.exp(-(min(ph, 1 - ph) / 0.06) ** 2) - 30 * math.exp(-((ph - 0.5) / 0.08) ** 2)
            return ang, knee, foot

        la, lk, lf = leg(p)
        ra, rk, rf = leg(p + 0.5)
        arm_c = math.cos(2 * math.pi * (p - 0.03))
        keys.append((1 + i, dict(
            pelvis_dz=0.025 * math.cos(4 * math.pi * p) - 0.035, lean=10.0, nod=-3.0,
            l_leg=la, l_knee=lk, l_foot=lf, r_leg=ra, r_knee=rk, r_foot=rf,
            l_arm=-30 * arm_c + 6, r_arm=30 * arm_c + 6,
            l_elbow=78 - 10 * arm_c, r_elbow=78 + 10 * arm_c,   # siku lebih menekuk saat lengan di depan
            **body_sway(p, P=7.0, T=10.0, R=4.0, D=0.01, C=7.0))))
    return keys


IDLE_POSE = dict(nod=-2.0, l_elbow=10, r_elbow=10)  # pose diam


def build_animations(arm, leg_len):
    _, T_walk = cycle_frames(1.1)
    rig.build_action(arm, "Idle", [(1 + round(t * 3.0 * FPS), dict(breathe=1.2 * math.sin(2 * math.pi * t), **IDLE_POSE))
                                   for t in np.linspace(0, 1, 7)], pose, FPS, location_bones=("pelvis",))
    rig.build_action(arm, "Walk", walk_keys(T_walk), pose, FPS, location_bones=("pelvis",))
    _, T_run = cycle_frames(0.72)
    rig.build_action(arm, "Run", run_keys(T_run), pose, FPS, location_bones=("pelvis",))
    rig.build_action(arm, "Sit_Emok", [(1, dict(sit=True, pelvis_dz=-leg_len * 0.92, lean=6.0, nod=-4.0)),
                                       (60, dict(sit=True, pelvis_dz=-leg_len * 0.92, lean=6.0, nod=-4.0, breathe=1.0)),
                                       (120, dict(sit=True, pelvis_dz=-leg_len * 0.92, lean=6.0, nod=-4.0))],
                     pose, FPS, location_bones=("pelvis",))
    step = 2 * leg_len * math.sin(math.radians(21))
    print(f"[manusia] kecepatan jalan animasi ±{2 * step / T_walk:.2f} m/s")
    run_step = 2 * leg_len * math.sin(math.radians(RUN_AMP)) * RUN_FLIGHT
    print(f"[manusia] kecepatan lari animasi ±{2 * run_step / T_run:.2f} m/s")


# ------------------------------------------------------------------ main
def main():
    scene.reset(FPS)
    WORK.mkdir(parents=True, exist_ok=True)
    svc = import_module(mpfb_loader.load().__name__ + ".services")
    body, arm, _joints = build_body(svc)
    arm.name = NAME
    pelvis_z = (arm.matrix_world @ arm.data.bones["pelvis"].head_local).z
    leg_len = pelvis_z - (arm.matrix_world @ arm.data.bones["foot_l"].head_local).z
    split_outfit(arm, pelvis_z)
    outfit = {k: next(o for o in children(arm) if k in o.name.lower()) for k in (SHIRT, TROUSERS)}
    tuck_under(outfit[TROUSERS], outfit[SHIRT])
    rebuild_materials(arm)
    limit_textures()
    for pb in arm.pose.bones:
        pb.rotation_mode = "QUATERNION"
    build_animations(arm, leg_len)

    meshes = children(arm)
    total = sum(len(o.data.vertices) for o in meshes)
    height = max((o.matrix_world @ Vector(c)).z for o in meshes for c in o.bound_box)
    print(f"[manusia] {len(meshes)} mesh, {total} vertex, tinggi {height:.2f} m, tulang {len(arm.data.bones)}")
    scene.export_glb([arm, *meshes], OUT, animations=True)
    scene.save_blend(ASSETS / "blend" / "characters" / "woman_realistic.blend")

    img = PREVIEWS / "models"
    setup_eevee()
    rig.preview_action(arm, bpy.data.actions["Idle"], 1)
    cam = scene.iso_camera((0, 0, 0.85), 2.0, yaw=20, pitch=6)
    bpy.context.scene.camera = cam
    render(img / "woman_realistic_front.png")
    for yaw, out in ((80, "woman_realistic_side.png"), (160, "woman_realistic_back.png")):
        bpy.context.scene.camera = scene.iso_camera((0, 0, 1.2), 0.9, yaw=yaw, pitch=4, name=f"Cam{yaw}")
        render(img / out, (700, 700))
    cam_face = scene.iso_camera((0, 0, 1.38), 0.5, yaw=15, pitch=4, name="CamFace")
    bpy.context.scene.camera = cam_face
    render(img / "woman_realistic_face.png", (700, 700))
    bpy.context.scene.camera = cam
    for act_name, frame, out in (("Walk", 9, "woman_realistic_walk.png"), ("Run", 5, "woman_realistic_run.png"),
                                 ("Sit_Emok", 1, "woman_realistic_sit.png")):
        rig.preview_action(arm, bpy.data.actions[act_name], frame)
        render(img / out)


def setup_eevee():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "AgX"
    world = bpy.data.worlds.new("Langit")
    sc.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.42, 0.5, 0.6, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.8
    sun = bpy.data.lights.new("Matahari", "SUN")
    sun.energy = 3.5
    sun.angle = math.radians(3)
    o = bpy.data.objects.new("Matahari", sun)
    sc.collection.objects.link(o)
    o.rotation_euler = (math.radians(50), 0, math.radians(-30))


def render(path, res=(700, 900)):
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = str(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.render.render(write_still=True)
    print(f"[manusia] preview {path}")


if __name__ == "__main__":
    main()
