"""Karakter utama realistis: petugas Bank Emok berhijab.

Tubuh, kulit, mata, alis, pakaian & sepatu dari MPFB/MakeHuman (aset CC0, lihat bemok/mpfb_loader.py).
Hijab & khimar dibuat di sini dari geometri kepala/bahu tubuh itu sendiri, kain jersey Poly Haven (CC0).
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bemok import ASSETS, MODELS, PREVIEWS, ROOT, mpfb_loader, rig, scene  # noqa: E402

sys.path.insert(0, str(ROOT / "tools" / "textures"))
import fetch_polyhaven  # noqa: E402

NAME = "WomanRealistic"
OUT = MODELS / "characters" / "woman_realistic.glb"
WORK = ROOT / "tools" / "cache" / "character"
FPS = 30

# Perempuan Asia ±25 tahun, ±1.55 m (gender 0 = perempuan pada MakeHuman)
MACRO = {"gender": 0.0, "age": 0.5, "muscle": 0.45, "weight": 0.55, "proportions": 0.65, "height": 0.52,
         "cupsize": 0.45, "firmness": 0.5, "race": {"asian": 0.9, "caucasian": 0.07, "african": 0.03}}
HIJAB_RGB = (0.85, 0.42, 0.50)    # merah muda (sRGB)
TUNIC_RGB = (0.18, 0.56, 0.51)    # toska seragam Bank Emok (sRGB)
TROUSERS_RGB = (0.17, 0.20, 0.31) # navy (sRGB)
SKIN_TONE = (0.9, 0.78, 0.66)     # pengali warna kulit: sawo matang
JOINTS = {"l_eye": "joint-l-eye", "r_eye": "joint-r-eye", "mouth": "joint-mouth", "jaw": "joint-jaw",
          "neck": "joint-neck", "head": "joint-head", "head2": "joint-head-2"}


def D(*parts):
    return str(mpfb_loader.data_dir(*parts))


def srgb_to_linear(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


# ------------------------------------------------------------------ tubuh & aset MakeHuman
def build_body(svc):
    hs, ts, es = svc.HumanService, svc.TargetService, svc.ExportService
    body = hs.create_human(macro_detail_dict=MACRO)
    ts.bake_targets(body)
    hs.add_builtin_rig(body, "game_engine", import_weights=True)
    hs.set_character_skin(D("skins", "young_asian_female", "young_asian_female.mhmat"), body,
                          skin_type="GAMEENGINE", material_instances=False)
    assets = [
        (D("eyes", "high-poly", "high-poly.mhclo"), "Eyes"),
        (D("eyebrows", "eyebrow010", "eyebrow010.mhclo"), "Eyebrows"),
        (D("eyelashes", "eyelashes02", "eyelashes02.mhclo"), "Eyelashes"),
        (D("clothes", "female_elegantsuit01", "female_elegantsuit01.mhclo"), "Clothes"),
        (D("clothes", "female_casualsuit01", "female_casualsuit01.mhclo"), "Clothes"),
        (D("clothes", "shoes05", "shoes05.mhclo"), "Clothes"),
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
    """Blus (elegantsuit) tanpa rok, celana (casualsuit) tanpa kaos: pisahkan per pulau mesh."""
    for obj in children(arm):
        n = obj.name.lower()
        if "elegantsuit" in n:
            _keep_islands(obj, lambda c: c.z > pelvis_z - 0.05)
        elif "casualsuit" in n:
            _keep_islands(obj, lambda c: c.z < pelvis_z + 0.05)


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


# ------------------------------------------------------------------ hijab (jilbab instan)
ARM_BONES = ("lowerarm", "hand", "thumb", "index", "middle", "ring", "pinky")


def _surface_points(objs, max_x):
    """Titik permukaan tubuh + blus yang harus ditutup hijab: sampai selebar bahu, tanpa lengan bawah & tangan."""
    pts = []
    for obj in objs:
        arm_groups = {g.index for g in obj.vertex_groups if g.name.startswith(ARM_BONES)}
        W = obj.matrix_world
        for v in obj.data.vertices:
            co = W @ v.co
            if abs(co.x) < max_x and not any(g.group in arm_groups and g.weight > 0.15 for g in v.groups):
                pts.append(co)
    return np.array(pts)


def make_hijab(body, arm, J, fabric):
    """Satu kain dari ubun-ubun sampai dada: cincin mengikuti penampang kepala, dari rahang ke bawah
    hanya boleh melebar (kain jatuh, tidak menempel leher), bukaan wajah oval dahi-dagu."""
    blouse = [o for o in children(arm) if "elegantsuit" in o.name.lower()]
    shoulder_x = abs((arm.matrix_world @ arm.data.bones["upperarm_l"].head_local).x) + 0.06
    P = _surface_points([body, *blouse], shoulder_x)
    eye = (J["l_eye"] + J["r_eye"]) / 2
    mouth = J["mouth"]
    crown = float(P[:, 2].max())
    jaw_z = mouth.z - 0.035
    bottom = J["neck"].z - 0.34
    seg = 64
    # cincin rapat di ubun-ubun (bentuk kepala bulat), lalu merata ke bawah
    zs = [crown - (crown - jaw_z) * (t * t * 0.55 + t * 0.45) for t in np.linspace(0.04, 1.0, 26)]
    zs += list(np.linspace(jaw_z, bottom, 15))[1:]
    head_band = P[np.abs(P[:, 2] - eye.z) < 0.03]
    head_cy = float((head_band[:, 1].min() + head_band[:, 1].max()) / 2)
    body_cy = J["neck"].y
    face_top, face_bot = eye.z + 0.045, mouth.z - 0.042   # dahi .. tepat di bawah dagu
    face_cz, face_az = (face_top + face_bot) / 2, (face_top - face_bot) / 2
    face_ax = 0.062
    rings, prev = [], None
    for k, z in enumerate(zs):
        band = P[np.abs(P[:, 2] - z) < 0.008]
        if len(band) < 8:
            band = P[np.abs(P[:, 2] - z) < 0.02]
        head = z > jaw_z
        cy = head_cy if head else body_cy
        rel = band[:, :2] - np.array([0.0, cy])
        r = np.array([float((rel @ np.array([math.cos(t), math.sin(t)])).max())
                      for t in np.linspace(0, 2 * math.pi, seg, endpoint=False)])
        r = np.convolve(np.r_[r[-3:], r, r[:3]], np.ones(7) / 7, mode="valid")
        r = r + (0.012 if head else 0.014)
        if head:  # sanggul di belakang kepala
            t = np.linspace(0, 2 * math.pi, seg, endpoint=False)
            r = r + 0.03 * np.exp(-((t - math.pi / 2) / 0.6) ** 2) * math.exp(-((z - (eye.z - 0.01)) / 0.05) ** 2)
        elif prev is not None:
            r = np.maximum(r, prev[0])
        rings.append((r, cy, z))
        prev = (r, cy)
    verts, faces = [], []
    for r, cy, z in rings:
        u = min(1.0, max(0.0, (jaw_z - z) / (jaw_z - bottom)))  # 0 di rahang, 1 di ujung bawah
        for i in range(seg):
            t = 2 * math.pi * i / seg
            # lipatan kain makin dalam ke bawah; ujung bawah melengkung (samping naik, belakang sedikit)
            rr = r[i] + u * u * (0.01 + 0.018 * u) * (math.sin(7 * t + 1.3) + 0.5 * math.sin(11 * t + 0.4))
            lift = u * u * (0.12 * math.cos(t) ** 2 + 0.05 * max(0.0, math.sin(t)))
            verts.append((math.cos(t) * rr, cy + math.sin(t) * rr, z + lift))
    top = len(verts)
    verts.append((0.0, head_cy, crown + 0.02))
    for i in range(seg):
        faces.append((top, i, (i + 1) % seg))
    for k in range(len(rings) - 1):
        for i in range(seg):
            j = (i + 1) % seg
            a0, a1, b0, b1 = k * seg + i, k * seg + j, (k + 1) * seg + i, (k + 1) * seg + j
            quad = (a0, b0, b1, a1)
            cen = sum((Vector(verts[q]) for q in quad), Vector()) / 4
            if cen.y < eye.y + 0.06 and (cen.x / face_ax) ** 2 + ((cen.z - face_cz) / face_az) ** 2 < 1.0:
                continue  # bukaan wajah
            faces.append(quad)
    me = bpy.data.meshes.new("Hijab")
    me.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    for v in bm.verts:
        if v.is_boundary and v.co.y < eye.y + 0.08 and v.co.z > bottom + 0.05:
            dx, dz = v.co.x / face_ax, (v.co.z - face_cz) / face_az
            k = math.hypot(dx, dz)
            if k > 1e-3:
                v.co.x, v.co.z = dx / k * face_ax, face_cz + dz / k * face_az
    bm.to_mesh(me)
    bm.free()
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            i, k = (vi % seg, vi // seg) if vi < top else (0, 0)
            uv.data[li].uv = (i / seg * 4.0, (crown - verts[vi][2]) * 2.5)
    obj = bpy.data.objects.new("Hijab", me)
    bpy.context.scene.collection.objects.link(obj)
    head_part = obj.vertex_groups.new(name="_kepala")
    head_part.add([v.index for v in me.vertices if v.co.z > jaw_z - 0.03], 1.0, "REPLACE")
    _finish_cloth(obj, body, arm, fabric, "_kepala")
    obj.vertex_groups.remove(obj.vertex_groups["_kepala"])
    # bobot menurut ketinggian: kepala -> leher -> dada
    groups = {n: obj.vertex_groups.new(name=n) for n in ("head", "neck_01", "spine_03", "spine_02")}
    neck_z = J["neck"].z
    for v in obj.data.vertices:
        z = (obj.matrix_world @ v.co).z
        # bukaan wajah (sampai bawah dagu) ikut kepala penuh; di bawahnya beralih ke leher lalu dada
        wh = min(1.0, max(0.0, (z - (face_bot - 0.07)) / 0.05))
        wn = (1 - wh) * min(1.0, max(0.0, (z - (neck_z - 0.1)) / 0.08))
        ws = 1.0 - wh - wn
        for n, w in (("head", wh), ("neck_01", wn), ("spine_03", ws * 0.75), ("spine_02", ws * 0.25)):
            if w > 1e-3:
                groups[n].add([v.index], w, "REPLACE")
    return obj


def _finish_cloth(obj, body, arm, fabric, shrink_group):
    """Bagian kepala tidak tembus tubuh, haluskan, beri tebal kain, ikat ke armature.
    (Shrinkwrap hanya di kepala: tubuh di bawah pakaian sudah dihapus MakeHuman, permukaannya bolong.)"""
    bpy.context.view_layer.objects.active = obj
    for o in bpy.context.view_layer.objects:
        o.select_set(o == obj)
    sw = obj.modifiers.new("Shrink", "SHRINKWRAP")
    sw.target = body
    sw.wrap_method = "NEAREST_SURFACEPOINT"
    sw.wrap_mode = "OUTSIDE"
    sw.offset = 0.006
    sw.vertex_group = shrink_group
    bpy.ops.object.modifier_apply(modifier=sw.name)
    sm = obj.modifiers.new("Smooth", "CORRECTIVE_SMOOTH")
    sm.iterations = 4
    sm.use_only_smooth = True
    bpy.ops.object.modifier_apply(modifier=sm.name)
    so = obj.modifiers.new("Tebal", "SOLIDIFY")
    so.thickness = 0.004
    so.offset = -1.0
    bpy.ops.object.modifier_apply(modifier=so.name)
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.parent = arm
    obj.matrix_parent_inverse = arm.matrix_world.inverted()
    obj.modifiers.new("Armature", "ARMATURE").object = arm
    obj.data.materials.clear()
    obj.data.materials.append(fabric)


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


def rebuild_materials(arm):
    """Ganti material MPFB (node group, tidak terbaca eksporter glTF) dengan Principled dari .mhmat."""
    table = [  # (potongan nama objek, mhmat, warna pengganti, roughness, alpha)
        ("eyebrow", D("eyebrows", "eyebrow010", "eyebrow010.mhmat"), None, 0.7, True),
        ("eyelash", D("eyelashes", "eyelashes02", "eyelashes02.mhmat"), None, 0.7, True),
        ("high-poly", D("eyes", "materials", "brown.mhmat"), None, 0.15, False),
        ("elegantsuit", D("clothes", "female_elegantsuit01", "female_elegantsuit01.mhmat"), TUNIC_RGB, 0.85, False),
        ("casualsuit", D("clothes", "female_casualsuit01", "female_casualsuit01.mhmat"), TROUSERS_RGB, 0.9, False),
        ("shoes05", D("clothes", "shoes05", "shoes05.mhmat"), None, 0.55, False),
    ]
    for obj in children(arm):
        if obj.name == "Hijab":
            continue
        n = obj.name.lower()
        row = next((r for r in table if r[0] in n), None)
        if row is None:  # tubuh
            mh = D("skins", "young_asian_female", "young_asian_female.mhmat")
            diff = Path(mh).parent / parse_mhmat(mh)["diffuseTexture"]
            diff = tint_image(diff, SKIN_TONE, WORK / "skin_diffuse.png", size=2048, multiply=True)
            mat = pbr_material("M_Kulit", diff, rough=0.52)
        else:
            key, mh, rgb, rough, alpha = row
            info = parse_mhmat(mh)
            folder = Path(mh).parent
            diff = folder / info["diffuseTexture"]
            if rgb:
                diff = tint_image(diff, rgb, WORK / f"{key}_diffuse.png", size=1024, contrast=0.35)
            nrm = folder / info["normalmapTexture"] if "normalmapTexture" in info else None
            mat = pbr_material(f"M_{key}", diff, nrm, rough, alpha, double_sided=alpha)
        obj.data.materials.clear()
        obj.data.materials.append(mat)


def fabric_material(name, rgb, tex_dir, scale):
    """Kain jersey: albedo kain asli (diwarnai), normal, roughness. Skala UV via node Mapping."""
    mat = bpy.data.materials.new(name)
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    uvm = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, 1.0)
    nt.links.new(uvm.outputs["UV"], mp.inputs["Vector"])
    tinted = tint_image(Path(tex_dir) / "diff.jpg", rgb, WORK / f"{name}_diff.png", size=512)
    for file, sock, color in ((tinted, "Base Color", True), (Path(tex_dir) / "rough.jpg", "Roughness", False),
                              (Path(tex_dir) / "nor_gl.jpg", None, False)):
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(file), check_existing=True)
        if not color:
            tex.image.colorspace_settings.name = "Non-Color"
        nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
        if sock:
            nt.links.new(tex.outputs["Color"], bsdf.inputs[sock])
        else:
            nm = nt.nodes.new("ShaderNodeNormalMap")
            nt.links.new(tex.outputs["Color"], nm.inputs["Color"])
            nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def tint_image(src, rgb, dst, size=None, multiply=False, contrast=1.0):
    """Ganti warna: luminansi gambar asli x warna target (pola & lipatan tetap).
    multiply=True: warna asli x rgb (untuk menggelapkan kulit tanpa menghilangkan detail warnanya)."""
    img = bpy.data.images.load(str(src))
    if size and img.size[0] > size:
        img.scale(size, size)
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    if multiply:
        px[:, :3] = np.clip(px[:, :3] * np.array(rgb, np.float32), 0.0, 1.0)
    else:
        lum = px[:, :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        lum = 1.0 + (lum / max(lum.mean(), 1e-4) - 1.0) * contrast
        px[:, :3] = np.clip(np.outer(lum, rgb), 0.0, 1.0)
    out = bpy.data.images.new(dst.stem, w, h, alpha=True)
    out.pixels.foreach_set(px.ravel())
    dst.parent.mkdir(parents=True, exist_ok=True)
    out.filepath_raw = str(dst)
    out.file_format = "PNG"
    out.save()
    bpy.data.images.remove(img)
    return dst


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
         r_foot=0.0, l_arm=0.0, l_elbow=12.0, r_arm=0.0, r_elbow=12.0, sit=False, breathe=0.0):
    """Pose dari sudut sederhana (derajat). leg/arm positif = ke depan; knee/elbow = tekuk."""
    pb = arm.pose.bones["pelvis"]
    m = pb.matrix.copy()
    m.translation.z += pelvis_dz
    pb.matrix = m
    rig._update()
    up = Vector((0, 0, 1))
    rig.aim(arm, "spine_01", rx(up, lean * 0.4))
    rig.aim(arm, "spine_02", rx(up, lean * 0.7 - breathe))
    rig.aim(arm, "spine_03", rx(up, lean + breathe))
    rig.aim(arm, "neck_01", rx(up, lean * 0.5 + nod * 0.4))
    rig.aim(arm, "head", rx(up, nod))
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


def walk_keys(T, n=12):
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
        keys.append((1 + round(p * T * FPS), dict(
            pelvis_dz=-0.022 * math.cos(4 * math.pi * p) - 0.008, lean=4.0,
            l_leg=la, l_knee=lk, l_foot=lf, r_leg=ra, r_knee=rk, r_foot=rf,
            l_arm=-17 * math.cos(2 * math.pi * p), r_arm=17 * math.cos(2 * math.pi * p),
            l_elbow=16 + 10 * max(0.0, math.cos(2 * math.pi * p + math.pi)),
            r_elbow=16 + 10 * max(0.0, math.cos(2 * math.pi * p)))))
    return keys


def build_animations(arm, leg_len):
    T_walk = 1.1
    rig.build_action(arm, "Idle", [(1 + round(t * 3.0 * FPS), dict(breathe=1.2 * math.sin(2 * math.pi * t), nod=-2.0,
                                                                   l_elbow=10, r_elbow=10))
                                   for t in np.linspace(0, 1, 7)], pose, FPS, location_bones=("pelvis",))
    rig.build_action(arm, "Walk", walk_keys(T_walk), pose, FPS, location_bones=("pelvis",))
    rig.build_action(arm, "Sit_Emok", [(1, dict(sit=True, pelvis_dz=-leg_len * 0.92, lean=6.0, nod=-4.0)),
                                       (60, dict(sit=True, pelvis_dz=-leg_len * 0.92, lean=6.0, nod=-4.0, breathe=1.0)),
                                       (120, dict(sit=True, pelvis_dz=-leg_len * 0.92, lean=6.0, nod=-4.0))],
                     pose, FPS, location_bones=("pelvis",))
    step = 2 * leg_len * math.sin(math.radians(21))
    print(f"[manusia] kecepatan jalan animasi ±{2 * step / T_walk:.2f} m/s")


# ------------------------------------------------------------------ main
def main():
    scene.reset(FPS)
    WORK.mkdir(parents=True, exist_ok=True)
    svc = import_module(mpfb_loader.load().__name__ + ".services")
    body, arm, J = build_body(svc)
    arm.name = NAME
    pelvis_z = (arm.matrix_world @ arm.data.bones["pelvis"].head_local).z
    leg_len = pelvis_z - (arm.matrix_world @ arm.data.bones["foot_l"].head_local).z
    split_outfit(arm, pelvis_z)
    rebuild_materials(arm)
    jersey = fetch_polyhaven.fetch("jersey_melange")
    make_hijab(body, arm, J, fabric_material("M_Hijab", HIJAB_RGB, jersey, 6.0))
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
    cam = scene.iso_camera((0, 0, 0.85), 2.0, yaw=20, pitch=6)
    bpy.context.scene.camera = cam
    render(img / "woman_realistic_front.png")
    cam_face = scene.iso_camera((0, 0, 1.38), 0.5, yaw=15, pitch=4, name="CamFace")
    bpy.context.scene.camera = cam_face
    render(img / "woman_realistic_face.png", (700, 700))
    bpy.context.scene.camera = cam
    for act_name, frame, out in (("Walk", 9, "woman_realistic_walk.png"), ("Sit_Emok", 1, "woman_realistic_sit.png")):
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
