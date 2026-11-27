"""Hijab segi empat realistis untuk karakter MakeHuman (rig game_engine).

1. Kerudung kepala: cincin horizontal mengikuti penampang kepala (selimut cembung permukaan tubuh) dari
   ubun-ubun sampai bawah dagu. Di ketinggian wajah cincin dibiarkan terbuka di depan: ujung-ujungnya
   membentuk tepi bukaan wajah oval yang rapi (dahi -> pipi -> bawah dagu). Rapat di pipi, longgar di
   ubun-ubun (rambut), sanggul (cepol) di belakang; dari bawah dagu kain jatuh lurus (cincin hanya melebar).
2. Kain bahu-dada: dibentuk pada pose pakai (lengan turun seperti pose diam) mengikuti selimut bahu, dada,
   punggung & lengan atas, ujung depan lebih panjang; lipatan vertikal makin dalam ke ujung bawah, lalu
   didorong keluar dari tubuh/blus (tidak tembus).
3. Bentuk pose pakai dikembalikan ke pose istirahat (inverse linear blend skinning) memakai bobot tulang dari
   permukaan tubuh terdekat (dihaluskan), lalu diberi tebal kain.
"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

from . import rig

SEG = 84                  # vertex per cincin
TILE = 0.26               # m per ulangan tekstur kain (crepe georgette Poly Haven ±26 cm)
FRONT = -math.pi / 2      # sudut cincin yang menghadap depan (-Y)
HAND_BONES = ("hand", "thumb", "index", "middle", "ring", "pinky")
ARM_BONES = ("lowerarm",) + HAND_BONES
DRAPE_BONES = ("spine_02", "spine_03", "neck_01", "clavicle_l", "clavicle_r", "upperarm_l", "upperarm_r")
UPPERARM_TO_CLAVICLE = 0.85  # porsi bobot lengan atas pada kain yang dipindah ke selangka

FACE_HALF_W = 0.057       # setengah lebar bukaan wajah setinggi mata (m)
FACE_TOP = 0.043          # tepi kain di dahi, di atas garis mata (m)
CHIN = 0.047              # bawah dagu, di bawah sendi mulut (m)
# ujung bawah kain: sudut dari depan (rad) -> turun dari sendi bahu (m). Depan sampai dada, samping menutup bahu.
HEM_DROP = [(0.0, 0.13), (0.8, 0.13), (1.6, 0.11), (2.4, 0.11), (math.pi, 0.11)]
SLACK = 0.01              # kain bahu sedikit menjauh dari tubuh ke arah ujung bawah (m)
EDGE_GAP = 0.0015         # jarak tepi bukaan wajah dari kulit (m)
FOLD_DEPTH = 0.02         # kedalaman lipatan vertikal di ujung bawah kain (m), makin dangkal ke leher


def _smoothstep(e0, e1, x):
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def _coords(obj, depsgraph=None):
    """Koordinat dunia vertex (N x 3). depsgraph -> mesh terevaluasi (ikut pose armature)."""
    src = obj.evaluated_get(depsgraph) if depsgraph is not None else obj
    me = src.to_mesh() if depsgraph is not None else obj.data
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    if depsgraph is not None:
        src.to_mesh_clear()
    M = np.array(obj.matrix_world)
    return co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]


def _without_groups(obj, prefixes, thresh=0.15):
    idx = {g.index for g in obj.vertex_groups if g.name.startswith(prefixes)}
    keep = np.ones(len(obj.data.vertices), bool)
    for v in obj.data.vertices:
        if any(g.group in idx and g.weight > thresh for g in v.groups):
            keep[v.index] = False
    return keep


def _support(pts, cy, theta):
    """Jari-jari selimut cembung titik (x, y) terhadap sumbu (0, cy) ke arah sudut theta."""
    rel = pts[:, :2] - np.array([0.0, cy])
    return (rel @ np.stack([np.cos(theta), np.sin(theta)])).max(axis=0)


def _band(P, z, half=0.008):
    b = P[np.abs(P[:, 2] - z) < half]
    return b if len(b) >= 8 else P[np.abs(P[:, 2] - z) < 3 * half]


def _smooth_circ(r, k=3):
    return np.convolve(np.r_[r[-k:], r, r[:k]], np.ones(2 * k + 1) / (2 * k + 1), mode="valid")


GRID = np.linspace(FRONT, FRONT + 2 * math.pi, 4 * SEG, endpoint=False)


def _interp(r_grid, theta):
    return np.interp((theta - FRONT) % (2 * math.pi), GRID - FRONT, r_grid, period=2 * math.pi)


def flatten_ears(body, J):
    """Telinga ditekan ke kepala (seperti di balik kerudung sungguhan); tersembunyi hijab. Mencegah kerudung
    menggembung / tertembus telinga. Hanya sisi kepala di belakang mata, setinggi telinga."""
    eye = (J["l_eye"] + J["r_eye"]) / 2
    W = body.matrix_world
    Wi = W.inverted()
    n = 0
    for v in body.data.vertices:
        p = W @ v.co
        if eye.z - 0.08 < p.z < eye.z + 0.035 and eye.y + 0.025 < p.y < eye.y + 0.15 and abs(p.x) > 0.062:
            p.x = math.copysign(0.062 + (abs(p.x) - 0.062) * 0.12, p.x)
            v.co = Wi @ p
            n += 1
    body.data.update()
    print(f"[hijab] telinga diratakan: {n} vertex")


# ---------------------------------------------------------------- geometri awal
def _layout(P, Ppose, J, shoulder_z, torso_cy):
    """Cincin (list [(titik N+1 x 3, terbuka?)]) dari ubun-ubun sampai ujung bawah kain."""
    eye = (J["l_eye"] + J["r_eye"]) / 2
    mouth = J["mouth"]
    crown = float(P[:, 2].max())
    face_top = eye.z + FACE_TOP
    chin = mouth.z - CHIN
    z_pin = chin - 0.012
    hb = P[np.abs(P[:, 2] - eye.z) < 0.03]
    head_cy = float((hb[:, 1].min() + hb[:, 1].max()) / 2)

    def half_width(z):
        if z >= face_top or z <= chin:
            return 0.0
        if z > eye.z:  # dahi: busur membulat, sedikit meruncing di tengah
            return FACE_HALF_W * (1 - ((z - eye.z) / (face_top - eye.z)) ** 1.8) ** 0.6
        return FACE_HALF_W * (1 - ((eye.z - z) / (eye.z - chin)) ** 2.2) ** 0.5

    def offset(phi, z):
        """Jarak kain dari kulit: rapat di pipi, longgar di ubun-ubun & belakang (rambut), sanggul."""
        a = abs((phi + math.pi) % (2 * math.pi) - math.pi)          # 0 depan .. pi belakang
        face_lvl = _smoothstep(face_top + 0.035, face_top - 0.005, z) * _smoothstep(chin - 0.02, chin + 0.015, z)
        tight = 0.004 + 0.003 * _smoothstep(0.9, 1.8, a)   # belakang = `above`: tanpa undakan
        above = 0.007 if z > chin else 0.005
        bun = 0.022 * math.exp(-((a - math.pi) / 0.65) ** 2) * math.exp(-((z - (eye.z + 0.005)) / 0.045) ** 2)
        return above + (tight - above) * face_lvl + bun

    zs = [crown - (crown - face_top) * (t * t * 0.6 + t * 0.4) for t in np.linspace(0.06, 1.0, 14)]
    zs += list(np.arange(face_top - 0.004, chin + 0.002, -0.004))
    zs += list(np.linspace(chin, z_pin, 4))
    bases, cys, prev = [], [], None
    for z in zs:
        t = _smoothstep(chin, z_pin - 0.04, z)
        cy = head_cy + (torso_cy - head_cy) * (1 - t) if z < chin else head_cy
        base = _smooth_circ(_support(_band(P, z), cy, GRID), 8)
        prev = base  # di bawah dagu kain membungkus bawah dagu & leher rapat (dijepit peniti)
        bases.append(base)
        cys.append(cy)
    for _ in range(4):  # haluskan antar-cincin sampai leher (permukaan licin, tanpa riak/retakan)
        bases[1:-1] = [(bases[k - 1] + 2 * bases[k] + bases[k + 1]) / 4 for k in range(1, len(bases) - 1)]
    rings = []
    for z, cy, base in zip(zs, cys, bases):
        w = half_width(z)
        h = 0.0
        if w > 0:
            for _ in range(3):  # sudut bukaan: x = r sin(h) di jari-jari pipi
                rr = 0.5 * (_interp(base, np.array([FRONT + h]))[0] + _interp(base, np.array([FRONT - h]))[0])
                h = math.asin(min(0.999, w / max(rr, 1e-3)))
        th = FRONT + h + (2 * math.pi - 2 * h) * np.arange(SEG + 1) / SEG
        rb = _interp(base, th)
        off = np.array([offset(x - FRONT, z) for x in th])
        # tepi bukaan wajah menempel kulit: di samping (busur dari ujung cincin), dahi & bawah dagu (jarak z)
        phi = th - FRONT
        if h > 0:
            arc = np.minimum(phi - h, 2 * math.pi - h - phi) * rb
        else:
            front = np.abs((phi + math.pi) % (2 * math.pi) - math.pi) < 0.75
            dz = (z - face_top) if z > face_top else (chin - z)
            arc = np.where(front, max(dz, 0.0), 1.0)
        tight = np.array([_smoothstep(0.0, 0.014, a) for a in arc])
        r = rb + EDGE_GAP + (off - EDGE_GAP) * tight
        rings.append((np.stack([np.cos(th) * r, cy + np.sin(th) * r, np.full_like(th, z)], axis=1), h > 0))

    # kain bahu-dada: tiap kolom turun ke ujung bawahnya sendiri (depan lebih panjang)
    th = FRONT + 2 * math.pi * np.arange(SEG + 1) / SEG
    a = np.abs((th - FRONT + math.pi) % (2 * math.pi) - math.pi)
    a_key, d_key = zip(*HEM_DROP)
    z_hem = shoulder_z - np.interp(a, a_key, d_key)
    nj = int(math.ceil((z_pin - z_hem.min()) / 0.012))
    prev = rings[-1][0]
    prev_r = np.hypot(prev[:, 0], prev[:, 1] - torso_cy)
    zgrid = np.arange(z_hem.min() - 0.03, z_pin + 0.03, 0.01)
    rgrid = np.array([_smooth_circ(_support(_band(Ppose, z, 0.006), torso_cy, GRID), 4) for z in zgrid])
    for j in range(1, nj + 1):
        v = j / nj
        z = z_pin + (z_hem - z_pin) * v
        k = np.clip((z - zgrid[0]) / 0.01, 0, len(zgrid) - 1.001)
        k0 = k.astype(int)
        f = k - k0
        ext = np.array([(1 - f[i]) * _interp(rgrid[k0[i]], th[i:i + 1])[0] + f[i] * _interp(rgrid[k0[i] + 1], th[i:i + 1])[0]
                        for i in range(SEG + 1)])
        r = np.maximum(ext + 0.004, prev_r)
        prev_r = r
        r = r + SLACK * _smoothstep(0.1, 1.0, v)
        rings.append((np.stack([np.cos(th) * r, torso_cy + np.sin(th) * r, z], axis=1), v))
    top = np.array([0.0, head_cy, crown + 0.011])
    return rings, top, z_pin, len(zs), chin


def _mesh(rings, top):
    """Grid cincin -> mesh (UV dalam ulangan tekstur). Ujung cincin tertutup digabung (sambungan depan)."""
    n = SEG + 1
    verts = [tuple(top)] + [tuple(p) for ring, _ in rings for p in ring]
    faces, uvs = [], []
    col_v = np.zeros((len(rings), n))
    for k in range(1, len(rings)):
        d = np.linalg.norm(rings[k][0] - rings[k - 1][0], axis=1)
        col_v[k] = col_v[k - 1] + d / TILE
    arc = [np.r_[0.0, np.cumsum(np.linalg.norm(np.diff(ring, axis=0), axis=1))] / TILE for ring, _ in rings]
    for i in range(SEG):
        faces.append((0, 1 + i, 1 + i + 1))
        uvs.append(((arc[0][i] + arc[0][i + 1]) / 2, -0.02, arc[0][i], col_v[0][i], arc[0][i + 1], col_v[0][i + 1]))
    for k in range(len(rings) - 1):
        for i in range(SEG):
            a0, a1 = 1 + k * n + i, 1 + k * n + i + 1
            b0, b1 = 1 + (k + 1) * n + i, 1 + (k + 1) * n + i + 1
            faces.append((a0, b0, b1, a1))
            uvs.append((arc[k][i], col_v[k][i], arc[k + 1][i], col_v[k + 1][i],
                         arc[k + 1][i + 1], col_v[k + 1][i + 1], arc[k][i + 1], col_v[k][i + 1]))
    me = bpy.data.meshes.new("Hijab")
    me.from_pydata(verts, [], faces)
    th = FRONT + 2 * math.pi * np.arange(n) / SEG
    drape = [-1.0] + [float(v) if not isinstance(v, (bool, np.bool_)) else -1.0 for _, v in rings for _ in range(n)]
    me.attributes.new("drape_v", "FLOAT", "POINT").data.foreach_set("value", drape)
    me.attributes.new("theta", "FLOAT", "POINT").data.foreach_set("value", [0.0] + list(th) * len(rings))
    uv = me.uv_layers.new(name="UVMap")
    for poly, quv in zip(me.polygons, uvs):
        for j, li in enumerate(poly.loop_indices):
            uv.data[li].uv = (quv[2 * j], -quv[2 * j + 1])
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0004)
    bm.to_mesh(me)
    bm.free()
    return me


# ---------------------------------------------------------------- simulasi
def _push_out(co, mask, targets, dg, gap=0.004, rounds=2):
    """Vertex `mask` yang berada di dalam / terlalu dekat permukaan target (pose pakai) didorong keluar
    sepanjang normal permukaan terdekat sampai berjarak `gap`."""
    trees = [BVHTree.FromObject(t, dg) for t in targets]
    mats = [t.matrix_world for t in targets]
    co = co.copy()
    moved = 0
    for _ in range(rounds):
        for i in np.flatnonzero(mask):
            p = Vector(co[i])
            for tree, M in zip(trees, mats):
                hit = tree.find_nearest(M.inverted() @ p)
                if hit[0] is None:
                    continue
                q = M @ hit[0]
                n = (M.to_3x3() @ hit[1]).normalized()
                d = (p - q).dot(n)
                if d < gap:
                    p = p + n * (gap - d)
                    moved += 1
            co[i] = p
    print(f"[hijab] didorong keluar: {moved} kali")
    return co


def _folds(obj, co):
    """Lipatan vertikal kain bahu-dada: tonjolan/lekuk sepanjang normal, pola tak beraturan di sekeliling,
    nol di jepitan leher, terdalam di ujung bawah (ujung kain jadi bergelombang)."""
    me = obj.data
    n = len(me.vertices)
    v = np.empty(n, np.float32)
    th = np.empty(n, np.float32)
    me.attributes["drape_v"].data.foreach_get("value", v)
    me.attributes["theta"].data.foreach_get("value", th)
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()
    nrm = np.empty(n * 3, np.float32)
    me.vertex_normals.foreach_get("vector", nrm)
    nrm = nrm.reshape(-1, 3)
    vv = np.clip(v, 0.0, 1.0)  # lipatan sedikit menyerong ke bawah, tidak lurus sempurna
    pattern = (0.6 * np.sin(9 * th + 0.7 + 1.2 * vv) + 0.4 * np.sin(14 * th + 2.3 - 0.9 * vv)
               + 0.3 * np.sin(5 * th + 1.1 + 0.5 * vv))
    amp = FOLD_DEPTH * np.clip((v - 0.12) / 0.88, 0.0, 1.0) ** 1.3
    amp[v < 0] = 0.0
    return co + nrm * (amp * pattern)[:, None]


# ---------------------------------------------------------------- bobot & inverse skinning
def _weights(obj, co, sources, dg, z_pin, chin):
    """Bobot tulang: kerudung ke kepala (beralih ke leher di bawah dagu), kain dari tubuh terdekat."""
    pts, ws = [], []
    for o in sources:
        names = {g.index: g.name for g in o.vertex_groups}
        for p, v in zip(_coords(o, dg), o.data.vertices):
            w = {names[g.group]: g.weight for g in v.groups if names[g.group] in DRAPE_BONES and g.weight > 0.01}
            if w:
                pts.append(p)
                ws.append(w)
    kd = KDTree(len(pts))
    for i, p in enumerate(pts):
        kd.insert(p, i)
    kd.balance()
    out = []
    for p in co:
        acc = {}
        for _, idx, dist in kd.find_n(Vector(p), 8):
            for b, w in ws[idx].items():
                acc[b] = acc.get(b, 0.0) + w / (dist + 0.01)
        tot = sum(acc.values()) or 1.0
        drape = {b: w / tot for b, w in acc.items()}
        # kain menumpang di bahu: ikut selangka, hanya sedikit ditarik lengan atas (lengan berayun di
        # bawah kain saat berjalan; tanpa ini tepi kerudung di bahu meregang & tersentak tiap langkah)
        for s in ("l", "r"):
            u = drape.pop(f"upperarm_{s}", 0.0)
            if u > 0.0:
                drape[f"clavicle_{s}"] = drape.get(f"clavicle_{s}", 0.0) + u * UPPERARM_TO_CLAVICLE
                drape[f"upperarm_{s}"] = u * (1.0 - UPPERARM_TO_CLAVICLE)
        z = p[2]
        wh = _smoothstep(chin - 0.05, chin - 0.01, z)          # kepala penuh sampai bawah dagu
        wn = (1 - wh) * _smoothstep(z_pin - 0.06, z_pin - 0.015, z)
        wd = 1 - wh - wn
        w = {"head": wh, "neck_01": wn}
        for b, x in drape.items():
            w[b] = w.get(b, 0.0) + wd * x
        out.append({b: x for b, x in w.items() if x > 1e-3})
    # haluskan bobot kain di sepanjang mesh (hindari sobek/meregang antar tulang)
    adj = [[] for _ in co]
    for e in obj.data.edges:
        a, b = e.vertices
        adj[a].append(b)
        adj[b].append(a)
    for _ in range(2):
        new = []
        for i, w in enumerate(out):
            if co[i][2] > chin - 0.01:
                new.append(w)
                continue
            acc = dict((b, x * 0.5) for b, x in w.items())
            for j in adj[i]:
                for b, x in out[j].items():
                    acc[b] = acc.get(b, 0.0) + 0.5 * x / len(adj[i])
            new.append(acc)
        out = new
    final = []
    for w in out:
        top4 = sorted(w.items(), key=lambda kv: -kv[1])[:4]
        tot = sum(x for _, x in top4) or 1.0
        final.append({b: x / tot for b, x in top4})
    return final


def _deform(arm):
    """Matriks deformasi dunia tiap tulang pada pose sekarang (pose x istirahat^-1)."""
    W = arm.matrix_world
    return {pb.name: W @ pb.matrix @ pb.bone.matrix_local.inverted() @ W.inverted() for pb in arm.pose.bones}


def _unpose(co, weights, D):
    """Posisi pose pakai -> pose istirahat (kebalikan linear blend skinning): v = (sum w_b D_b)^-1 v_pose."""
    Dn = {b: np.array(m) for b, m in D.items()}
    out = np.empty_like(co)
    for i, (p, w) in enumerate(zip(co, weights)):
        M = sum(x * Dn[b] for b, x in w.items())
        out[i] = (np.linalg.inv(M) @ np.r_[p, 1.0])[:3]
    return out


# ---------------------------------------------------------------- utama
def build(body, arm, J, fabric, blouse, pose_fn):
    """Hijab untuk tubuh `body` (+ blus) pada armature `arm`. J = titik sendi wajah (pose istirahat).
    pose_fn() memasang pose pakai (pose diam animasi): seluruh hijab dibentuk & dirapikan di pose itu,
    baru di akhir dikembalikan ke pose istirahat, sehingga pas persis saat animasi diam dimainkan."""
    flatten_ears(body, J)
    pose_fn()
    D = _deform(arm)
    Jp = {k: (D["neck_01"] if k == "neck" else D["head"]) @ v for k, v in J.items()}
    dg = bpy.context.evaluated_depsgraph_get()
    up_l = arm.matrix_world @ arm.pose.bones["upperarm_l"].head
    shoulder_x, shoulder_z = abs(up_l.x) + 0.06, up_l.z
    P = []
    for o in (body, *blouse):
        co = _coords(o, dg)
        P.append(co[_without_groups(o, ARM_BONES) & (np.abs(co[:, 0]) < shoulder_x)])
    P = np.concatenate(P)
    sb = P[np.abs(P[:, 2] - (shoulder_z - 0.1)) < 0.02]
    torso_cy = float((sb[:, 1].min() + sb[:, 1].max()) / 2)
    Ppose = np.concatenate([_coords(o, dg)[_without_groups(o, HAND_BONES)] for o in (body, *blouse)])

    rings, top, z_pin, n_hood, chin = _layout(P, Ppose, Jp, shoulder_z, torso_cy)
    me = _mesh(rings, top)
    obj = bpy.data.objects.new("Hijab", me)
    bpy.context.scene.collection.objects.link(obj)
    print(f"[hijab] {len(me.vertices)} vertex, {n_hood} cincin kerudung, bahu z {shoulder_z:.3f}, jepit z {z_pin:.3f}")
    drape = np.empty(len(me.vertices), np.float32)
    me.attributes["drape_v"].data.foreach_get("value", drape)
    co = _folds(obj, _coords(obj))
    co = _push_out(co, drape >= 0, [*blouse, body], dg)
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()
    weights = _weights(obj, co, [body, *blouse], dg, z_pin, chin)
    for b in sorted({b for w in weights for b in w}):
        obj.vertex_groups.new(name=b)
    for i, w in enumerate(weights):
        for b, x in w.items():
            obj.vertex_groups[b].add([i], x, "REPLACE")
    _finish_posed(obj, body, fabric, chin)

    # kembali ke pose istirahat: semua vertex (termasuk tebal kain) memakai bobotnya sendiri
    co = _coords(obj)
    names = {g.index: g.name for g in obj.vertex_groups}
    weights = [{names[g.group]: g.weight for g in v.groups if g.weight > 1e-4} for v in obj.data.vertices]
    rest = _unpose(co, weights, D)
    rig.reset_pose(arm)
    obj.data.vertices.foreach_set("co", rest.astype(np.float32).ravel())
    obj.data.update()
    obj.parent = arm
    obj.matrix_parent_inverse = arm.matrix_world.inverted()
    obj.modifiers.new("Armature", "ARMATURE").object = arm
    return obj


def _finish_posed(obj, body, fabric, chin):
    """Di pose pakai: kerudung tidak menembus kepala, haluskan sedikit, beri tebal kain, material."""
    bpy.context.view_layer.objects.active = obj
    for o in bpy.context.view_layer.objects:
        o.select_set(o == obj)
    head = obj.vertex_groups.new(name="_kerudung")
    head.add([v.index for v in obj.data.vertices if v.co.z > chin - 0.02], 1.0, "REPLACE")
    sw = obj.modifiers.new("Shrink", "SHRINKWRAP")
    sw.target = body
    sw.wrap_method = "NEAREST_SURFACEPOINT"
    sw.wrap_mode = "OUTSIDE"
    sw.offset = EDGE_GAP
    sw.vertex_group = "_kerudung"
    bpy.ops.object.modifier_apply(modifier=sw.name)
    obj.vertex_groups.remove(obj.vertex_groups["_kerudung"])
    sm = obj.modifiers.new("Smooth", "CORRECTIVE_SMOOTH")
    sm.iterations = 2
    sm.use_only_smooth = True
    bpy.ops.object.modifier_apply(modifier=sm.name)
    so = obj.modifiers.new("Tebal", "SOLIDIFY")
    so.thickness = 0.003
    so.offset = 1.0
    so.use_rim = True
    bpy.ops.object.modifier_apply(modifier=so.name)
    for p in obj.data.polygons:
        p.use_smooth = True
    obj.data.materials.clear()
    obj.data.materials.append(fabric)
