"""Kendaraan dari model 3D sumber berlisensi CC BY 4.0, dikonversi ke format kendaraan game.

Model sumber: assets/source/<motor|mobil>/<nama>/scene.gltf (unduhan Sketchfab; tidak masuk git, kredit &
lisensinya di CREDITS.md dan assets/licenses/). Konfigurasi per kendaraan: bemok/vehicle_sources.py.

Hasilnya sama dengan motor buatan tools/blender/bemok/motor.py:
    material M_Motor (atlas warna) + M_Cat_Motor (cat bodi, warnanya dipilih per kendaraan di Godot)
    depan = +X, kiri = +Y, tanah z = 0, ukuran nyata (meter)
    motor: Bodi + Kemudi (anak Bodi, sumbu Z lokal = sumbu kemudi); mobil: Bodi saja

Langkah: import -> terapkan transform, putar menghadap +X -> skala ke ukuran asli -> warnai tiap face dengan sel
atlas (dari nama material, warna tekstur, atau aturan posisi; "-" = dibuang) -> gabung & las -> rapikan pulau warna
kecil (tulisan/logo di tekstur) -> pisahkan kemudi -> kurangi poligon -> UV ke atlas -> bagian tambahan.
Warna per face disimpan sebagai indeks material sementara (SW_<warna>) sampai akhir, sehingga pengurangan poligon
tidak mencampur warna.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

from . import ROOT, motor
from .mesh import MeshBuilder

PAINT = motor.PAINT
DROP = "-"
SWATCHES = [it[0] for row in motor.ATLAS for it in row] + [PAINT]
IDX = {n: i for i, n in enumerate(SWATCHES)}
FORWARD = {"+X": 0.0, "+Y": -90.0, "-X": 180.0, "-Y": 90.0}


def available(src):
    return (ROOT / src["path"]).exists()


# ---------------------------------------------------------------- import & normalisasi
def _import(path, forward):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    new = [o for o in bpy.data.objects if o not in before]
    R = Matrix.Rotation(math.radians(FORWARD[forward]), 4, "Z")
    meshes = [o for o in new if o.type == "MESH" and len(o.data.polygons)]
    for o in meshes:
        m = R @ o.matrix_world
        o.data = o.data.copy()
        o.data.transform(m)
        if m.determinant() < 0:  # objek dicermin: balik arah face agar normal tetap keluar
            bm = bmesh.new()
            bm.from_mesh(o.data)
            bmesh.ops.reverse_faces(bm, faces=bm.faces)
            bm.to_mesh(o.data)
            bm.free()
    for o in meshes:
        o.parent = None
        o.matrix_world = Matrix.Identity(4)
    for o in new:
        if o not in meshes:
            bpy.data.objects.remove(o)
    return meshes


def _co(o):
    a = np.empty(len(o.data.vertices) * 3)
    o.data.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


def _bbox(objs):
    c = np.concatenate([_co(o) for o in objs])
    return c.min(0), c.max(0)


def _transform(objs, M):
    for o in objs:
        o.data.transform(M)


def _normalize(objs, by, scale):
    """Skala ke ukuran asli, tanah z = 0. scale: ("tires", depan, belakang, R_depan, R_belakang) -> tengah jarak
    sumbu roda di x = 0 & kedua ban rata tanah; ("length", L) -> panjang total L, tengah kotak di x = 0."""
    if scale[0] == "tires":
        _, fname, rname, rf, rr = scale
        (fmn, fmx), (rmn, rmx) = _bbox([by[fname]]), _bbox([by[rname]])
        s = (rf * 2 / (fmx[2] - fmn[2]) + rr * 2 / (rmx[2] - rmn[2])) / 2
        fc, rc = (fmn + fmx) / 2, (rmn + rmx) / 2
        pitch = math.atan2(fmn[2] - rmn[2], fc[0] - rc[0])
        center = Vector(((fc[0] + rc[0]) / 2, (fc[1] + rc[1]) / 2, rmn[2]))
        M = Matrix.Rotation(pitch, 4, "Y") @ Matrix.Scale(s, 4) @ Matrix.Translation(-center)
    else:
        mn, mx = _bbox(objs)
        s = scale[1] / (mx[0] - mn[0])
        center = Vector(((mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2, mn[2]))
        M = Matrix.Scale(s, 4) @ Matrix.Translation(-center)
    _transform(objs, M)
    mn, _ = _bbox(objs)
    _transform(objs, Matrix.Translation((0.0, 0.0, -mn[2])))
    return s


# ---------------------------------------------------------------- warna per face
_PIX = {}


def _pixels(img, size=1024):
    """Piksel gambar (h, w, 4) float, diperkecil ke `size` (cukup untuk mengambil warna rata per face)."""
    if img.name not in _PIX:
        im = img.copy()
        if max(im.size) > size:
            im.scale(size, size)
        w, h = im.size
        a = np.empty(w * h * 4, np.float32)
        im.pixels.foreach_get(a)
        _PIX[img.name] = a.reshape(h, w, 4)
        bpy.data.images.remove(im)
    return _PIX[img.name]


def _to_srgb(c):
    c = np.clip(np.asarray(c, dtype=np.float64), 0.0, 1.0)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * np.power(c, 1 / 2.4) - 0.055)


def _base_image(mat):
    """(warna dasar sRGB, gambar tekstur warna dasar atau None)."""
    if mat is None or mat.node_tree is None:
        return np.array([0.5, 0.5, 0.5]), None
    b = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if b is None:
        return np.array([0.5, 0.5, 0.5]), None
    rgb = _to_srgb(b.inputs["Base Color"].default_value[:3])
    img = None
    node = b.inputs["Base Color"].links[0].from_node if b.inputs["Base Color"].links else None
    while node is not None and node.type != "TEX_IMAGE":
        nxt = next((i for i in node.inputs if i.links), None)
        node = nxt.links[0].from_node if nxt else None
    if node is not None and node.image is not None:
        img = node.image
    return rgb, img


def _face_uv(me):
    uvl = me.uv_layers.active or (me.uv_layers[0] if len(me.uv_layers) else None)
    if uvl is None:
        return None
    uv = np.empty(len(me.loops) * 2)
    uvl.data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    ls = np.empty(len(me.polygons), np.int64)
    lt = np.empty(len(me.polygons), np.int64)
    me.polygons.foreach_get("loop_start", ls)
    me.polygons.foreach_get("loop_total", lt)
    return np.add.reduceat(uv, ls, axis=0) / lt[:, None]


def _sample(img, uv):
    px = _pixels(img)
    h, w = px.shape[:2]
    x = np.clip(((uv[:, 0] % 1.0) * w).astype(np.int64), 0, w - 1)
    y = np.clip(((uv[:, 1] % 1.0) * h).astype(np.int64), 0, h - 1)
    return px[y, x]


def face_data(o, aux=None):
    """Data per face untuk fungsi pewarna: nama objek & material, warna (sRGB, tekstur x faktor), posisi,
    normal, luas, dan gambar tambahan `aux` {nama: nama gambar} (mis. peta kilap)."""
    me = o.data
    n = len(me.polygons)

    def arr(attr, k):
        a = np.empty(n * k)
        me.polygons.foreach_get(attr, a)
        return a.reshape(-1, k) if k > 1 else a

    mi = np.zeros(n, np.int32)
    me.polygons.foreach_get("material_index", mi)
    slots = [s.material for s in o.material_slots] or [None]
    mi = np.clip(mi, 0, len(slots) - 1)
    names = np.array([m.name if m else "" for m in slots], dtype=object)[mi]
    rgb = np.zeros((n, 3))
    uv = None
    for k, m in enumerate(slots):
        sel = mi == k
        if not sel.any():
            continue
        base, img = _base_image(m)
        rgb[sel] = base
        if img is not None:
            uv = _face_uv(me) if uv is None else uv
            if uv is not None:
                rgb[sel] = base * _sample(img, uv[sel])[:, :3]
    out = dict(n=n, obj=o.name, mat=names, rgb=rgb, ctr=arr("center", 3), nrm=arr("normal", 3), area=arr("area", 1),
               aux={})
    for key, img_name in (aux or {}).items():
        img = bpy.data.images.get(img_name)
        uv = _face_uv(me) if uv is None else uv
        out["aux"][key] = _sample(img, uv) if img is not None and uv is not None else np.zeros((n, 4))
    return out


def by_material(table, default="plastik", objects=None):
    """Pewarna: nama material -> warna; `objects` {nama objek: warna} menimpa per objek."""
    def fn(F):
        out = np.array([table.get(m, default) for m in F["mat"]], dtype=object)
        if objects and F["obj"] in objects:
            out[:] = objects[F["obj"]]
        return out
    return fn


def _sw_materials():
    return [bpy.data.materials.get("SW_" + n) or bpy.data.materials.new("SW_" + n) for n in SWATCHES]


def _apply_classes(o, cls):
    """Simpan warna per face sebagai indeks material SW_*, buang face berkelas DROP."""
    me = o.data
    idx = np.array([IDX.get(c, -1) if c != DROP else -1 for c in cls], dtype=np.int64)
    bad = [c for c in set(cls) if c != DROP and c not in IDX]
    if bad:
        raise KeyError(f"warna tidak dikenal: {bad}")
    me.materials.clear()
    for m in _sw_materials():
        me.materials.append(m)
    me.polygons.foreach_set("material_index", np.where(idx < 0, 0, idx).astype(np.int32))
    if (idx < 0).any():
        _delete_faces(o, idx < 0)


def _delete_faces(o, mask):
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.faces.ensure_lookup_table()
    kill = [bm.faces[i] for i in np.nonzero(mask)[0]]
    bmesh.ops.delete(bm, geom=kill, context="FACES")
    loose = [v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")
    bm.to_mesh(o.data)
    bm.free()


# ---------------------------------------------------------------- gabung, las, pulau, komponen
def _select_only(objs):
    bpy.context.view_layer.update()
    for o in bpy.context.view_layer.objects:
        if o is not None:
            o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def _join(objs, name):
    _select_only(objs)
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = o.data.name = name
    return o


def _clean(o, weld=2e-4):
    """Las verteks kembar (potongan antar-objek sumber), hapus normal kustom & atribut warna."""
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=weld)
    bm.to_mesh(o.data)
    bm.free()
    _select_only([o])
    try:
        bpy.ops.mesh.customdata_custom_splitnormals_clear()
    except RuntimeError:
        pass
    me = o.data
    for a in list(me.color_attributes):
        me.color_attributes.remove(a)
    while len(me.uv_layers) > 1:
        me.uv_layers.remove(me.uv_layers[-1])


def _face_classes(o):
    mi = np.zeros(len(o.data.polygons), np.int32)
    o.data.polygons.foreach_get("material_index", mi)
    return mi


def _edges_faces(me):
    """Pasangan face bertetangga (berbagi rusuk)."""
    nl = len(me.loops)
    le = np.empty(nl, np.int64)
    me.loops.foreach_get("edge_index", le)
    lt = np.empty(len(me.polygons), np.int64)
    me.polygons.foreach_get("loop_total", lt)
    lf = np.repeat(np.arange(len(me.polygons)), lt)
    order = np.argsort(le, kind="stable")
    le, lf = le[order], lf[order]
    same = le[1:] == le[:-1]
    return np.stack([lf[:-1][same], lf[1:][same]], 1)


def _labels(n, pairs):
    """Komponen terhubung (union-find numpy) dari pasangan indeks."""
    lab = np.arange(n)
    if len(pairs) == 0:
        return lab
    a, b = pairs[:, 0], pairs[:, 1]
    while True:
        ra, rb = lab[a], lab[b]
        if np.array_equal(ra, rb):
            break
        np.minimum.at(lab, ra, rb)
        np.minimum.at(lab, rb, ra)
        for _ in range(6):
            lab = lab[lab]
    while True:
        nxt = lab[lab]
        if np.array_equal(nxt, lab):
            return lab
        lab = nxt


def fill_islands(o, into, max_area, inside=None, max_extent=None):
    """Pulau kecil (luas < max_area, panjang < max_extent) berwarna selain `into` yang seluruh tepinya `into` ->
    `into`. Menghapus tulisan & logo yang tercetak di tekstur panel cat; list krom panjang tetap.
    inside: daftar warna yang boleh diubah (None = semua)."""
    me = o.data
    cls = _face_classes(o)
    target = IDX[into]
    pairs = _edges_faces(me)
    other = cls != target
    if inside is not None:
        other &= np.isin(cls, [IDX[c] for c in inside])
    keep = other[pairs[:, 0]] & other[pairs[:, 1]]
    lab = _labels(len(cls), pairs[keep])
    area = np.empty(len(cls))
    me.polygons.foreach_get("area", area)
    comp_area = np.bincount(lab, weights=area * other, minlength=len(cls))
    # tetangga pulau: harus semuanya `target`
    cross = pairs[other[pairs[:, 0]] != other[pairs[:, 1]]]
    inner = np.where(other[cross[:, 0]], cross[:, 0], cross[:, 1])
    outer = np.where(other[cross[:, 0]], cross[:, 1], cross[:, 0])
    bad = np.zeros(len(cls), bool)
    np.logical_or.at(bad, lab[inner], cls[outer] != target)
    touch = np.zeros(len(cls), bool)          # pulau tanpa tetangga sama sekali bukan "terkepung"
    touch[lab[inner]] = True
    small = other & (comp_area[lab] < max_area) & ~bad[lab] & touch[lab]
    if max_extent is not None:
        ctr = np.empty(len(cls) * 3)
        me.polygons.foreach_get("center", ctr)
        ctr = ctr.reshape(-1, 3)
        lo = np.full((len(cls), 3), np.inf)
        hi = np.full((len(cls), 3), -np.inf)
        np.minimum.at(lo, lab[other], ctr[other])
        np.maximum.at(hi, lab[other], ctr[other])
        ext = (hi - lo).max(1)
        small &= ext[lab] < max_extent
    cls[small] = target
    me.polygons.foreach_set("material_index", cls.astype(np.int32))
    return int(small.sum())


def components(o):
    """Bagian lepas (komponen terhubung) per face + statistik: (label per face, dict label -> (min, max, face))."""
    me = o.data
    pairs = _edges_faces(me)
    lab = _labels(len(me.polygons), pairs)
    ctr = np.empty(len(me.polygons) * 3)
    me.polygons.foreach_get("center", ctr)
    ctr = ctr.reshape(-1, 3)
    uniq, inv = np.unique(lab, return_inverse=True)
    mn = np.full((len(uniq), 3), np.inf)
    mx = np.full((len(uniq), 3), -np.inf)
    np.minimum.at(mn, inv, ctr)
    np.maximum.at(mx, inv, ctr)
    cnt = np.bincount(inv)
    return inv, mn, mx, cnt


def _split(o, mask, name):
    """Pisahkan face `mask` ke objek baru bernama `name`."""
    o2 = o.copy()
    o2.data = o.data.copy()
    bpy.context.scene.collection.objects.link(o2)
    o2.name = o2.data.name = name
    _delete_faces(o2, ~mask)
    _delete_faces(o, mask)
    return o2


def _decimate(o, tris):
    lt = np.empty(len(o.data.polygons), np.int64)
    o.data.polygons.foreach_get("loop_total", lt)
    n = int((lt - 2).sum())
    if n <= tris * 1.05:
        return n
    m = o.modifiers.new("Decimate", "DECIMATE")
    m.decimate_type = "COLLAPSE"
    m.ratio = tris / n
    m.use_collapse_triangulate = True
    _select_only([o])
    bpy.ops.object.modifier_apply(modifier=m.name)
    return tris


def _finalize(o, mats, sharp=35.0):
    """Indeks SW_* -> UV sel atlas + slot material (0 atlas, 1 cat)."""
    me = o.data
    mi = _face_classes(o)
    table = np.array([motor.swatch(s) for s in SWATCHES], dtype=np.float64)
    lt = np.empty(len(me.polygons), np.int64)
    me.polygons.foreach_get("loop_total", lt)
    if not len(me.uv_layers):
        me.uv_layers.new(name="UVMap")
    me.uv_layers[0].data.foreach_set("uv", table[np.repeat(mi, lt)][:, :2].ravel())
    me.materials.clear()
    for m in mats:
        me.materials.append(m)
    me.polygons.foreach_set("material_index", table[mi][:, 2].astype(np.int32))
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(sharp))
    me.validate(clean_customdata=False)


# ---------------------------------------------------------------- kemudi
def _steer_axis(src, body, info):
    """(titik pivot di z 0.8, sudut rake) dari as roda depan + rake/offset konfigurasi."""
    rake = math.radians(src["rake"])
    up = Vector((-math.sin(rake), 0.0, math.cos(rake)))
    fwd = Vector((math.cos(rake), 0.0, math.sin(rake)))
    axle = Vector(info["front_axle"])
    base = axle - fwd * src.get("offset", 0.03)
    head = base + up * ((0.8 - base.z) / up.z)
    return head, rake


def _attach_steer(body, steer, head, rake):
    steer.data.transform(Matrix.Translation(-head))
    steer.data.transform(Matrix.Rotation(rake, 4, "Y"))
    steer.location = head
    steer.rotation_mode = "XYZ"          # objek hasil impor glTF memakai quaternion: rotation_euler diabaikan
    steer.rotation_euler = (0.0, -rake, 0.0)
    steer.parent = body
    steer["rake"] = rake


# ---------------------------------------------------------------- build
def build(name, src, mats):
    """Bangun kendaraan dari sumbernya. Return (body, steer atau None, info)."""
    objs = _import(ROOT / src["path"], src["forward"])
    drop = src.get("drop", ())
    for o in [o for o in objs if any(o.name == d or o.name.startswith((d + ".", d + "_")) for d in drop)]:
        objs.remove(o)
        bpy.data.objects.remove(o)
    by = {o.name: o for o in objs}
    s = _normalize(objs, by, src["scale"])
    info = {"scale": s}
    if src["scale"][0] == "tires":
        for key, nm in (("front_axle", src["scale"][1]), ("rear_axle", src["scale"][2])):
            mn, mx = _bbox([by[nm]])
            info[key] = tuple((mn + mx) / 2)
    elif "tire_object" in src:  # satu objek berisi kedua ban: as = pusat kotak bagian x > 0 / x < 0
        co = _co(by[src["tire_object"]])
        for key, sel in (("front_axle", co[:, 0] > 0), ("rear_axle", co[:, 0] < 0)):
            info[key] = tuple((co[sel].min(0) + co[sel].max(0)) / 2)
    # warna per face + tanda kemudi per objek
    steer_names = set(src.get("steer_objects", ()))
    for o in objs:
        F = face_data(o, src.get("aux"))
        F["info"] = info
        _apply_classes(o, src["classify"](F))
        if src["kind"] == "motor":
            attr = o.data.attributes.new("kemudi", "INT", "FACE")
            attr.data.foreach_set("value", np.full(len(o.data.polygons), int(o.name in steer_names), np.int32))
    objs = [o for o in objs if len(o.data.polygons)]
    body = _join(objs, "Bodi")
    _clean(body, src.get("weld", 2e-4))
    for into, area, inside, extent in src.get("islands", ()):
        n = fill_islands(body, into, area, inside, extent)
        print(f"[kendaraan] {name}: {n} face pulau kecil -> {into}")
    steer = None
    if src["kind"] == "motor":
        mask = np.zeros(len(body.data.polygons), np.int32)
        body.data.attributes["kemudi"].data.foreach_get("value", mask)
        mask = mask.astype(bool)
        if "steer_parts" in src:
            inv, mn, mx, cnt = components(body)
            part = src["steer_parts"](mn, mx, cnt, info)
            mask |= part[inv]
        if "front_axle" not in info:
            info["front_axle"] = src["front_axle"]
        steer = _split(body, mask, "Kemudi")
        body.data.attributes.remove(body.data.attributes["kemudi"])
        steer.data.attributes.remove(steer.data.attributes["kemudi"])
    tb, ts = src["budget"]
    _decimate(body, tb)
    _finalize(body, mats, src.get("sharp", 35.0))
    if steer is not None:
        _decimate(steer, ts)
        _finalize(steer, mats, src.get("sharp", 35.0))
    for key, target in (("extra", body), ("extra_steer", steer)):
        if key in src and target is not None:   # bagian tambahan buatan sendiri (koordinat dunia)
            mb = MeshBuilder(swatch=motor.swatch)
            src[key](mb, info)
            add = mb.to_object("Tambahan", list(mats))
            _select_only([target, add])
            bpy.context.view_layer.objects.active = target
            bpy.ops.object.join()
    mn, mx = _bbox([body] + ([steer] if steer else []))
    tri = sum(len(o.data.polygons) for o in (body, steer) if o)
    if steer is not None:
        head, rake = _steer_axis(src, body, info)
        _attach_steer(body, steer, head, rake)
        info["rake"] = math.degrees(rake)
    body["vehicle_type"] = name
    print(f"[kendaraan] {name}: dari '{src['credit']['title']}', skala {s:.4f}, "
          f"ukuran {mx[0] - mn[0]:.2f} x {mx[1] - mn[1]:.2f} m, {tri} face")
    return body, steer, info
