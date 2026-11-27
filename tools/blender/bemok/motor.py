"""Motor kampung (tanpa merek): matik, skuter, sport.

Koordinat model: depan = +X, kiri pengendara = +Y, atas = +Z, tanah z = 0, origin di tengah jarak sumbu roda.
Satu motor = dua objek:
    Bodi    - rangka & bodi tetap
    Kemudi  - setang, garpu, roda depan (+ spakbor/lampu yang ikut berbelok). Sumbu Z lokalnya = sumbu
              kemudi (miring `rake`), jadi Godot cukup memutar node di sumbu Y lokal untuk membelokkan setang.

Material:
    slot 0  M_Motor      atlas warna motor (motor_atlas.png + motor_atlas_orm.png: roughness/metallic per sel)
    slot 1  M_Cat_Motor  cat bodi; warnanya dipilih per motor di Godot (assets/materials/vehicles/cat_*.tres)

Bentuk bodi dibuat dari profil samping (x, z) yang diekstrusi dengan tepi membulat (`shell`), benda putar
(`lathe`: ban, velg, lampu, knalpot) dan pipa (`tube`: setang, rangka, pegangan).
"""
import math
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import MODELS, motor_spec, palette
from .mesh import MeshBuilder

# ---------------------------------------------------------------- atlas warna
# (nama, hex sRGB, roughness, metallic)
ATLAS = [
    [("ban", "161618", 0.86, 0.0), ("plastik", "1E1E21", 0.6, 0.0), ("gloss", "0E0E10", 0.16, 0.0),
     ("jok", "1C1A19", 0.48, 0.0)],
    [("krom", "DCE0E4", 0.07, 1.0), ("alu", "B9BDC1", 0.3, 1.0), ("alu_gelap", "56595E", 0.38, 0.85),
     ("besi", "2C2D30", 0.42, 0.7)],
    [("knalpot", "7A746D", 0.33, 1.0), ("lampu", "EDF2F5", 0.05, 0.8), ("merah", "A0121B", 0.1, 0.0),
     ("sein", "E2891E", 0.12, 0.0)],
    [("kaca", "1F262B", 0.04, 0.0), ("velg", "202124", 0.28, 0.25), ("emas", "C99B3B", 0.22, 1.0),
     ("cakram", "9DA1A5", 0.26, 1.0)],
]
ATLAS_CELL = 16
ATLAS_PNG = MODELS / "vehicles" / "motor_atlas.png"
_ATLAS = {it[0]: (r, c, it) for r, row in enumerate(ATLAS) for c, it in enumerate(row)}
PAINT = "cat"  # nama warna = slot cat bodi

# warna cat (preview Blender; di Godot: assets/materials/vehicles/cat_<nama>.tres)
#   nama: (rgb linear, roughness, metallic)
PAINTS = {
    "hitam": ((0.012, 0.012, 0.014), 0.25, 0.0),
    "putih": ((0.78, 0.78, 0.76), 0.28, 0.0),
    "abu": ((0.085, 0.09, 0.095), 0.6, 0.1),     # abu doff
    "silver": ((0.55, 0.56, 0.58), 0.3, 0.8),
    "cokelat": ((0.09, 0.04, 0.018), 0.32, 0.45),
}


def swatch(color):
    if color == PAINT:
        return 0.5, 0.5, 1
    r, c, _ = _ATLAS[color]
    rows, cols = len(ATLAS), len(ATLAS[0])
    return (c + 0.5) / cols, 1.0 - (r + 0.5) / rows, 0


def write_atlas():
    def rgb(name):
        h = _ATLAS[name][2][1]
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

    def orm(name):  # R = AO, G = roughness, B = metallic
        it = _ATLAS[name][2]
        return 255, int(it[2] * 255), int(it[3] * 255)

    palette.write_grid_png(ATLAS_PNG, ATLAS, ATLAS_CELL, rgb)
    palette.write_grid_png(ATLAS_PNG.with_name("motor_atlas_orm.png"), ATLAS, ATLAS_CELL, orm)


def _principled(mat):
    nt = mat.node_tree
    if nt is None:
        mat.use_nodes = True
        nt = mat.node_tree
    return nt, next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")


def materials():
    """(M_Motor, M_Cat_Motor). Cat default hitam (Godot menggantinya per motor)."""
    write_atlas()
    m = bpy.data.materials.get("M_Motor")
    if m is None:
        m = bpy.data.materials.new("M_Motor")
        nt, bsdf = _principled(m)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(str(ATLAS_PNG), check_existing=True)
        tex.interpolation = "Closest"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        orm = nt.nodes.new("ShaderNodeTexImage")
        orm.image = bpy.data.images.load(str(ATLAS_PNG.with_name("motor_atlas_orm.png")), check_existing=True)
        orm.image.colorspace_settings.name = "Non-Color"
        orm.interpolation = "Closest"
        sep = nt.nodes.new("ShaderNodeSeparateColor")
        nt.links.new(orm.outputs["Color"], sep.inputs["Color"])
        nt.links.new(sep.outputs["Green"], bsdf.inputs["Roughness"])
        nt.links.new(sep.outputs["Blue"], bsdf.inputs["Metallic"])
    return m, paint_material("hitam", "M_Cat_Motor")


def paint_material(color, name=None):
    name = name or f"M_Cat_{color}"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    rgb, rough, metal = PAINTS[color]
    _, bsdf = _principled(m)
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if "Coat Weight" in bsdf.inputs and rough < 0.5:
        bsdf.inputs["Coat Weight"].default_value = 1.0
        bsdf.inputs["Coat Roughness"].default_value = 0.05
    m.diffuse_color = (*rgb, 1.0)
    return m


# ---------------------------------------------------------------- geometri dasar
def V2(x, z):
    return Vector((x, z))


def arc(cx, cz, r, a0, a1, n=8):
    """Titik busur (derajat, a0 -> a1, ujung ikut) di bidang (x, z)."""
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
             cz + r * math.sin(math.radians(a0 + (a1 - a0) * k / n))) for k in range(n + 1)]


def _bez(p0, p1, p2, steps):
    return [(1 - s) ** 2 * p0 + 2 * (1 - s) * s * p1 + s * s * p2 for s in (k / steps for k in range(steps + 1))]


def fillet(pts, radius, steps=4, closed=True):
    """Bulatkan sudut polyline. Titik (x, z) atau (x, z, r) dengan r = radius sudut itu (0 = tajam)."""
    P = [Vector(p[:2]) for p in pts]
    R = [p[2] if len(p) > 2 else radius for p in pts]
    n = len(P)
    out = []
    for i in range(n):
        if not closed and i in (0, n - 1):
            out.append(P[i].copy())
            continue
        a, p, c = P[i - 1], P[i], P[(i + 1) % n]
        r = R[i]
        d1, d2 = a - p, c - p
        l1, l2 = d1.length, d2.length
        if r <= 0 or l1 < 1e-6 or l2 < 1e-6:
            out.append(p.copy())
            continue
        ang = d1.angle(d2)
        if ang > math.pi - 0.04:
            out.append(p.copy())
            continue
        t = min(r / math.tan(ang / 2), 0.48 * l1, 0.48 * l2)
        out += _bez(p + d1.normalized() * t, p, p + d2.normalized() * t, steps)
    # buang titik kembar
    clean = [out[0]]
    for q in out[1:]:
        if (q - clean[-1]).length > 1e-5:
            clean.append(q)
    if closed and (clean[0] - clean[-1]).length < 1e-5:
        clean.pop()
    return clean


def _area2(pts):
    return sum(pts[i - 1].x * p.y - p.x * pts[i - 1].y for i, p in enumerate(pts)) / 2


def _faces(b, rings, color, smooth=True, cap0=None, cap1=None, closed=True):
    """Kulit dari ring-ring berurutan. Quad (i,j),(i,j+1),(i+1,j+1),(i+1,j) menghadap keluar bila ring
    berputar berlawanan jarum jam terhadap arah lintasan. cap0/cap1: arah normal tutup yang diinginkan."""
    bm = b.bm
    vs = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(rings[0])
    caps = []
    for a, c in zip(vs, vs[1:]):
        for j in range(n if closed else n - 1):
            k = (j + 1) % n
            bm.faces.new((a[j], a[k], c[k], c[j]))
    for ring, want in ((vs[0], cap0), (vs[-1], cap1)):
        if want is None:
            continue
        f = bm.faces.new(ring)
        f.normal_update()
        if f.normal.dot(want) < 0:
            f.normal_flip()
        caps.append(f)
    faces = b._finish([v for ring in vs for v in ring], color, None, smooth)
    for f in caps:
        f.smooth = False
    return faces


def _recolor(b, faces, fn):
    """Warna per face: fn(pusat, normal) -> nama warna atau None (tetap)."""
    if fn is None:
        return faces
    for f in faces:
        f.normal_update()
        c = fn(f.calc_center_median(), f.normal)
        if c:
            u, v, slot = b.swatch(c)
            f.material_index = slot
            for loop in f.loops:
                loop[b.uv_layer].uv = (u, v)
    return faces


def shell(b, profile, hw, color, y=0.0, r=0.03, fil=0.03, steps=3, fsteps=4, taper=None, paint=None):
    """Panel bodi: profil samping (x, z) diekstrusi ±hw di sumbu Y (pusat y) dengan tepi membulat radius r.
    taper: (x0, kx[, z0, kz]) -> lebar dikali 1 + kx (x - x0) + kz (z - z0) (linear: sisi tetap datar)."""
    pts = fillet(profile, fil, fsteps) if fil else [Vector(p[:2]) for p in profile]
    if _area2(pts) < 0:
        pts.reverse()
    n = len(pts)
    N = []
    for i in range(n):
        e0 = (pts[i] - pts[i - 1]).normalized()
        e1 = (pts[(i + 1) % n] - pts[i]).normalized()
        n0, n1 = Vector((e0.y, -e0.x)), Vector((e1.y, -e1.x))
        m = n0 + n1
        m = m.normalized() if m.length > 1e-6 else n1
        N.append(m / max(0.5, m.dot(n1)))
    r = min(r, hw * 0.98)
    # inset tepi dibatasi ketebalan lokal profil (bagian tipis tidak boleh saling menyilang)
    lim = [min(1.0, 0.4 * _thickness(pts, i, -N[i].normalized()) / (r * N[i].length)) for i in range(n)]
    w = 3  # minimum lalu rata-rata bergeser: batas berubah perlahan, permukaan tidak berlipat
    lim = [min(lim[(i + d) % n] for d in range(-w, w + 1)) for i in range(n)]
    lim = [sum(lim[(i + d) % n] for d in range(-w, w + 1)) / (2 * w + 1) for i in range(n)]
    angles = [90.0 * k / steps for k in range(steps + 1)]
    rings = []
    for side in (-1, 1):
        for a in (reversed(angles) if side < 0 else angles):
            if side > 0 and a == 0 and hw - r < 1e-4:
                continue
            th = math.radians(a)
            inset = r * (1 - math.cos(th))
            yy = side * ((hw - r) + r * math.sin(th))
            ring = []
            for p, nn, s in zip(pts, N, lim):
                x, z = p.x - nn.x * inset * s, p.y - nn.y * inset * s
                k = 1.0
                if taper:
                    k += taper[1] * (x - taper[0])
                    if len(taper) > 2:
                        k += taper[3] * (z - taper[2])
                ring.append(Vector((x, y + yy * k, z)))
            rings.append(ring)
    # ring berurutan dari -Y ke +Y; profil CCW di bidang (x, z) = berputar searah jarum jam terhadap +Y
    rings = [list(reversed(r_)) for r_ in rings]
    return _recolor(b, _faces(b, rings, color, cap0=Vector((0, -1, 0)), cap1=Vector((0, 1, 0))), paint)


def _catmull(vals, samples):
    """Interpolasi Catmull-Rom seragam pada daftar tuple; `samples` titik per ruas, ujung ikut."""
    n = len(vals)
    out = []
    for i in range(n - 1):
        p0, p1, p2, p3 = vals[max(i - 1, 0)], vals[i], vals[i + 1], vals[min(i + 2, n - 1)]
        for k in range(samples):
            t = k / samples
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t2 + (-a + 3 * b - 3 * c + d) * t3)
                             for a, b, c, d in zip(p0, p1, p2, p3)))
    out.append(tuple(vals[-1]))
    return out


def _spow(c, e):
    return math.copysign(abs(c) ** e, c)


def _station(st):
    """Lengkapi stasiun loft: (a, d0, d1, w[, n_atas[, n_bawah[, k[, y]]]])."""
    st = tuple(st)
    nt = st[4] if len(st) > 4 else 2.5
    return st[:4] + (nt, st[5] if len(st) > 5 else nt, st[6] if len(st) > 6 else 0.0, st[7] if len(st) > 7 else 0.0)


def loft_eval(stations, samples=8):
    """Fungsi a -> stasiun terinterpolasi (sama dengan permukaan loft) untuk menempelkan lapisan (lensa, panel)."""
    rows = _catmull([_station(q) for q in stations], samples)
    rs = rows if rows[0][0] <= rows[-1][0] else rows[::-1]

    def at(a):
        if a <= rs[0][0]:
            return rs[0]
        for r0, r1 in zip(rs, rs[1:]):
            if a <= r1[0]:
                t = (a - r0[0]) / max(r1[0] - r0[0], 1e-9)
                return tuple(u + (v - u) * t for u, v in zip(r0, r1))
        return rs[-1]
    return at


def skin(b, base, a0, a1, width, color, out=0.004, depth=0.05, n=7, side=1, axis="z", seg=24, paint=None):
    """Lapisan tipis yang menempel di sisi depan (side=1, d1) / belakang (side=-1, d0) permukaan loft `base`
    antara a0..a1 dengan lebar setengah width(a): lensa lampu, panel aksen. Tepinya tenggelam di permukaan."""
    at = loft_eval(base)
    rows = []
    for i in range(n):
        a = a0 + (a1 - a0) * i / (n - 1)
        q = at(a)
        if side > 0:
            d0, d1 = q[2] - depth, q[2] + out
        else:
            d0, d1 = q[1] - out, q[1] + depth
        rows.append((a, d0, d1, max(width(a), 0.002), q[4], q[4], 0.0, q[7]))
    return loft(b, rows, color, axis=axis, seg=seg, samples=3, paint=paint)


LOFT_AXES = {"x": (Vector((1, 0, 0)), Vector((0, 0, 1))), "z": (Vector((0, 0, 1)), Vector((1, 0, 0)))}


def loft(b, stations, color, axis="x", seg=28, samples=5, caps=True, smooth=True, paint=None):
    """Permukaan organik dari penampang superelips berurutan (tangki, bodi, tameng, gembungan skuter).

    axis "x": stasiun (x, z_bawah, z_atas, lebar_setengah, n_atas, n_bawah, k, y_pusat)
    axis "z": stasiun (z, x_belakang, x_depan, lebar_setengah, n_depan, n_belakang, k, y_pusat)
    n = kepersegian (2 = elips, 4 = kotak membulat, 8+ = hampir siku). k > 0: bagian atas/depan lebih
    lebar (bahu tangki), k < 0: bagian bawah/belakang lebih lebar (gembungan skuter). Nilai yang tidak diisi:
    n 2.5, k 0, y 0. Antar-stasiun diinterpolasi halus (Catmull-Rom)."""
    A, D = LOFT_AXES[axis]
    Y = Vector((0, 1, 0))
    rows = _catmull([_station(q) for q in stations], samples)
    flip = Y.cross(D).dot(A) < 0
    rings = []
    for a, d0, d1, w, nt, nb, kk, yc in rows:
        dm, dh = (d0 + d1) / 2, max((d1 - d0) / 2, 1e-4)
        w = max(w, 1e-4)
        ring = []
        for j in range(seg):
            th = 2 * math.pi * j / seg
            sn = math.sin(th)
            n_ = nt if sn >= 0 else nb
            g = _spow(sn, 2 / n_)
            f = _spow(math.cos(th), 2 / n_) * (1 + kk * g)
            ring.append(A * a + D * (dm + dh * g) + Y * (yc + w * f))
        rings.append(list(reversed(ring)) if flip else ring)
    return _recolor(b, _faces(b, rings, color, smooth, -A if caps else None, A if caps else None), paint)


def _thickness(pts, i, d):
    """Jarak dari pts[i] searah d (ke dalam) sampai tepi profil lain (tak hingga = 1 m)."""
    p, n, best = pts[i], len(pts), 1.0
    for j in range(n):
        if j in (i, (i - 1) % n):
            continue
        a, c = pts[j], pts[(j + 1) % n]
        e = c - a
        den = d.x * e.y - d.y * e.x
        if abs(den) < 1e-9:
            continue
        w = a - p
        t = (w.x * e.y - w.y * e.x) / den
        u = (w.x * d.y - w.y * d.x) / den
        if t > 1e-6 and -1e-6 <= u <= 1 + 1e-6:
            best = min(best, t)
    return best


def lathe(b, center, axis, profile, color, seg=24, closed=False, smooth=True, caps=False):
    """Benda putar. profile [(r, t)]: r = jari-jari, t = posisi di sumbu. Profil terbuka: sisi luar permukaan
    ada di kanan arah jalan (bidang r mendatar, t tegak). Profil tertutup diurutkan otomatis."""
    prof = [Vector(p) for p in profile]
    if closed and _area2(prof) < 0:
        prof.reverse()
    if closed:
        prof.append(prof[0])
    q = Vector((0, 1, 0)).rotation_difference(Vector(axis).normalized()).to_matrix()
    c = Vector(center)
    rings = []
    for p in prof:
        rings.append([c + q @ Vector((p.x * math.cos(a), p.y, -p.x * math.sin(a)))
                      for a in (2 * math.pi * j / seg for j in range(seg))])
    if closed:
        rings[-1] = rings[0]
        bm = b.bm
        vs = [[bm.verts.new(p) for p in ring] for ring in rings[:-1]]
        vs.append(vs[0])
        for a_, c_ in zip(vs, vs[1:]):
            for j in range(seg):
                k = (j + 1) % seg
                bm.faces.new((a_[j], a_[k], c_[k], c_[j]))
        return b._finish([v for ring in vs[:-1] for v in ring], color, None, smooth)
    ax = q @ Vector((0, 1, 0))
    cap0 = cap1 = None
    if caps:
        cap0 = ax * (1 if prof[0].y > prof[1].y else -1)
        cap1 = ax * (1 if prof[-1].y > prof[-2].y else -1)
    return _faces(b, rings, color, smooth, cap0, cap1)


def tube(b, pts, radius, color, seg=8, fil=0.0, caps=True, smooth=True):
    """Pipa sepanjang polyline 3D. radius: float atau list per titik (sebelum fillet: float saja)."""
    P = [Vector(p) for p in pts]
    if fil and len(P) > 2:
        P = _fillet3(P, fil)
    radii = radius if isinstance(radius, (list, tuple)) else [radius] * len(P)
    T = []
    for i in range(len(P)):
        a = P[max(i - 1, 0)]
        c = P[min(i + 1, len(P) - 1)]
        T.append((c - a).normalized())
    ref = Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0))
    n1 = T[0].cross(ref).normalized()
    rings = []
    for i, (p, t) in enumerate(zip(P, T)):
        if i:
            n1 = (n1 - t * n1.dot(t)).normalized()
        n2 = t.cross(n1)
        rr = radii[i] if i < len(radii) else radii[-1]
        rings.append([p + rr * (math.cos(a) * n1 + math.sin(a) * n2)
                      for a in (2 * math.pi * j / seg for j in range(seg))])
    cap0 = -T[0] if caps else None
    cap1 = T[-1] if caps else None
    return _faces(b, rings, color, smooth, cap0, cap1)


def _fillet3(P, r, steps=4):
    out = [P[0]]
    for i in range(1, len(P) - 1):
        a, p, c = P[i - 1], P[i], P[i + 1]
        d1, d2 = a - p, c - p
        t = min(r, 0.48 * d1.length, 0.48 * d2.length)
        out += _bez(p + d1.normalized() * t, p, p + d2.normalized() * t, steps)
    out.append(P[-1])
    return out


def deform(faces, fn):
    for v in {v for f in faces for v in f.verts}:
        v.co = fn(v.co)
    return faces


# ---------------------------------------------------------------- kemudi
class Steer:
    """Geometri kemudi: sumbu miring `rake` (derajat) melewati titik di belakang as roda depan sejauh offset."""

    def __init__(self, axle_x, axle_z, rake, offset):
        self.rake = math.radians(rake)
        self.up = Vector((-math.sin(self.rake), 0, math.cos(self.rake)))
        self.fwd = Vector((math.cos(self.rake), 0, math.sin(self.rake)))
        self.axle = Vector((axle_x, 0, axle_z))
        self.offset = offset
        self.base = self.axle - self.fwd * offset

    def s(self, z):
        return (z - self.base.z) / self.up.z

    def at(self, z, d=0.0, y=0.0):
        """Titik pada sumbu di ketinggian z, digeser d tegak lurus ke depan dan y ke samping."""
        return self.base + self.up * self.s(z) + self.fwd * d + Vector((0, y, 0))


# ---------------------------------------------------------------- roda
def wheel(b, x, R, rim_r, w, style="cast5", rim="velg", disc=None, drum=False, y=0.0, hub_w=None,
          caliper="alu_gelap", seg=32):
    """Roda di (x, y, R), sumbu Y. style: cast<n> (palang lurus), split<n> (palang bercabang), disc (pelek
    pelat baja). disc: (jari_jari, sisi +1/-1) cakram rem."""
    c = Vector((x, y, R))
    h = R - rim_r
    prof = []
    for k in range(20):
        a = 2 * math.pi * k / 20
        ca, sa = math.cos(a), math.sin(a)
        e = 0.5 if ca > 0 else 0.35  # telapak lebih bulat dari sisi bead
        rr = rim_r + h * 0.47 + (h * 0.53 + 0.004) * math.copysign(abs(ca) ** e, ca)
        tt = (w / 2) * math.copysign(abs(sa) ** 0.6, sa) * (1.0 if ca > -0.3 else 0.88)
        prof.append((rr, tt))
    lathe(b, c, (0, 1, 0), prof, "ban", seg=seg, closed=True)
    hw = w * 0.4
    # pelek: bibir + barrel
    lathe(b, c, (0, 1, 0), [(rim_r - 0.022, -hw), (rim_r + 0.006, -hw - 0.006), (rim_r + 0.012, -hw + 0.004),
                            (rim_r + 0.004, hw * 0.2), (rim_r + 0.012, hw - 0.004), (rim_r + 0.006, hw + 0.006),
                            (rim_r - 0.022, hw), (rim_r - 0.03, 0)], rim, seg=seg, closed=True)
    hub_w = hub_w or w * 0.95
    lathe(b, c, (0, 1, 0), [(0.012, -hub_w / 2), (0.05, -hub_w / 2), (0.058, -hub_w / 2 + 0.02), (0.058, hub_w / 2 - 0.02),
                            (0.05, hub_w / 2), (0.012, hub_w / 2)], rim, seg=16, closed=True)
    for s in (1, -1):  # mur as
        b.cylinder(c + Vector((0, s * (hub_w / 2 + 0.012), 0)), 0.016, 0.03, "krom", rot=(90, 0, 0), segments=6)
    if style == "disc":
        # pelek pelat baja (skuter klasik): piringan cembung + lubang baut
        lathe(b, c, (0, 1, 0), [(rim_r - 0.025, -0.008), (0.06, -0.04), (0.05, -0.05), (0.05, 0.05), (0.06, 0.04),
                                (rim_r - 0.025, 0.008)], rim, seg=seg, closed=True)
        for k in range(5):
            a = 2 * math.pi * k / 5
            b.cylinder(c + Vector((0.085 * math.cos(a), -0.045, 0.085 * math.sin(a))), 0.011, 0.012, "krom",
                       rot=(90, 0, 0), segments=6)
    else:
        n = int(style[-1]) if style[-1].isdigit() else 5
        split = style.startswith("split")
        r0, r1 = 0.052, rim_r - 0.018
        for k in range(n):
            a = 2 * math.pi * k / n + 0.3
            if split:
                rm = r0 + (r1 - r0) * 0.45
                _spoke(b, c, a, r0, rm, 0.026, rim)
                for da in (-0.1, 0.1):
                    _spoke(b, c, a + da * (r1 / rm), rm - 0.01, r1, 0.016, rim, a_end=a + da * 2.2)
            else:
                _spoke(b, c, a, r0, r1, 0.024, rim, a_end=a + 0.12)
    if disc:
        dr, side = disc[0], disc[1]
        yy = side * (w * 0.5 + 0.012)
        dc = c + Vector((0, yy, 0))
        if len(disc) > 2 and disc[2] == "petal":   # cakram bergelombang
            prof = [(c.x + dr * (1 + 0.035 * math.sin(12 * t)) * math.cos(t), c.z + dr * (1 + 0.035 * math.sin(12 * t))
                     * math.sin(t)) for t in (2 * math.pi * i / 96 for i in range(96))]
            shell(b, prof, 0.003, "cakram", y=yy, r=0.0015, fil=0.0, steps=1)
        else:
            lathe(b, dc, (0, 1, 0), [(dr * 0.68, -0.003), (dr, -0.003), (dr, 0.003), (dr * 0.68, 0.003)], "cakram",
                  seg=seg, closed=True)
        for k in range(5):  # dudukan cakram
            a = 2 * math.pi * k / 5
            _spoke(b, dc, a, 0.045, dr * 0.7, 0.014, "alu_gelap", thick=0.006)
        for k in range(12):  # lubang ventilasi cakram (titik gelap)
            a = 2 * math.pi * k / 12 + 0.13
            b.cylinder(dc + Vector((dr * 0.84 * math.cos(a), side * 0.0035, dr * 0.84 * math.sin(a))), 0.006, 0.002,
                       "besi", rot=(90, 0, 0), segments=6)
    if drum:
        lathe(b, c + Vector((0, drum * (w * 0.5 + 0.01), 0)), (0, 1, 0),
              [(0.03, -0.025), (0.085, -0.025), (0.09, 0.0), (0.085, 0.025), (0.03, 0.025)], "alu", seg=20,
              closed=True)


def _spoke(b, c, a, r0, r1, wdt, color, a_end=None, thick=0.02):
    a_end = a if a_end is None else a_end
    p0 = c + Vector((r0 * math.cos(a), 0, r0 * math.sin(a)))
    p1 = c + Vector((r1 * math.cos(a_end), 0, r1 * math.sin(a_end)))
    d = p1 - p0
    ang = math.degrees(math.atan2(d.z, d.x))
    b.box((p0 + p1) / 2, (d.length, thick, wdt), color, rot=(0, -ang, 0))


def caliper(b, c, side, w, at_deg, dr, color="alu_gelap"):
    a = math.radians(at_deg)
    p = Vector(c) + Vector(((dr - 0.012) * math.cos(a), side * (w * 0.5 + 0.012), (dr - 0.012) * math.sin(a)))
    b.box(p, (0.07, 0.045, 0.045), color, rot=(0, -at_deg + 90, 0))


# ---------------------------------------------------------------- bagian umum
def lever(b, root, s, length=0.16, color="alu"):
    p0 = Vector(root)
    p1 = p0 + Vector((0.035, s * length * 0.35, -0.005))
    p2 = p0 + Vector((0.03, s * length, -0.02))
    tube(b, [p0, p1, p2], 0.006, color, seg=6, fil=0.03)


def mirror(b, base, s, h=0.2, out=0.1, back=-0.03, head=(0.05, 0.075, 0.04), color="plastik"):
    p0 = Vector(base)
    p1 = p0 + Vector((back * 0.5, s * out * 0.4, h * 0.6))
    p2 = p0 + Vector((back, s * out, h))
    tube(b, [p0, p1, p2], 0.007, "besi", seg=6, fil=0.04)
    hc = p2 + Vector((0.0, s * head[1] * 0.6, head[2] * 0.6))
    b.sphere(hc, head, color, segments=14, rings=8, rot=(s * -12, 0, s * 15))
    b.sphere(hc + Vector((-head[0] * 0.75, 0, 0)), (head[0] * 0.3, head[1] * 0.85, head[2] * 0.8), "kaca",
             segments=12, rings=6, rot=(s * -12, 0, s * 15))


def plate(b, center, tilt=0.0, facing=1):
    """Pelat nomor polos (tanpa tulisan): bingkai terang, pelat hitam."""
    c = Vector(center)
    b.box(c, (0.008, 0.26, 0.09), "lampu", rot=(0, tilt, 0))
    b.box(c + Vector((facing * 0.003, 0, 0)), (0.006, 0.245, 0.077), "gloss", rot=(0, tilt, 0))


def side_stand(b, pivot, lean, foot_y=0.3, back=0.16, color="besi"):
    """Standar samping kiri (+Y) yang terbuka; ujungnya menyentuh tanah saat motor miring `lean` derajat."""
    p0 = Vector(pivot)
    zf = foot_y * math.tan(math.radians(lean)) + 0.008
    p1 = Vector((p0.x - back, foot_y, zf + 0.01))
    tube(b, [p0, p1], 0.012, color, seg=6)
    b.box(p1 + Vector((-0.01, 0.005, -0.004)), (0.06, 0.04, 0.01), color, rot=(lean, 0, 0))


def center_stand(b, x, z_pivot, w=0.13, down=True, color="besi"):
    """Standar tengah: dua kaki dari pivot ke tanah (down) atau terlipat."""
    for s in (1, -1):
        p0 = Vector((x, s * w, z_pivot))
        p1 = Vector((x - 0.08, s * (w + 0.02), 0.012)) if down else Vector((x - 0.22, s * w, z_pivot - 0.02))
        tube(b, [p0, p1], 0.012, color, seg=6)
    p = Vector((x - 0.08, 0, 0.012)) if down else Vector((x - 0.22, 0, z_pivot - 0.02))
    tube(b, [p + Vector((0, w + 0.02, 0)), p - Vector((0, w + 0.02, 0))], 0.012, color, seg=6)


# ================================================================ model
class Kit:
    """Dua builder (bodi & kemudi) + geometri kemudi. Ukuran & cara parkir dari motor_spec."""

    def __init__(self, name, steer, *_legacy):
        spec = motor_spec.TYPES[name]
        self.name = name
        self.st = steer
        self.lean = spec["lean"]      # derajat, miring ke kiri saat parkir (0 = standar tengah)
        self.stand = spec["stand"]    # "samping" / "tengah"
        self.length = spec["length"]
        self.width = spec["width"]
        self.body = MeshBuilder(bevel=0.0, swatch=swatch)
        self.steer = MeshBuilder(bevel=0.0, swatch=swatch)


def _panel(A, B):
    """Titik pada garis muka panel A -> B (profil x, z): fn(t, out) dengan out = geser tegak lurus keluar."""
    A, B = V2(*A), V2(*B)
    d = (B - A).normalized()
    n = Vector((-d.y, d.x)) if d.x >= 0 else Vector((d.y, -d.x))
    if n.x < 0:
        n = -n

    def at(t, out=0.0):
        q = A.lerp(B, t) + n * out
        return (q.x, q.y)
    at.tilt = -math.degrees(math.atan2(n.y, n.x))  # rot Y agar +X menghadap normal panel
    return at


def _band(at, t0, t1, d0=-0.01, d1=0.012):
    return [at(t0, d0), at(t1, d0), at(t1, d1), at(t0, d1)]


def _split_z(stations, frac, n_joint=8):
    """Pisah loft sumbu z jadi bagian belakang (dalam) & depan pada frac kedalaman: (dalam, depan)."""
    inner, outer = [], []
    for q in (_station(q) for q in stations):
        a, d0, d1, w, nf, nb, kk, yc = q
        dm = d0 + (d1 - d0) * frac
        inner.append((a, d0, dm + 0.004, w - 0.003, n_joint, nb, kk, yc))
        outer.append((a, dm, d1, w, nf, n_joint, kk, yc))
    return inner, outer


def _stack_x(top, bot, wid, split, n_top=4, n_bot=3.5, n_joint=8):
    """Bodi sumbu x dari garis atas/bawah & lebar, dipisah garis split(x): (atas, bawah) -> garis panel."""
    up, lo = [], []
    for (x, zt), (_, zb), w in zip(top, bot, wid):
        zs = min(max(split(x), zb + 0.01), zt - 0.02)
        up.append((x, zs, zt, w, n_top, n_joint))
        lo.append((x, zb, zs + 0.004, w - 0.004, n_joint, n_bot))
    return up, lo


def matic2(kit, P):
    """Skuter matik (data P): tameng depan (loft horizontal) dengan lensa lampu menempel, tutup setang ber-ujung
    runcing, spakbor paruh, dek papan, bodi belakang dua warna bertumpuk, jok, mesin CVT kiri & knalpot kanan."""
    b, k, st = kit.body, kit.steer, kit.st
    xr, xf, RR, RF = P["xr"], P["xf"], P["RR"], P["RF"]
    wheel(b, xr, RR, 0.178, P["wr"], P["wheel"], hub_w=0.11)
    wheel(k, xf, RF, 0.178, P["wf"], P["wheel"], disc=(P["disc"], 1), hub_w=0.1)
    caliper(k, (xf, 0, RF), 1, P["wf"], 120, P["disc"])
    # garpu teleskopik: tabung dalam krom di atas, luar hitam
    for sgn in (1, -1):
        y = sgn * 0.066
        tube(k, [st.at(P["fork"][0], st.offset, y), st.at(P["fork"][1], st.offset, y)], 0.016, "krom", seg=10)
        tube(k, [st.at(P["fork"][1] + 0.02, st.offset, y), st.at(RF - 0.03, st.offset, y)], 0.022, "plastik",
             seg=10)
    # spakbor depan (paruh); opsional lapisan cat di atasnya
    loft(k, P["fender"], "plastik", samples=4)
    if P.get("fender_top"):
        loft(k, P["fender_top"], PAINT, samples=4)
    # tameng: bagian dalam (sisi kaki) hitam, sampul depan cat; bawah hitam (garis horizontal rapi)
    inner, outer = _split_z(P["shield"], P.get("shield_split", 0.3))
    loft(b, inner, "plastik", axis="z", seg=36, samples=6)
    zb = P.get("shield_black_below", 0.5)
    loft(b, outer, PAINT, axis="z", seg=36, samples=6, paint=lambda p, n: "plastik" if p.z < zb else None)
    for z0, z1, wfn, col, out in P["lamps"]:
        skin(b, outer, z0, z1, wfn, col, out=out, depth=0.06, n=9)
    for c, r, rot in P.get("signals", ()):
        for sgn in (1, -1):
            b.sphere(Vector((c[0], sgn * c[1], c[2])), r, "sein", segments=12, rings=6, rot=(0, rot, 0))
    # tutup setang (ikut kemudi): depan cat, belakang hitam dengan panel meter
    hx = P.get("hcover_black_x", 0.14)

    def hcover_paint(p, n):
        if p.x < hx:
            return "kaca" if n.z > 0.6 and abs(p.y) < 0.07 and 0.04 < p.x < hx - 0.01 else "plastik"
        return P.get("hcover_front")
    loft(k, P["hcover"], PAINT, seg=36, paint=hcover_paint)
    gx, gz, gy0, gy1 = P["grip"]
    for sgn in (1, -1):
        g0, g1 = Vector((gx + 0.04, sgn * gy0, gz + 0.005)), Vector((gx, sgn * gy1, gz))
        k.box(Vector((gx + 0.04, sgn * (gy0 + 0.025), gz + 0.005)), (0.06, 0.05, 0.055), "plastik")
        tube(k, [g0, g1], 0.017, "plastik", seg=10)
        k.sphere(g1 + (g1 - g0).normalized() * 0.008, (0.018, 0.018, 0.018), "alu", segments=8, rings=6)
        lever(k, (gx + 0.09, sgn * (gy0 + 0.04), gz + 0.015), sgn, length=gy1 - gy0 - 0.02)
        mb = P["mirror"]
        mirror(k, (mb[0], sgn * mb[1], mb[2]), sgn, h=0.19, out=0.1, back=-0.05, head=(0.03, 0.075, 0.045))
    # dek papan datar + bodi bawah
    loft(b, P["deck"], "plastik", seg=32, samples=4, paint=P.get("deck_paint"))
    b.box(*P["mat"], "ban")
    # bodi belakang dua warna + jok + pegangan + lampu belakang
    up, lo = _stack_x(P["rear_top"], P["rear_bot"], P["rear_w"], P["rear_split"])
    loft(b, up, PAINT, seg=32, samples=5)
    loft(b, lo, "plastik", seg=32, samples=5)
    for prof, hw, col, yy in P.get("side_panels", ()):
        shell(b, prof, hw, col, y=yy, r=min(0.008, hw * 0.45), fil=0.02,
              paint=None)
        shell(b, prof, hw, col, y=-yy, r=min(0.008, hw * 0.45), fil=0.02)
    loft(b, P["seat"], "jok", seg=32, samples=5)
    loft(b, P["grab"], P.get("grab_col", "plastik"), seg=28, samples=3)
    tz = P["tail_split"]
    loft(b, P["tail"], "merah", seg=24, samples=3, paint=lambda p, n: "lampu" if p.z > tz else None)
    shell(b, P["hugger"], 0.042, "plastik", r=0.02, fil=0.025)
    plate(b, P["plate"], tilt=22, facing=-1)
    shell(b, arc(xr, RR, RR + 0.045, 40, 135, 8) + arc(xr, RR, RR + 0.025, 135, 40, 8), 0.065, "plastik", r=0.02,
          fil=0.01)
    # mesin: CVT kiri, filter udara, blok mesin, tutup kipas berkisi kanan
    loft(b, P["cvt"], P.get("cvt_col", "plastik"), seg=24, samples=4)
    loft(b, P["airbox"], "plastik", seg=20, samples=3)
    loft(b, [(0.12, 0.17, 0.30, 0.07, 3), (0.0, 0.14, 0.34, 0.1, 3), (-0.22, 0.15, 0.36, 0.1, 3),
             (-0.30, 0.2, 0.33, 0.06, 3)], "alu_gelap", seg=20, samples=3)
    lathe(b, (-0.17, -0.105, 0.28), (0, -1, 0), [(0.001, 0), (0.075, 0), (0.08, 0.02), (0.075, 0.035),
                                                 (0.001, 0.036)], "plastik", seg=24)
    lathe(b, (-0.17, -0.142, 0.28), (0, -1, 0), [(0.001, 0), (0.055, 0), (0.055, 0.004), (0.001, 0.004)], "besi",
          seg=24)
    s0, s1 = Vector(P["shock"][0]), Vector(P["shock"][1])
    tube(b, [s0, s0.lerp(s1, 0.35)], 0.016, "alu_gelap", seg=8)
    tube(b, [s0.lerp(s1, 0.3), s1], 0.026, P.get("spring", "besi"), seg=10)
    for sgn in (1, -1):
        b.box((P["peg"][0], sgn * 0.17, P["peg"][1]), (0.11, 0.045, 0.022), "plastik", rot=(0, -15, 0))
    # knalpot kanan
    m0, md, L = Vector(P["muffler"][0]), Vector(P["muffler"][1]).normalized(), P["muffler"][2]
    tube(b, [(0.12, -0.03, 0.2), (0.0, -0.07, 0.14), (m0.x + 0.1, m0.y + 0.02, 0.17), m0], 0.018, "knalpot", seg=8,
         fil=0.08)
    lathe(b, m0, md, [(0.02, 0.0), (0.05, 0.03), (0.056, 0.1), (0.056, L - 0.05), (0.045, L), (0.02, L)], "besi",
          seg=18)
    lathe(b, m0 + md * (L - 0.005), md, [(0.016, 0), (0.022, 0), (0.022, 0.03), (0.016, 0.03)], "krom", seg=12)
    loft(b, P["muffler_guard"], P.get("guard_col", "plastik"), seg=16, samples=3)
    side_stand(b, (-0.08, 0.1, 0.17), kit.lean, foot_y=0.27, back=0.14)
    center_stand(b, -0.16, 0.19, down=False)


def build_matic_kecil():
    """Matik kecil 110 cc (acuan: skuter matik kecil terlaris 2020-an). Tutup setang mata panah, tameng ramping
    berhidung runcing dengan lampu LED panjang di muka miring, spakbor depan paruh hitam tebal, dek papan datar,
    bodi belakang ramping (cat atas, hitam bawah), jok tebal dengan pegangan menyatu, spakbor belakang diagonal."""
    xr, xf, RR, RF = -0.628, 0.628, 0.259, 0.25
    kit = Kit("matic_kecil", Steer(xf, RF, 26.5, 0.03))
    P = dict(
        xr=xr, xf=xf, RR=RR, RF=RF, wr=0.09, wf=0.08, wheel="split5", disc=0.095, fork=(0.66, 0.55),
        # paruh spakbor: dari garpu turun ke depan, ujungnya tepat di tepi ban (tidak melewati ban)
        fender=[(0.44, 0.555, 0.62, 0.055, 4, 4), (0.52, 0.545, 0.605, 0.072, 4, 3), (0.60, 0.525, 0.58, 0.072, 4, 3),
                (0.67, 0.50, 0.545, 0.062, 4, 3), (0.72, 0.475, 0.505, 0.04, 3, 3), (0.75, 0.46, 0.48, 0.012, 3, 3)],
        shield=[(0.27, 0.28, 0.335, 0.125, 3, 4, -0.1), (0.36, 0.27, 0.365, 0.15, 2.6, 4, -0.15),
                (0.45, 0.255, 0.39, 0.16, 2.4, 4, -0.15), (0.55, 0.24, 0.43, 0.16, 2.2, 4, -0.12),
                (0.63, 0.23, 0.48, 0.155, 2.0, 4, -0.08), (0.70, 0.225, 0.555, 0.148, 1.8, 4, -0.04),
                (0.755, 0.22, 0.60, 0.14, 1.7, 4, 0.0), (0.80, 0.215, 0.555, 0.135, 1.8, 4, 0.0),
                (0.86, 0.21, 0.47, 0.128, 2.0, 4, 0.0), (0.91, 0.205, 0.39, 0.12, 2.2, 4, 0.0),
                (0.95, 0.20, 0.33, 0.11, 2.4, 4, 0.0)],
        lamps=[(0.76, 0.925, lambda a: 0.028 + (a - 0.76) * 0.48, "lampu", 0.005)],
        signals=[((0.395, 0.098, 0.915), (0.03, 0.022, 0.012), -40)],
        hcover=[(0.02, 0.965, 1.005, 0.1, 3, 4), (0.08, 0.945, 1.035, 0.15, 3, 4), (0.16, 0.94, 1.05, 0.16, 3, 4),
                (0.26, 0.945, 1.065, 0.14, 2.8, 4), (0.34, 0.96, 1.075, 0.1, 2.5, 4), (0.40, 0.985, 1.085, 0.055, 2.2, 3),
                (0.435, 1.02, 1.08, 0.018, 2, 3)],
        grip=(0.1, 0.99, 0.16, 0.34), mirror=(0.2, 0.13, 1.055),
        deck=[(0.31, 0.26, 0.345, 0.13, 8, 6, 0.2), (0.24, 0.2, 0.35, 0.16, 8, 6, 0.25),
              (0.08, 0.18, 0.35, 0.165, 8, 6, 0.25), (-0.12, 0.175, 0.35, 0.16, 8, 6, 0.25),
              (-0.22, 0.19, 0.335, 0.13, 8, 6, 0.25), (-0.30, 0.22, 0.30, 0.07, 6, 6, 0.2)],
        mat=((0.1, 0, 0.352), (0.34, 0.27, 0.006)),
        rear_top=[(-0.02, 0.70), (-0.10, 0.71), (-0.29, 0.715), (-0.48, 0.725), (-0.66, 0.745), (-0.80, 0.77),
                  (-0.89, 0.79), (-0.925, 0.778)],
        rear_bot=[(-0.02, 0.335), (-0.10, 0.335), (-0.29, 0.42), (-0.48, 0.52), (-0.66, 0.60), (-0.80, 0.665),
                  (-0.89, 0.72), (-0.925, 0.75)],
        rear_w=[0.125, 0.145, 0.15, 0.148, 0.13, 0.1, 0.06, 0.022],
        rear_split=lambda x: 0.47 + (-0.05 - x) * 0.27,
        seat=[(0.035, 0.665, 0.715, 0.07, 3, 5), (-0.01, 0.655, 0.775, 0.128, 3, 5), (-0.12, 0.675, 0.778, 0.145, 3, 5),
              (-0.33, 0.69, 0.77, 0.15, 3, 5), (-0.52, 0.705, 0.79, 0.145, 3, 5), (-0.69, 0.725, 0.808, 0.125, 3, 5),
              (-0.78, 0.745, 0.805, 0.1, 3, 5), (-0.81, 0.76, 0.79, 0.05, 3, 5)],
        grab=[(-0.74, 0.775, 0.80, 0.12, 4, 4), (-0.82, 0.79, 0.825, 0.125, 4, 4), (-0.875, 0.80, 0.84, 0.105, 4, 4),
              (-0.905, 0.805, 0.835, 0.06, 4, 4)],
        tail=[(-0.875, 0.742, 0.795, 0.068, 3, 3), (-0.915, 0.748, 0.79, 0.056, 3, 3), (-0.94, 0.755, 0.78, 0.028, 3, 3)],
        tail_split=0.774,
        hugger=[(-0.78, 0.70), (-0.86, 0.70), (-0.995, 0.45), (-0.99, 0.41), (-0.96, 0.41), (-0.82, 0.645)],
        plate=(-1.0, 0, 0.445),
        cvt=[(0.06, 0.21, 0.33, 0.025, 3, 3, 0, 0.1), (0.0, 0.17, 0.37, 0.05, 3, 3, 0, 0.12),
             (-0.25, 0.16, 0.365, 0.055, 3, 3, 0, 0.13), (-0.55, 0.17, 0.345, 0.055, 3, 3, 0, 0.135),
             (-0.68, 0.19, 0.315, 0.045, 3, 3, 0, 0.13), (-0.725, 0.22, 0.285, 0.02, 3, 3, 0, 0.12)],
        airbox=[(-0.08, 0.36, 0.42, 0.04, 3, 3, 0, 0.13), (-0.28, 0.36, 0.47, 0.055, 3, 3, 0, 0.135),
                (-0.50, 0.36, 0.45, 0.05, 3, 3, 0, 0.135), (-0.57, 0.37, 0.41, 0.03, 3, 3, 0, 0.13)],
        shock=((-0.57, 0.17, 0.36), (-0.46, 0.16, 0.63)), peg=(-0.33, 0.39),
        muffler=((-0.38, -0.155, 0.24), (-0.42, -0.01, 0.15), 0.45),
        muffler_guard=[(-0.40, 0.23, 0.33, 0.012, 4, 4, 0, -0.218), (-0.55, 0.27, 0.40, 0.02, 4, 4, 0, -0.222),
                       (-0.72, 0.33, 0.45, 0.02, 4, 4, 0, -0.222), (-0.80, 0.37, 0.45, 0.012, 4, 4, 0, -0.218)],
    )
    matic2(kit, P)
    return kit


def build_matic_sporty():
    """Matik sporty 150 cc (acuan: skuter matik sporty populer generasi 2018). Proporsi dari blueprint ortografis
    model acuan (diamati, lalu dibangun ulang sendiri): tameng tinggi dengan wajah bersudut yang menjorok ke depan,
    lampu LED bertingkat, tutup setang ringkas bertanduk, spakbor depan melengkung panjang, bodi lebar dua warna,
    buntut pendek runcing, velg palang Y."""
    xr, xf, RR, RF = -0.64, 0.64, 0.258, 0.25
    kit = Kit("matic_sporty", Steer(xf, RF, 26.0, 0.03))
    P = dict(
        xr=xr, xf=xf, RR=RR, RF=RF, wr=0.1, wf=0.09, wheel="split5", disc=0.1, fork=(0.70, 0.56),
        # spakbor depan: lengkung panjang mengikuti ban, ujung depan runcing turun di depan roda
        fender=[(0.44, 0.535, 0.575, 0.06, 4, 4), (0.52, 0.548, 0.585, 0.078, 4, 3), (0.62, 0.548, 0.585, 0.08, 4, 3),
                (0.72, 0.528, 0.565, 0.075, 4, 3), (0.80, 0.49, 0.525, 0.06, 3, 3), (0.86, 0.44, 0.47, 0.035, 3, 3),
                (0.88, 0.415, 0.435, 0.012, 3, 3)],
        fender_top=[(0.46, 0.565, 0.59, 0.062, 4, 6), (0.56, 0.575, 0.598, 0.08, 4, 6), (0.66, 0.567, 0.588, 0.078, 4, 6),
                    (0.74, 0.545, 0.562, 0.06, 4, 6)],
        # tameng (penampang horizontal): bagian belakang lebar, hidung wajah runcing menjorok di z ~0.78
        shield=[(0.27, 0.335, 0.38, 0.14, 3, 5, -0.2), (0.34, 0.325, 0.405, 0.17, 2.8, 5, -0.3),
                (0.42, 0.315, 0.43, 0.19, 2.6, 5, -0.35), (0.50, 0.305, 0.48, 0.2, 2.4, 5, -0.35),
                (0.60, 0.295, 0.555, 0.2, 2.1, 5, -0.35), (0.70, 0.29, 0.64, 0.195, 1.9, 5, -0.35),
                (0.78, 0.285, 0.73, 0.185, 1.55, 5, -0.4), (0.84, 0.28, 0.68, 0.175, 1.7, 5, -0.35),
                (0.90, 0.275, 0.58, 0.16, 2.0, 5, -0.25), (0.96, 0.27, 0.47, 0.14, 2.2, 5, -0.2),
                (1.0, 0.27, 0.40, 0.12, 2.4, 5, -0.15)],
        shield_black_below=0.58,
        # wajah hitam (visor) + dua tingkat lensa LED + sein di sudut atas
        lamps=[(0.74, 0.985, lambda a: 0.04 + (a - 0.74) * 0.42, "gloss", 0.004),
               (0.79, 0.85, lambda a: 0.035 + (a - 0.79) * 0.8, "lampu", 0.008),
               (0.875, 0.95, lambda a: 0.075 + (a - 0.875) * 0.45, "lampu", 0.008)],
        signals=[((0.40, 0.165, 0.975), (0.032, 0.022, 0.012), -40)],
        # tutup setang ringkas: belakang hitam berpanel meter, depan cat dengan 'tanduk' naik di depan
        hcover=[(0.15, 0.97, 1.03, 0.1, 3, 4), (0.20, 0.95, 1.07, 0.15, 3, 4), (0.28, 0.95, 1.09, 0.16, 3, 4),
                (0.36, 0.96, 1.10, 0.13, 2.6, 4), (0.42, 0.98, 1.08, 0.08, 2.3, 3), (0.45, 1.0, 1.05, 0.03, 2, 3)],
        hcover_black_x=0.3,
        grip=(0.2, 0.995, 0.17, 0.345), mirror=(0.3, 0.14, 1.07),
        deck=[(0.36, 0.25, 0.365, 0.15, 8, 6, 0.2), (0.28, 0.2, 0.37, 0.19, 8, 6, 0.25),
              (0.08, 0.19, 0.37, 0.195, 8, 6, 0.25), (-0.12, 0.2, 0.37, 0.19, 8, 6, 0.25),
              (-0.24, 0.22, 0.35, 0.15, 8, 6, 0.25), (-0.32, 0.24, 0.31, 0.08, 6, 6, 0.2)],
        deck_paint=lambda p, n: None if abs(n.y) > 0.6 and p.z < 0.345 else "plastik",
        mat=((0.14, 0, 0.373), (0.36, 0.3, 0.006)),
        rear_top=[(-0.03, 0.70), (-0.10, 0.705), (-0.30, 0.73), (-0.55, 0.77), (-0.75, 0.82), (-0.85, 0.85),
                  (-0.90, 0.86), (-0.93, 0.85)],
        rear_bot=[(-0.03, 0.40), (-0.10, 0.41), (-0.30, 0.50), (-0.50, 0.58), (-0.70, 0.65), (-0.85, 0.72),
                  (-0.90, 0.78), (-0.93, 0.82)],
        rear_w=[0.165, 0.19, 0.2, 0.2, 0.185, 0.13, 0.07, 0.025],
        rear_split=lambda x: 0.6 + (-0.1 - x) * 0.14,
        seat=[(0.07, 0.69, 0.73, 0.08, 3, 5), (0.03, 0.685, 0.745, 0.135, 3, 5), (-0.10, 0.70, 0.765, 0.15, 3, 5),
              (-0.35, 0.73, 0.80, 0.155, 3, 5), (-0.60, 0.78, 0.855, 0.15, 3, 5), (-0.76, 0.82, 0.88, 0.13, 3, 5),
              (-0.83, 0.84, 0.88, 0.09, 3, 5), (-0.85, 0.85, 0.873, 0.04, 3, 5)],
        grab=[(-0.74, 0.86, 0.885, 0.15, 4, 4), (-0.82, 0.865, 0.895, 0.15, 4, 4), (-0.89, 0.86, 0.895, 0.12, 4, 4),
              (-0.93, 0.855, 0.885, 0.07, 4, 4)],
        tail=[(-0.88, 0.80, 0.86, 0.075, 3, 3), (-0.915, 0.805, 0.855, 0.06, 3, 3), (-0.94, 0.81, 0.845, 0.03, 3, 3)],
        tail_split=0.835,
        hugger=[(-0.80, 0.70), (-0.86, 0.70), (-0.99, 0.37), (-0.985, 0.33), (-0.955, 0.33), (-0.82, 0.64)],
        plate=(-0.995, 0, 0.36),
        cvt=[(0.06, 0.21, 0.34, 0.025, 3, 3, 0, 0.1), (0.0, 0.17, 0.38, 0.05, 3, 3, 0, 0.12),
             (-0.25, 0.155, 0.375, 0.056, 3, 3, 0, 0.13), (-0.56, 0.165, 0.355, 0.056, 3, 3, 0, 0.135),
             (-0.69, 0.185, 0.32, 0.045, 3, 3, 0, 0.13), (-0.735, 0.22, 0.29, 0.02, 3, 3, 0, 0.12)],
        cvt_col="alu_gelap",
        airbox=[(-0.08, 0.37, 0.43, 0.04, 3, 3, 0, 0.13), (-0.28, 0.37, 0.48, 0.056, 3, 3, 0, 0.135),
                (-0.50, 0.37, 0.46, 0.05, 3, 3, 0, 0.135), (-0.57, 0.38, 0.42, 0.03, 3, 3, 0, 0.13)],
        shock=((-0.59, 0.17, 0.36), (-0.50, 0.16, 0.66)), peg=(-0.34, 0.42),
        muffler=((-0.40, -0.16, 0.25), (-0.42, -0.01, 0.17), 0.46),
        muffler_guard=[(-0.42, 0.24, 0.34, 0.012, 4, 4, 0, -0.223), (-0.58, 0.28, 0.41, 0.02, 4, 4, 0, -0.227),
                       (-0.75, 0.34, 0.46, 0.02, 4, 4, 0, -0.227), (-0.83, 0.38, 0.46, 0.012, 4, 4, 0, -0.223)],
    )
    matic2(kit, P)
    return kit


# ---------------------------------------------------------------- bagian berbasis data
def _my(v):
    return Vector((v[0], -v[1], v[2]))


def _mirror_paint(fn, s):
    """fn pewarna untuk salinan cermin (Y dibalik) agar pola warna ikut tercermin."""
    if fn is None or s > 0:
        return fn
    return lambda p, n: fn(Vector((p.x, -p.y, p.z)), Vector((n.x, -n.y, n.z)))


def parts(kit, spec):
    """Bangun daftar bagian. Tiap item: (jenis, grup "b"/"k", argumen..., opsi dict). opsi "m": cermin di Y.

    shell : (profil, hw, warna, opsi[y, r, fil, steps, taper, bend])   bend: x -= bend * y^2 (tameng melengkung)
    tube  : (titik3d, radius, warna, opsi[fil, seg])
    lathe : (pusat, sumbu, profil, warna, opsi[closed, seg])
    box   : (pusat, ukuran, warna, opsi[rot])
    blob  : (pusat, radii, warna, opsi[zcut, rot])
    """
    for item in spec:
        kind, grp, *args = item
        o = args[-1] if isinstance(args[-1], dict) else {}
        if o:
            args = args[:-1]
        b = kit.body if grp == "b" else kit.steer
        for s in ((1, -1) if o.get("m") else (1,)):
            if kind == "shell":
                prof, hw, col = args
                yy = o.get("y", 0.0) * s
                f = shell(b, prof, hw, col, y=yy, r=o.get("r", 0.03), fil=o.get("fil", 0.03), steps=o.get("steps", 3),
                          taper=o.get("taper"), paint=_mirror_paint(o.get("paint"), s))
                if o.get("bend"):
                    k = o["bend"]
                    deform(f, lambda co, k=k: Vector((co.x - k * co.y * co.y, co.y, co.z)))
                if o.get("bend_y"):  # panel samping melengkung: atas & bawah menekuk ke dalam
                    ky, zc = o["bend_y"]
                    deform(f, lambda co, ky=ky, zc=zc: Vector((co.x, co.y - math.copysign(ky * (co.z - zc) ** 2, co.y),
                                                               co.z)))
            elif kind == "loft":
                stations, col = args
                st_ = [_station(q) for q in stations]
                if s < 0:
                    st_ = [q[:7] + (-q[7],) for q in st_]
                f = loft(b, st_, col, axis=o.get("axis", "x"), seg=o.get("seg", 28), samples=o.get("samples", 5),
                         caps=o.get("caps", True), paint=_mirror_paint(o.get("paint"), s))
                if o.get("bend_z"):  # lengkung penampang: tengah lebih tinggi dari tepi (kaca depan)
                    kz = o["bend_z"]
                    deform(f, lambda co, kz=kz: Vector((co.x, co.y, co.z - kz * co.y * co.y)))
            elif kind == "tube":
                pts, rad, col = args
                pts = [Vector(q) if s > 0 else _my(q) for q in pts]
                tube(b, pts, rad, col, seg=o.get("seg", 8), fil=o.get("fil", 0.0))
            elif kind == "lathe":
                c, ax, prof, col = args
                c, ax = (Vector(c), Vector(ax)) if s > 0 else (_my(c), _my(ax))
                lathe(b, c, ax, prof, col, seg=o.get("seg", 20), closed=o.get("closed", True))
            elif kind == "box":
                c, size, col = args
                rot = o.get("rot", (0, 0, 0))
                c = Vector(c) if s > 0 else _my(c)
                b.box(c, size, col, rot=rot if s > 0 else (-rot[0], rot[1], -rot[2]))
            elif kind == "blob":
                c, radii, col = args
                rot = o.get("rot", (0, 0, 0))
                c = Vector(c) if s > 0 else _my(c)
                f = b.sphere(c, radii, col, segments=o.get("seg", 16), rings=o.get("rings", 10), smooth=True,
                             rot=rot if s > 0 else (-rot[0], rot[1], -rot[2]))
                if o.get("zcut") is not None:
                    for v in {v for ff in f for v in ff.verts}:
                        v.co.z = max(v.co.z, o["zcut"])


def headlamp_round(b, c, r, axis=(1, 0, -0.08), bezel="krom"):
    """Lampu bulat: bingkai + lensa, menghadap `axis`."""
    lathe(b, c, axis, [(r * 0.8, -0.03), (r + 0.006, -0.03), (r + 0.01, 0.0), (r + 0.004, 0.012), (r * 0.86, 0.008)],
          bezel, seg=24, closed=True)
    lathe(b, c, axis, [(0.001, -0.02), (r * 0.88, -0.02), (r * 0.88, 0.004), (r * 0.5, 0.014), (0.001, 0.016)],
          "lampu", seg=24, closed=True)


# ---------------------------------------------------------------- skuter (gaya Eropa, bodi monokok)
def _bend(faces, k):
    """Tekuk lembaran: x -= k * y^2 (tameng kaki cekung ke arah pengendara)."""
    return deform(faces, lambda co: Vector((co.x - k * co.y * co.y, co.y, co.z)))


def vespa(kit, P):
    """Skuter bodi monokok (data P): dek ber-list karet, tameng kaki melengkung ber-list krom, dasi klakson,
    gembungan belakang kiri-kanan (roda di antaranya), jok berlis, spakbor depan besar & lengan tunggal kiri."""
    b, k, st = kit.body, kit.steer, kit.st
    xr, xf, RR, RF, rim = P["xr"], P["xf"], P["RR"], P["RF"], P["rim"]
    wheel(b, xr, RR, rim, P["wr"], P["wheel"], rim=P["rim_col"], hub_w=0.1)
    wheel(k, xf, RF, rim, P["wf"], P["wheel"], rim=P["rim_col"], disc=P.get("disc"), hub_w=0.1)
    if P.get("disc"):
        caliper(k, (xf, 0, RF), P["disc"][1], P["wf"], 150, P["disc"][0])
    # suspensi depan: tabung kemudi + lengan tunggal kiri + shock
    yl = P["wf"] / 2 + 0.03
    ax = st.axle
    tube(k, [st.at(P["column_top"]), st.at(RF + 0.14)], 0.026, P.get("column_col", "plastik"), seg=10)
    tube(k, [st.at(RF + 0.16), st.at(RF + 0.15, 0.0, yl), ax + Vector((-0.09, yl, 0.06)), ax + Vector((0, yl, 0))],
         0.022, "plastik", seg=10, fil=0.04)
    tube(k, [st.at(RF + 0.15, 0.05, yl + 0.025), ax + Vector((-0.02, yl + 0.025, 0.05))], 0.017,
         P.get("shock_col", "alu_gelap"), seg=8)
    lathe(k, ax + Vector((0, yl + 0.02, 0)), (0, 1, 0), [(0.01, 0), (0.045, 0), (0.05, 0.012), (0.03, 0.025),
                                                        (0.01, 0.026)], P.get("hubcap", "alu"), seg=16)
    # spakbor depan besar (ikut kemudi): pita lengkung bertepi sangat bulat
    f0, f1 = P["fender"]
    fi, fo = P.get("fender_r", (0.03, 0.085))
    shell(k, arc(xf, RF, RF + fo, f0, f1, 14) + arc(xf, RF, RF + fi, f1, f0, 14), P["fender_hw"], PAINT,
          r=0.075, fil=0.02, steps=4)
    for sgn in (1, -1):  # sisi spakbor yang turun menutup bahu ban
        shell(k, arc(xf, RF, RF + fo - 0.015, f0 + 6, f1 - 12, 12) + arc(xf, RF, RF + 0.012, f1 - 12, f0 + 6, 12),
              0.006, PAINT, y=sgn * (P["fender_hw"] - 0.012), r=0.005, fil=0.01)
    # dek: lantai datar (bawah hitam), list karet, list samping
    fx0, fx1, fz = P["floor"]
    loft(b, [(fx1, fz - 0.07, fz, P["floor_hw"] - 0.02, 8, 4), (fx1 - 0.05, fz - 0.09, fz, P["floor_hw"], 8, 4),
             (fx0 + 0.05, fz - 0.09, fz, P["floor_hw"], 8, 4), (fx0, fz - 0.07, fz, P["floor_hw"] - 0.02, 8, 4)],
         PAINT, seg=28, samples=3, paint=lambda p, n: "plastik" if n.z < -0.3 else None)
    for i in range(6):
        yy = (i - 2.5) * P["floor_hw"] * 0.27
        b.box(((fx0 + fx1) / 2, yy, fz + 0.004), (fx1 - fx0 - 0.08, 0.022, 0.01), "ban")
    for sgn in (1, -1):
        tube(b, [(fx0 + 0.03, sgn * (P["floor_hw"] - 0.01), fz + 0.004), (fx1 - 0.03, sgn * (P["floor_hw"] - 0.01),
                                                                        fz + 0.004)], 0.009, P.get("rail", "alu"),
             seg=6)
    # tameng kaki: lembaran tebal yang ditekuk + list krom di tepinya
    leg = P["legshield"]
    _bend(loft(b, leg, PAINT, axis="z", seg=28, samples=5), P["bend"])
    at = loft_eval(leg)
    edge = []
    for i in range(13):
        z = leg[0][0] + (leg[-1][0] - leg[0][0]) * i / 12
        q = at(z)
        w = q[3]
        edge.append((q[1] + (q[2] - q[1]) * 0.5 - P["bend"] * w * w, w + 0.004, z))
    for sgn in (1, -1):
        tube(b, [(x, sgn * y, z) for x, y, z in edge], 0.009, P.get("trim", "krom"), seg=6)
    # dasi klakson (punggung menonjol di tengah muka tameng) + kisi
    loft(b, P["horncast"], PAINT, axis="z", seg=24, samples=5)
    parts(kit, P.get("parts", ()))
    # bodi belakang: terowongan tengah + gembungan kiri-kanan + jok berlis
    loft(b, P["rear"], PAINT, seg=32, samples=5)
    if P.get("waist"):  # lekuk 'C' di muka bodi belakang: maju di lantai & jok, masuk di tengah
        loft(b, P["waist"], PAINT, axis="z", seg=28, samples=5)
    for sgn in (1, -1):
        st_ = [q[:7] + (sgn * q[7],) for q in (_station(q) for q in P["cowl"])]
        loft(b, st_, PAINT, seg=32, samples=5,
             paint=(lambda p, n, sg=sgn: P["cowl_trim"] if n.z < -0.55 else None) if P.get("cowl_trim") else None)
    loft(b, P["seat"], P.get("seat_col", "jok"), seg=32, samples=5)
    if P.get("piping"):
        at = loft_eval(P["seat"])
        xs = [P["seat"][0][0] + (P["seat"][-1][0] - P["seat"][0][0]) * i / 16 for i in range(17)]
        for sgn in (1, -1):
            pts = []
            for x in xs:
                q = at(x)
                pts.append((x, sgn * (q[3] - 0.004), q[1] + (q[2] - q[1]) * 0.55))
            tube(b, pts, 0.005, P["piping"], seg=5)
    # standar tengah turun (skuter parkir tegak)
    center_stand(b, P["stand_x"], 0.2, w=0.12, down=True)
    # setang: pegangan keluar dari kepala setang, tuas, spion
    gx, gz, gy0, gy1 = P["grip"]
    for sgn in (1, -1):
        g0, g1 = Vector((gx + 0.03, sgn * gy0, gz + 0.004)), Vector((gx, sgn * gy1, gz))
        tube(k, [g0, g1], 0.018, "plastik", seg=10)
        k.sphere(g1 + (g1 - g0).normalized() * 0.008, (0.019, 0.019, 0.019), P.get("bar_end", "alu"), segments=8,
                 rings=6)
        lever(k, (gx + 0.05, sgn * (gy0 + 0.01), gz + 0.01), sgn, length=gy1 - gy0, color=P.get("lever", "alu"))
        mb = P.get("mirror")
        if mb:
            mirror(k, (mb[0], sgn * mb[1], mb[2]), sgn, h=P.get("mirror_h", 0.18), out=0.09,
                   head=P.get("mirror_head", (0.05, 0.075, 0.04)), color=P.get("mirror_col", "plastik"))
    plate(b, P["plate"], tilt=P.get("plate_tilt", -8), facing=-1)


def build_skuter_modern():
    """Skuter modern 150 cc gaya Eropa (acuan: skuter bodi baja modern dengan lampu trapesium di setang): tameng
    melengkung ber-list krom, dasi dengan garis krom, sein vertikal di sudut bawah tameng, spakbor depan besar,
    gembungan belakang mulus, jok berlis putih, velg 12 inci palang lima, knalpot kanan berpelindung perak."""
    xr, xf, RF, RR = -0.667, 0.667, 0.229, 0.236
    kit = Kit("skuter_modern", Steer(xf, RF, 24.0, 0.04))
    lamp = _panel((0.385, 1.105), (0.44, 1.03))
    P = dict(
        xr=xr, xf=xf, RF=RF, RR=RR, rim=0.152, wf=0.11, wr=0.12, wheel="split5", rim_col="velg", disc=(0.1, -1),
        column_top=0.5, fender=(24, 150), fender_r=(0.03, 0.07), fender_hw=0.095, floor=(-0.22, 0.37, 0.305), floor_hw=0.19,
        legshield=[(0.29, 0.37, 0.42, 0.25, 3, 3), (0.45, 0.355, 0.405, 0.255, 3, 3), (0.62, 0.33, 0.38, 0.245, 3, 3),
                   (0.80, 0.30, 0.345, 0.225, 3, 3), (0.94, 0.275, 0.315, 0.2, 3, 3), (1.0, 0.265, 0.30, 0.17, 3, 3)],
        bend=1.5,
        horncast=[(0.48, 0.40, 0.44, 0.03, 2.5, 3), (0.56, 0.385, 0.475, 0.05, 2.5, 3), (0.70, 0.355, 0.455, 0.058, 2.5, 3),
                  (0.86, 0.315, 0.405, 0.058, 2.5, 3), (0.98, 0.285, 0.35, 0.05, 2.5, 3)],
        rear=[(-0.16, 0.30, 0.64, 0.13, 3, 4), (-0.24, 0.40, 0.70, 0.14, 3, 4), (-0.45, 0.50, 0.725, 0.15, 3, 4),
              (-0.68, 0.52, 0.73, 0.14, 3, 4), (-0.83, 0.53, 0.71, 0.11, 3, 4), (-0.89, 0.56, 0.67, 0.07, 3, 4)],
        cowl=[(-0.17, 0.31, 0.46, 0.04, 2.2, 2.6, -0.2, 0.17), (-0.24, 0.32, 0.62, 0.105, 2.2, 2.6, -0.25, 0.185),
              (-0.40, 0.33, 0.70, 0.13, 2.2, 2.6, -0.3, 0.19), (-0.62, 0.34, 0.715, 0.14, 2.2, 2.6, -0.32, 0.19),
              (-0.78, 0.38, 0.69, 0.125, 2.2, 2.6, -0.3, 0.18), (-0.87, 0.45, 0.62, 0.075, 2.2, 2.6, -0.2, 0.16),
              (-0.905, 0.52, 0.58, 0.03, 2.2, 2.6, -0.1, 0.14)],
        seat=[(-0.18, 0.70, 0.74, 0.1, 3, 5), (-0.24, 0.70, 0.79, 0.145, 3, 5), (-0.40, 0.715, 0.795, 0.16, 3, 5),
              (-0.58, 0.72, 0.795, 0.16, 3, 5), (-0.76, 0.725, 0.80, 0.145, 3, 5), (-0.85, 0.73, 0.79, 0.11, 3, 5),
              (-0.875, 0.74, 0.775, 0.06, 3, 5)],
        piping="lampu",
        stand_x=-0.28, grip=(0.2, 1.065, 0.12, 0.34), mirror=(0.25, 0.11, 1.1), plate=(-0.925, 0, 0.5),
        parts=[
            # garis krom (chevron) di dasi + kisi klakson
            *[("box", "b", (0.47 - 0.012 * i, 0.0, 0.58 + 0.035 * i), (0.012, 0.07, 0.008), "krom",
               {"rot": (0, 25, 0)}) for i in range(3)],
            # rak depan hitam di muka tameng
            ("tube", "b", [(0.40, 0.13, 0.64), (0.335, 0.13, 0.92)], 0.008, "plastik", {"m": 1}),
            ("tube", "b", [(0.335, 0.13, 0.92), (0.335, -0.13, 0.92)], 0.008, "plastik"),
            ("tube", "b", [(0.40, 0.13, 0.64), (0.40, -0.13, 0.64)], 0.008, "plastik"),
            *[("tube", "b", [(0.40 - 0.065 * t, 0.13, 0.64 + 0.28 * t), (0.40 - 0.065 * t, -0.13, 0.64 + 0.28 * t)],
               0.006, "plastik") for t in (0.25, 0.5, 0.75)],
            *[("tube", "b", [(0.40, y, 0.64), (0.335, y, 0.92)], 0.005, "plastik") for y in (-0.065, 0.0, 0.065)],
            ("tube", "b", [(0.40, 0.13, 0.64), (0.37, 0.13, 0.62)], 0.007, "plastik", {"m": 1}),
            ("tube", "b", [(0.335, 0.13, 0.92), (0.305, 0.13, 0.90)], 0.007, "plastik", {"m": 1}),
            # sein depan vertikal di sudut bawah tameng
            ("blob", "b", (0.335, 0.215, 0.42), (0.022, 0.03, 0.06), "lampu", {"m": 1, "seg": 14, "rings": 8}),
            ("blob", "b", (0.33, 0.215, 0.39), (0.02, 0.026, 0.025), "sein", {"m": 1, "seg": 12, "rings": 6}),
            # lampu belakang + sein belakang
            ("loft", "b", [(-0.86, 0.585, 0.655, 0.075, 3, 3), (-0.905, 0.59, 0.65, 0.06, 3, 3),
                           (-0.92, 0.598, 0.642, 0.03, 3, 3)], "merah"),
            ("blob", "b", (-0.87, 0.105, 0.62), (0.025, 0.02, 0.015), "sein", {"m": 1}),
            # pegangan krom belakang
            ("tube", "b", [(-0.66, 0.14, 0.77), (-0.80, 0.13, 0.79), (-0.89, 0.08, 0.80), (-0.90, -0.08, 0.80),
                           (-0.80, -0.13, 0.79), (-0.66, -0.14, 0.77)], 0.012, "krom", {"fil": 0.05}),
            # mesin CVT kiri (perak), knalpot kanan + pelindung perak
            ("loft", "b", [(-0.16, 0.17, 0.30, 0.03, 3, 3, 0, 0.1), (-0.25, 0.15, 0.34, 0.05, 3, 3, 0, 0.12),
                           (-0.55, 0.16, 0.34, 0.05, 3, 3, 0, 0.125), (-0.70, 0.18, 0.30, 0.04, 3, 3, 0, 0.12),
                           (-0.74, 0.21, 0.27, 0.02, 3, 3, 0, 0.11)], "alu"),
            ("tube", "b", [(-0.05, -0.04, 0.20), (-0.15, -0.09, 0.14), (-0.32, -0.17, 0.2), (-0.38, -0.17, 0.25)],
             0.018, "knalpot", {"fil": 0.06}),
            ("lathe", "b", (-0.38, -0.17, 0.25), (-math.cos(0.15), 0, math.sin(0.15)),
             [(0.02, 0.0), (0.058, 0.03), (0.065, 0.1), (0.065, 0.36), (0.05, 0.42), (0.02, 0.42)], "besi"),
            ("loft", "b", [(-0.40, 0.22, 0.31, 0.012, 4, 4, 0, -0.243), (-0.55, 0.24, 0.35, 0.02, 4, 4, 0, -0.247),
                           (-0.72, 0.27, 0.37, 0.02, 4, 4, 0, -0.247), (-0.78, 0.29, 0.36, 0.012, 4, 4, 0, -0.243)],
             "alu"),
            ("tube", "b", [(-0.62, -0.10, 0.30), (-0.47, -0.10, 0.50)], 0.022, "besi"),
            # kepala setang: lampu trapesium berbingkai krom + panel meter
            ("loft", "k", [(0.15, 1.01, 1.08, 0.085, 3, 4), (0.22, 0.995, 1.12, 0.12, 3, 4),
                           (0.32, 1.0, 1.125, 0.12, 3, 4), (0.40, 1.02, 1.11, 0.1, 2.6, 4),
                           (0.435, 1.035, 1.095, 0.075, 2.4, 4)], PAINT),
            ("shell", "k", _band(lamp, 0.02, 0.98, -0.01, 0.014), 0.088, "krom",
             {"r": 0.012, "fil": 0.01, "taper": (0, 0, 1.03, 2.2)}),
            ("shell", "k", _band(lamp, 0.1, 0.9, -0.01, 0.02), 0.075, "lampu",
             {"r": 0.01, "fil": 0.008, "taper": (0, 0, 1.03, 2.2)}),
            ("shell", "k", [(0.2, 1.115), (0.31, 1.125), (0.30, 1.148), (0.21, 1.142)], 0.075, "gloss",
             {"r": 0.02, "fil": 0.02}),
        ],
    )
    vespa(kit, P)
    return kit


def build_skuter_klasik():
    """Skuter klasik bodi baja 150 cc (acuan: skuter Eropa 1960-an). Proporsi dari blueprint ortografis model
    acuan (diamati, lalu dibangun ulang sendiri): tameng kaki lurus melengkung ke depan di tengah, dasi klakson,
    kepala setang rendah dengan lampu bulat berbingkai krom dan stang lebar, spakbor depan besar sampai setinggi as,
    gembungan belakang ramping berkisi pendingin, jok panjang berlis, velg pelat 10 inci, lampu belakang krom."""
    xr, xf, RF, RR = -0.61, 0.615, 0.205, 0.205
    # lengan ayun depan membuntut: as roda di belakang sumbu kemudi (offset negatif)
    kit = Kit("skuter_klasik", Steer(xf, RF, 22.0, -0.05))
    P = dict(
        xr=xr, xf=xf, RF=RF, RR=RR, rim=0.127, wf=0.1, wr=0.1, wheel="disc", rim_col="alu", disc=None,
        column_top=0.93, column_col="plastik", fender=(14, 168), fender_r=(0.035, 0.105), fender_hw=0.095,
        hubcap="krom", rail="alu", bar_end="krom", lever="krom", mirror_col="krom", mirror_head=(0.012, 0.055, 0.045),
        mirror_h=0.18, floor=(-0.2, 0.33, 0.355), floor_hw=0.2,
        # tameng kaki (penampang horizontal): menonjol ke depan di tengah tinggi, panel lurus +/-0.22
        legshield=[(0.34, 0.30, 0.345, 0.2, 3, 3), (0.45, 0.346, 0.40, 0.215, 3, 3), (0.60, 0.376, 0.44, 0.22, 3, 3),
                   (0.72, 0.36, 0.425, 0.22, 3, 3), (0.82, 0.31, 0.375, 0.21, 3, 3), (0.90, 0.28, 0.33, 0.18, 3, 3),
                   (0.95, 0.27, 0.31, 0.13, 3, 3)],
        bend=0.4,
        horncast=[(0.52, 0.415, 0.47, 0.03, 2.5, 3), (0.62, 0.43, 0.495, 0.045, 2.5, 3), (0.76, 0.39, 0.45, 0.045, 2.5, 3),
                  (0.88, 0.32, 0.37, 0.04, 2.5, 3), (0.93, 0.29, 0.33, 0.03, 2.5, 3)],
        # bodi belakang: terowongan tengah + gembungan ramping kiri-kanan (lebar total +/-0.22)
        rear=[(-0.18, 0.34, 0.60, 0.11, 3, 4), (-0.26, 0.42, 0.665, 0.12, 3, 4), (-0.45, 0.46, 0.68, 0.13, 3, 4),
              (-0.68, 0.46, 0.68, 0.125, 3, 4), (-0.80, 0.48, 0.65, 0.1, 3, 4), (-0.86, 0.50, 0.60, 0.06, 3, 4)],
        cowl=[(-0.19, 0.31, 0.44, 0.04, 2.4, 2.4, -0.1, 0.09), (-0.27, 0.30, 0.60, 0.085, 2.4, 2.4, -0.2, 0.11),
              (-0.42, 0.30, 0.66, 0.105, 2.4, 2.4, -0.25, 0.115), (-0.62, 0.30, 0.675, 0.105, 2.4, 2.4, -0.25, 0.115),
              (-0.78, 0.31, 0.64, 0.095, 2.4, 2.4, -0.2, 0.11), (-0.86, 0.34, 0.55, 0.065, 2.4, 2.4, -0.1, 0.1),
              (-0.89, 0.40, 0.48, 0.025, 2.4, 2.4, 0.0, 0.08)],
        seat=[(0.01, 0.69, 0.75, 0.1, 3, 5), (-0.04, 0.675, 0.805, 0.14, 3, 5), (-0.20, 0.68, 0.81, 0.145, 3, 5),
              (-0.45, 0.68, 0.81, 0.145, 3, 5), (-0.65, 0.68, 0.81, 0.14, 3, 5), (-0.71, 0.69, 0.80, 0.11, 3, 5),
              (-0.73, 0.70, 0.78, 0.05, 3, 5)],
        piping="lampu",
        waist=[(0.355, -0.21, 0.02, 0.18, 2.6, 4), (0.42, -0.21, -0.07, 0.17, 2.6, 4), (0.50, -0.21, -0.12, 0.155, 2.6, 4),
               (0.58, -0.21, -0.11, 0.14, 2.6, 4), (0.64, -0.21, -0.05, 0.13, 2.6, 4), (0.675, -0.21, 0.0, 0.12, 2.6, 4)],
        stand_x=-0.22, grip=(0.22, 0.93, 0.1, 0.33), mirror=None, plate=(-0.885, 0, 0.36),
        parts=[
            # kisi klakson krom di dasi
            ("shell", "b", [(0.47, 0.60), (0.505, 0.61), (0.515, 0.54), (0.48, 0.53)], 0.035, "krom",
             {"r": 0.01, "fil": 0.008}),
            *[("box", "b", (0.507, 0.0, 0.548 + i * 0.02), (0.012, 0.056, 0.006), "gloss", {"rot": (0, -10, 0)})
              for i in range(3)],
            # mahkota krom di puncak spakbor depan
            ("box", "k", (0.615 + 0.31 * math.cos(1.25), 0, RF + 0.31 * math.sin(1.25)), (0.1, 0.01, 0.012), "krom",
             {"rot": (0, 18, 0)}),
            # kisi pendingin di gembungan kanan
            *[("box", "b", (-0.52 - 0.02 * i, -0.222, 0.40 + i * 0.03), (0.15, 0.012, 0.008), "gloss")
              for i in range(4)],
            # lampu belakang krom + lensa merah di punggung bodi
            ("lathe", "b", (-0.835, 0, 0.55), (-0.95, 0, 0.3),
             [(0.001, 0.0), (0.05, 0.0), (0.055, 0.02), (0.045, 0.032), (0.001, 0.032)], "krom", {"seg": 18}),
            ("lathe", "b", (-0.835, 0, 0.55), (-0.95, 0, 0.3),
             [(0.001, 0.028), (0.04, 0.028), (0.037, 0.042), (0.001, 0.046)], "merah", {"seg": 18}),
            # mesin & knalpot di bawah bodi kanan
            ("loft", "b", [(-0.20, 0.17, 0.30, 0.04, 3, 3, 0, -0.06), (-0.30, 0.13, 0.32, 0.07, 3, 3, 0, -0.08),
                           (-0.55, 0.14, 0.31, 0.07, 3, 3, 0, -0.08), (-0.66, 0.17, 0.26, 0.04, 3, 3, 0, -0.07)],
             "alu_gelap"),
            ("lathe", "b", (-0.05, -0.10, 0.20), (-1, 0, -0.02),
             [(0.02, 0.0), (0.04, 0.02), (0.045, 0.06), (0.045, 0.22), (0.03, 0.26), (0.02, 0.26)], "besi"),
            ("tube", "b", [(-0.36, -0.16, 0.30), (-0.30, -0.2, 0.34), (-0.20, -0.21, 0.40)], 0.012, "krom",
             {"fil": 0.03}),
            ("tube", "b", [(-0.56, -0.1, 0.28), (-0.44, -0.1, 0.48)], 0.022, "besi"),
            # kepala setang klasik: rendah & ramping, spidometer oval di atas
            ("loft", "k", [(0.20, 0.905, 0.95, 0.05, 2.6, 3), (0.26, 0.895, 0.97, 0.09, 2.6, 3),
                           (0.33, 0.90, 0.985, 0.1, 2.6, 3), (0.40, 0.91, 0.99, 0.085, 2.4, 3),
                           (0.43, 0.925, 0.98, 0.06, 2.2, 3)], PAINT),
            ("lathe", "k", (0.29, 0, 0.982), (-0.35, 0, 1),
             [(0.001, 0.0), (0.035, 0.0), (0.04, 0.01), (0.036, 0.018), (0.001, 0.018)], "krom", {"seg": 18}),
            ("lathe", "k", (0.29, 0, 0.982), (-0.35, 0, 1),
             [(0.001, 0.016), (0.031, 0.016), (0.031, 0.021), (0.001, 0.023)], "lampu", {"seg": 18}),
        ],
    )
    vespa(kit, P)
    headlamp_round(kit.steer, (0.445, 0, 0.962), 0.062)
    return kit


# ---------------------------------------------------------------- motor sport (rangka + mesin terlihat)
def sport2(kit, P):
    """Motor sport (data P): velg 17 inci, garpu teleskopik, rangka pipa, mesin dua silinder berpendingin cairan,
    radiator, swingarm, rantai kiri, knalpot kanan, standar samping kiri. Panel bodi dari P["parts"]."""
    b, k, st = kit.body, kit.steer, kit.st
    xr, xf, RR, RF = P["xr"], P["xf"], P["RR"], P["RF"]
    wheel(b, xr, RR, 0.216, P["wr"], P["wheel"], rim=P.get("rim_col", "velg"), disc=(0.11, -1, "petal"), hub_w=0.16,
          seg=36)
    caliper(b, (xr, 0, RR), -1, P["wr"], 25, 0.11)
    wheel(k, xf, RF, 0.216, P["wf"], P["wheel"], rim=P.get("rim_col", "velg"), disc=(0.148, -1, "petal"), hub_w=0.14,
          seg=36)
    caliper(k, (xf, 0, RF), -1, P["wf"], 150, 0.148, color=P.get("caliper", "alu_gelap"))
    # garpu: tabung atas & bawah + segitiga atas & bawah
    ft, fm, fy = P["fork_top"], P["fork_mid"], 0.1
    rk = -math.degrees(st.rake)
    for sgn in (1, -1):
        y = sgn * fy
        tube(k, [st.at(ft + 0.03, st.offset, y), st.at(fm, st.offset, y)], P["fork_r"][0], P["fork_col"][0], seg=12)
        tube(k, [st.at(fm + 0.01, st.offset, y), st.at(RF - 0.02, st.offset, y)], P["fork_r"][1], P["fork_col"][1],
             seg=12)
        k.box(st.at(RF, st.offset - 0.01, y), (0.07, 0.05, 0.07), "alu_gelap", rot=(0, rk, 0))
    for z, h in ((ft, 0.035), (ft - 0.15, 0.04)):
        k.box(st.at(z, st.offset * 0.5), (0.11, 2 * fy + 0.08, h), "alu_gelap", rot=(0, rk, 0))
    tube(b, [st.at(ft - 0.17), st.at(ft - 0.02)], 0.045, "besi", seg=12)
    loft(k, P["fender"], P.get("fender_col", PAINT), samples=4)
    # rangka
    for path, rad in P["frame"]:
        for sgn in (1, -1):
            tube(b, [Vector((x, sgn * y, z)) for x, y, z in path], rad, "besi", seg=8, fil=0.05)
    # mesin: bak mesin, blok silinder bersirip miring ke depan, kepala silinder, tutup kopling & magnet
    loft(b, [(0.27, 0.22, 0.42, 0.09, 4, 4), (0.16, 0.14, 0.46, 0.12, 4, 4), (-0.06, 0.14, 0.48, 0.12, 4, 4),
             (-0.20, 0.20, 0.42, 0.1, 4, 4)], P.get("case_col", "besi"), seg=24, samples=3)
    if not P.get("engine_hidden"):   # fairing penuh menutup blok silinder & tutup samping: tidak perlu dibuat
        _sport_cylinder(b, [(0.10, 0.47), (0.28, 0.41), (0.36, 0.60), (0.19, 0.67)])
        lathe(b, (0.0, -0.13, 0.32), (0, -1, 0), [(0.001, 0), (0.09, 0), (0.095, 0.02), (0.08, 0.035), (0.001, 0.04)],
              "alu_gelap", seg=20)
        lathe(b, (0.1, 0.13, 0.3), (0, 1, 0), [(0.001, 0), (0.08, 0), (0.085, 0.02), (0.07, 0.032), (0.001, 0.036)],
              "alu_gelap", seg=20)
    # radiator + kisi
    rad = [(0.385, 0.44), (0.43, 0.46), (0.40, 0.75), (0.355, 0.73)]
    shell(b, rad, 0.13, "plastik", r=0.015, fil=0.01)
    rv = [V2(*q) for q in rad]
    for i in range(7):
        t = (i + 0.5) / 7
        m = (rv[0].lerp(rv[3], t) + rv[1].lerp(rv[2], t)) / 2
        b.box((m.x + 0.012, 0, m.y), (0.006, 0.24, 0.012), "besi")
    _sport_rest(kit, P)


def _sport_cylinder(b, cyl):
    """Blok silinder miring ke depan dengan sirip & kepala silinder."""
    shell(b, cyl, 0.125, "besi", r=0.03, fil=0.02)
    cv = [V2(*q) for q in cyl]
    for i in range(1, 4):
        t = i / 4
        a0, a1 = cv[0].lerp(cv[3], t), cv[1].lerp(cv[2], t)
        shell(b, [(a0.x - 0.004, a0.y), (a1.x + 0.004, a1.y), (a1.x + 0.004, a1.y + 0.01), (a0.x - 0.004, a0.y + 0.01)],
              0.13, "alu_gelap", r=0.004, fil=0.0)
    shell(b, [(0.18, 0.66), (0.37, 0.59), (0.41, 0.67), (0.24, 0.75)], 0.12, "besi", r=0.035, fil=0.03)


def _sport_rest(kit, P):
    b, k, st = kit.body, kit.steer, kit.st
    xr, RR = P["xr"], P["RR"]
    # knalpot: leher dari kepala silinder lewat bawah mesin ke silencer kanan
    for sgn in (1, -1):
        h0 = Vector((0.37, sgn * 0.05, 0.56))
        tube(b, [h0, h0 + Vector((0.04, 0, -0.12)), Vector((0.35, sgn * 0.05, 0.16)), Vector((0.05, sgn * 0.03, 0.1)),
                 Vector((-0.1, -0.02, 0.11))], 0.019, "knalpot", seg=8, fil=0.06)
    m0, md, L, mr = Vector(P["muffler"][0]), Vector(P["muffler"][1]).normalized(), P["muffler"][2], P["muffler"][3]
    tube(b, [Vector((-0.1, -0.02, 0.11)), Vector((-0.2, -0.1, 0.14)), m0 + md * 0.02], 0.024, "knalpot", seg=8,
         fil=0.06)
    lathe(b, m0, md, [(0.02, 0.0), (mr * 0.8, 0.02), (mr, 0.08), (mr, L - 0.06), (mr * 0.85, L), (0.02, L)],
          P.get("muffler_col", "besi"), seg=20)
    lathe(b, m0 + md * L, md, [(0.022, -0.01), (0.032, -0.01), (0.032, 0.02), (0.022, 0.02)],
          P.get("muffler_end", "krom"), seg=14)
    # swingarm, rantai kiri, shock tengah, spakbor belakang
    for sgn in (1, -1):
        shell(b, [(-0.14, 0.44), (xr - 0.03, RR + 0.03), (xr - 0.03, RR - 0.03), (-0.14, 0.37)], 0.02, "besi",
              y=sgn * 0.105, r=0.012, fil=0.02)
    ra = Vector((xr, 0.09, RR))
    lathe(b, ra, (0, 1, 0), [(0.04, -0.003), (0.1, -0.003), (0.1, 0.003), (0.04, 0.003)], "besi", seg=28)
    fs = Vector((0.0, 0.09, 0.3))
    for dz0, dz1 in ((0.035, 0.1), (-0.035, -0.1)):
        tube(b, [fs + Vector((0, 0, dz0)), ra + Vector((0, 0, dz1))], 0.008, "besi", seg=6)
    tube(b, [(-0.30, 0.0, 0.41), (-0.12, 0.0, 0.62)], 0.03, P.get("spring", "merah"), seg=10)
    shell(b, arc(xr, RR, RR + 0.04, 55, 120, 8) + arc(xr, RR, RR + 0.02, 120, 55, 8), 0.075, "plastik", r=0.02,
          fil=0.01)
    # pijakan kaki + tuas
    for x, z, w in ((-0.1, P["peg_z"][0], 0.17), (-0.38, P["peg_z"][1], 0.16)):
        for sgn in (1, -1):
            b.box((x + 0.03, sgn * (w - 0.04), z + 0.05), (0.09, 0.02, 0.12), "alu", rot=(0, 20, 0))
            tube(b, [(x, sgn * (w - 0.04), z), (x, sgn * (w + 0.06), z)], 0.013, "plastik", seg=8)
    side_stand(b, (-0.12, 0.11, 0.3), kit.lean, foot_y=0.34, back=0.2)
    parts(kit, P["parts"])
    gb = P["bars"]
    for sgn in (1, -1):
        pts = [Vector((x, sgn * y, z)) for x, y, z in gb["path"]]
        tube(k, pts, gb.get("r", 0.011), gb.get("col", "besi"), seg=8, fil=0.04)
        g0, g1 = pts[-2], pts[-1]
        d = (g1 - g0).normalized()
        tube(k, [g1 - d * 0.12, g1 + d * 0.005], 0.017, "plastik", seg=10)
        k.sphere(g1 + d * 0.014, (0.018, 0.018, 0.018), "alu", segments=8, rings=6)
        lever(k, g1 - d * 0.13 + Vector((0.02, 0, 0)), sgn, length=0.15)
    plate(b, P["plate"], tilt=P.get("plate_tilt", 15), facing=-1)


def _two_tone(stations, split, n_joint=8):
    """Loft sumbu x (y pusat bisa diisi) dipisah garis split(x): (atas, bawah)."""
    up, lo = [], []
    for q in (_station(q) for q in stations):
        x, zb, zt, w, nt, nb, kk, yc = q
        zs = min(max(split(x), zb + 0.01), zt - 0.01)
        up.append((x, zs, zt, w, nt, n_joint, kk, yc))
        lo.append((x, zb, zs + 0.004, w - 0.003, n_joint, nb, kk, yc))
    return up, lo


def build_sport_naked():
    """Sport naked 250 cc (acuan: naked bike 250 cc generasi 2020): tangki bersudut dengan sayap scoop besar
    (cat atas, hitam bawah), lampu ringkas dua 'mata' LED + proyektor, visor kecil, garpu terbalik emas, buntut
    runcing tinggi, pemegang pelat panjang, knalpot pendek kanan."""
    xr, xf, RF, RR = -0.69, 0.69, 0.293, 0.314
    kit = Kit("sport_naked", Steer(xf, RF, 25.0, 0.032))
    tank = [(0.36, 0.80, 0.895, 0.08, 2.6, 4, 0.1), (0.30, 0.77, 0.955, 0.15, 2.6, 4, 0.12),
            (0.18, 0.75, 0.975, 0.175, 2.6, 4, 0.12), (0.04, 0.75, 0.97, 0.17, 2.6, 4, 0.1),
            (-0.08, 0.76, 0.93, 0.145, 2.6, 4, 0.05), (-0.17, 0.77, 0.87, 0.1, 2.6, 4, 0.0)]
    tail = [(-0.42, 0.70, 0.83, 0.125, 3, 4), (-0.56, 0.75, 0.87, 0.11, 3, 4), (-0.72, 0.82, 0.91, 0.085, 3, 4),
            (-0.88, 0.89, 0.945, 0.05, 3, 4), (-0.95, 0.915, 0.95, 0.02, 3, 4)]
    t_up, t_lo = _two_tone(tail, lambda x: 0.80 + (-0.42 - x) * 0.3)
    P = dict(
        xr=xr, xf=xf, RF=RF, RR=RR, wf=0.11, wr=0.14, wheel="split5",
        fork_top=0.86, fork_mid=0.5, fork_r=(0.031, 0.022), fork_col=("emas", "besi"), caliper="emas",
        fender=[(0.56, 0.615, 0.65, 0.06, 4, 3), (0.66, 0.61, 0.645, 0.075, 4, 3), (0.78, 0.585, 0.615, 0.07, 4, 3),
                (0.86, 0.55, 0.575, 0.05, 3, 3), (0.9, 0.525, 0.54, 0.02, 3, 3)],
        fender_col="plastik",
        frame=[([(0.41, 0.05, 0.84), (0.18, 0.11, 0.76), (-0.08, 0.11, 0.66), (-0.17, 0.1, 0.45)], 0.022),
               ([(0.43, 0.05, 0.76), (0.34, 0.09, 0.56), (0.26, 0.09, 0.44)], 0.018),
               ([(-0.08, 0.1, 0.66), (-0.40, 0.08, 0.76), (-0.75, 0.06, 0.84)], 0.014)],
        muffler=((-0.24, -0.17, 0.2), (-math.cos(0.36), 0, math.sin(0.36)), 0.34, 0.072), muffler_end="alu",
        case_col="besi",
        peg_z=(0.34, 0.45), plate=(-1.015, 0, 0.64),
        bars=dict(path=[(0.385, 0.04, 0.88), (0.38, 0.05, 0.93), (0.33, 0.18, 0.965), (0.25, 0.37, 0.99)]),
        parts=[
            ("loft", "b", tank, PAINT, {"seg": 36}),
            # sayap/scoop besar di sisi tangki (cat) + bagian bawah hitam
            ("shell", "b", [(0.50, 0.62), (0.44, 0.565), (0.30, 0.60), (0.12, 0.70), (0.04, 0.76), (0.04, 0.85),
                            (0.14, 0.92), (0.30, 0.955), (0.40, 0.93), (0.47, 0.81)], 0.02, PAINT,
             {"y": 0.19, "r": 0.012, "fil": 0.03, "m": 1, "bend_y": (0.8, 0.78)}),
            ("shell", "b", [(0.485, 0.64), (0.43, 0.585), (0.30, 0.62), (0.16, 0.70), (0.30, 0.715), (0.44, 0.70)],
             0.01, "plastik", {"y": 0.208, "r": 0.006, "fil": 0.02, "m": 1, "bend_y": (0.8, 0.78)}),
            # jok pengendara & boncenger (bertingkat), panel bawah jok hitam, buntut dua warna
            ("loft", "b", [(-0.10, 0.765, 0.80, 0.1, 3, 5), (-0.14, 0.755, 0.815, 0.14, 3, 5),
                           (-0.30, 0.755, 0.81, 0.15, 3, 5), (-0.44, 0.775, 0.83, 0.135, 3, 5),
                           (-0.48, 0.785, 0.825, 0.1, 3, 5)], "jok"),
            ("loft", "b", [(-0.47, 0.83, 0.86, 0.08, 3, 5), (-0.53, 0.84, 0.885, 0.1, 3, 5),
                           (-0.70, 0.865, 0.91, 0.09, 3, 5), (-0.77, 0.885, 0.91, 0.06, 3, 5)], "jok"),
            # penutup samping & rangka hitam di bawah tangki (mengisi rongga seperti motor asli)
            ("loft", "b", [(-0.12, 0.60, 0.80, 0.1, 4, 4), (0.05, 0.56, 0.80, 0.125, 4, 4),
                           (0.22, 0.55, 0.78, 0.125, 4, 4), (0.32, 0.58, 0.74, 0.1, 4, 4)], "plastik"),
            ("loft", "b", [(-0.08, 0.62, 0.78, 0.11, 4, 4), (-0.25, 0.64, 0.79, 0.13, 4, 4),
                           (-0.42, 0.70, 0.80, 0.12, 4, 4)], "plastik"),
            ("loft", "b", t_up, PAINT),
            ("loft", "b", t_lo, "plastik"),
            ("loft", "b", [(-0.93, 0.91, 0.945, 0.04, 3, 3), (-0.965, 0.918, 0.942, 0.025, 3, 3)], "merah"),
            # pemegang pelat panjang menukik + sein belakang
            ("shell", "b", [(-0.74, 0.84), (-0.80, 0.86), (-1.01, 0.70), (-1.005, 0.64), (-0.97, 0.64),
                            (-0.78, 0.80)], 0.04, "plastik", {"r": 0.015, "fil": 0.02}),
            ("tube", "b", [(-0.92, 0.03, 0.75), (-0.93, 0.12, 0.755)], 0.006, "plastik", {"m": 1}),
            ("blob", "b", (-0.935, 0.13, 0.755), (0.03, 0.014, 0.014), "sein", {"m": 1}),
            # tutup bawah mesin (belly pan) hitam
            ("loft", "b", [(0.32, 0.13, 0.24, 0.07, 4, 3), (0.18, 0.09, 0.22, 0.13, 4, 3), (-0.02, 0.1, 0.2, 0.12, 4, 3),
                           (-0.1, 0.13, 0.18, 0.07, 4, 3)], "plastik"),
            # lampu depan ringkas (ikut kemudi): rumah hitam, dua 'mata' LED, proyektor, visor
            ("loft", "k", [(0.45, 0.70, 0.90, 0.08, 3, 3), (0.52, 0.69, 0.92, 0.11, 3, 3),
                           (0.57, 0.71, 0.905, 0.1, 2.6, 3), (0.605, 0.74, 0.87, 0.07, 2.4, 3)], "plastik"),
            ("shell", "k", [(0.555, 0.865), (0.612, 0.845), (0.607, 0.862), (0.55, 0.885)], 0.032, "lampu",
             {"y": 0.055, "r": 0.008, "fil": 0.004, "m": 1}),
            ("lathe", "k", (0.603, 0, 0.775), (1, 0, -0.1),
             [(0.001, -0.01), (0.036, -0.01), (0.038, 0.01), (0.026, 0.016), (0.001, 0.018)], "lampu", {"seg": 18}),
            ("shell", "k", [(0.52, 0.915), (0.60, 0.875), (0.585, 0.96), (0.535, 0.985)], 0.08, "kaca",
             {"r": 0.012, "fil": 0.01}),
            ("shell", "k", [(0.41, 0.90), (0.48, 0.915), (0.47, 0.965), (0.415, 0.955)], 0.07, "gloss",
             {"r": 0.012, "fil": 0.01}),
            ("tube", "k", [(0.47, 0.1, 0.81), (0.49, 0.15, 0.81)], 0.006, "plastik", {"m": 1}),
            ("blob", "k", (0.495, 0.16, 0.81), (0.03, 0.014, 0.014), "sein", {"m": 1}),
            ("tube", "k", [(0.33, 0.2, 0.965), (0.32, 0.24, 1.08), (0.30, 0.27, 1.13)], 0.007, "besi",
             {"m": 1, "fil": 0.03}),
            ("blob", "k", (0.30, 0.3, 1.15), (0.03, 0.07, 0.04), "plastik", {"m": 1, "rot": (-12, 0, 15)}),
        ],
    )
    sport2(kit, P)
    return kit


def build_sport_fairing():
    """Sport fairing 250 cc (acuan: sport fairing 250 cc generasi 2008-2012): fairing atas berhidung runcing
    dengan lampu kembar, kaca depan tinggi, fairing samping besar ber-kisi hitam dan sein di sisi, spakbor tajam,
    tangki bulat, buntut runcing, knalpot krom panjang menanjak di kanan."""
    xr, xf, RF, RR = -0.70, 0.70, 0.293, 0.307
    kit = Kit("sport_fairing", Steer(xf, RF, 26.0, 0.032))
    side = [(0.52, 0.745), (0.45, 0.58), (0.40, 0.46), (0.33, 0.30), (0.26, 0.22), (0.06, 0.21), (-0.04, 0.27),
            (-0.06, 0.36), (0.02, 0.50), (0.04, 0.70), (0.20, 0.80), (0.40, 0.86), (0.50, 0.845)]
    P = dict(
        xr=xr, xf=xf, RF=RF, RR=RR, wf=0.11, wr=0.13, wheel="cast6", engine_hidden=True,
        fork_top=0.86, fork_mid=0.56, fork_r=(0.02, 0.03), fork_col=("krom", "plastik"),
        fender=[(0.55, 0.62, 0.66, 0.06, 4, 3), (0.68, 0.615, 0.65, 0.075, 4, 3), (0.80, 0.585, 0.615, 0.07, 4, 3),
                (0.88, 0.545, 0.57, 0.05, 3, 3), (0.93, 0.50, 0.52, 0.02, 3, 3)],
        frame=[([(0.41, 0.05, 0.84), (0.18, 0.11, 0.76), (-0.08, 0.11, 0.66), (-0.17, 0.1, 0.45)], 0.022),
               ([(-0.08, 0.1, 0.66), (-0.40, 0.08, 0.76), (-0.75, 0.06, 0.86)], 0.014)],
        muffler=((-0.24, -0.18, 0.25), (-math.cos(0.27), 0, math.sin(0.27)), 0.52, 0.068), muffler_col="krom",
        muffler_end="besi", spring="besi",
        peg_z=(0.36, 0.46), plate=(-1.0, 0, 0.66),
        bars=dict(path=[(0.43, 0.1, 0.84), (0.40, 0.16, 0.845), (0.33, 0.33, 0.87)], r=0.013, col="alu_gelap"),
        parts=[
            # tangki bulat (bagian bawahnya tertutup fairing)
            ("loft", "b", [(0.36, 0.84, 0.93, 0.1, 2.4, 4, 0.1), (0.26, 0.80, 0.99, 0.16, 2.4, 4, 0.12),
                           (0.12, 0.79, 1.005, 0.175, 2.4, 4, 0.12), (-0.02, 0.79, 0.99, 0.16, 2.4, 4, 0.1),
                           (-0.12, 0.80, 0.95, 0.13, 2.4, 4, 0.05), (-0.19, 0.81, 0.90, 0.09, 2.4, 4, 0.0)], PAINT,
             {"seg": 36}),
            # fairing atas: hidung runcing di antara lampu kembar
            ("loft", "b", [(0.38, 0.80, 0.975, 0.17, 3, 5, 0.1), (0.46, 0.76, 0.985, 0.165, 2.8, 5, 0.1),
                           (0.54, 0.72, 0.95, 0.15, 2.4, 5, 0.05), (0.61, 0.70, 0.89, 0.12, 2.2, 4, 0.0),
                           (0.66, 0.72, 0.83, 0.075, 1.9, 4, 0.0), (0.685, 0.745, 0.79, 0.025, 1.6, 3, 0.0)], PAINT,
             {"seg": 36}),
            # fairing samping (panel besar bersudut, ujung bawah runcing) + saluran angin hitam
            ("shell", "b", side, 0.012, PAINT, {"y": 0.178, "r": 0.01, "fil": 0.03, "m": 1, "bend_y": (0.9, 0.53)}),
            ("shell", "b", [(0.43, 0.68), (0.36, 0.52), (0.30, 0.44), (0.27, 0.48), (0.33, 0.62), (0.40, 0.72)],
             0.008, "gloss", {"y": 0.192, "r": 0.006, "fil": 0.015, "m": 1, "bend_y": (0.9, 0.53)}),
            ("shell", "b", [(0.20, 0.60), (0.10, 0.44), (0.06, 0.46), (0.14, 0.62)], 0.008, "gloss",
             {"y": 0.19, "r": 0.006, "fil": 0.015, "m": 1, "bend_y": (0.9, 0.53)}),
            # lampu kembar ('mata') dengan bingkai hitam di muka hidung
            ("loft", "b", [(0.54, 0.80, 0.93, 0.125, 3, 3), (0.61, 0.765, 0.875, 0.11, 3, 3),
                           (0.665, 0.74, 0.81, 0.055, 3, 3)], "gloss"),
            ("loft", "b", [(0.55, 0.815, 0.92, 0.05, 3, 3, 0, 0.068), (0.62, 0.78, 0.865, 0.047, 3, 3, 0, 0.058),
                           (0.66, 0.765, 0.815, 0.022, 3, 3, 0, 0.042)], "lampu", {"m": 1}),
            # kaca depan tinggi melengkung + panel meter
            ("loft", "b", [(0.49, 0.958, 0.972, 0.12, 4, 4), (0.45, 1.0, 1.013, 0.13, 4, 4),
                           (0.41, 1.05, 1.062, 0.125, 4, 4), (0.37, 1.10, 1.11, 0.105, 4, 4),
                           (0.355, 1.115, 1.122, 0.07, 4, 4)], "kaca", {"bend_z": 2.2, "samples": 4}),
            ("shell", "b", [(0.33, 0.92), (0.42, 0.94), (0.41, 0.985), (0.34, 0.975)], 0.09, "gloss",
             {"r": 0.012, "fil": 0.01}),
            # sein bening di sisi depan fairing
            ("blob", "b", (0.47, 0.19, 0.79), (0.03, 0.016, 0.02), "lampu", {"m": 1}),
            # spion di fairing
            ("tube", "b", [(0.47, 0.19, 0.93), (0.45, 0.25, 0.97)], 0.008, "plastik", {"m": 1}),
            ("blob", "b", (0.44, 0.28, 0.985), (0.03, 0.065, 0.035), "plastik", {"m": 1, "rot": (-10, 0, 10)}),
            # jok bertingkat, buntut runcing, lampu belakang, pemegang pelat
            ("loft", "b", [(-0.15, 0.76, 0.79, 0.1, 3, 5), (-0.19, 0.75, 0.81, 0.14, 3, 5),
                           (-0.33, 0.755, 0.805, 0.15, 3, 5), (-0.46, 0.77, 0.825, 0.13, 3, 5),
                           (-0.49, 0.785, 0.825, 0.1, 3, 5)], "jok"),
            ("loft", "b", [(-0.48, 0.855, 0.875, 0.08, 3, 5), (-0.53, 0.86, 0.895, 0.095, 3, 5),
                           (-0.68, 0.88, 0.915, 0.085, 3, 5), (-0.73, 0.89, 0.915, 0.05, 3, 5)], "jok"),
            ("loft", "b", [(-0.08, 0.64, 0.79, 0.11, 4, 4), (-0.30, 0.66, 0.81, 0.13, 3, 4),
                           (-0.50, 0.72, 0.86, 0.12, 3, 4), (-0.70, 0.80, 0.90, 0.09, 3, 4),
                           (-0.86, 0.885, 0.94, 0.045, 3, 4), (-0.905, 0.91, 0.945, 0.02, 3, 4)], PAINT),
            ("loft", "b", [(-0.875, 0.895, 0.94, 0.04, 3, 3), (-0.91, 0.912, 0.94, 0.025, 3, 3)], "merah"),
            ("shell", "b", [(-0.70, 0.84), (-0.77, 0.86), (-1.0, 0.70), (-0.995, 0.66), (-0.96, 0.66),
                            (-0.75, 0.80)], 0.04, "plastik", {"r": 0.015, "fil": 0.02}),
            ("tube", "b", [(-0.92, 0.03, 0.75), (-0.93, 0.12, 0.755)], 0.006, "plastik", {"m": 1}),
            ("blob", "b", (-0.935, 0.13, 0.755), (0.03, 0.014, 0.014), "sein", {"m": 1}),
        ],
    )
    sport2(kit, P)
    return kit


MODELS_MOTOR = {
    "matic_kecil": build_matic_kecil,
    "matic_sporty": build_matic_sporty,
    "skuter_modern": build_skuter_modern,
    "skuter_klasik": build_skuter_klasik,
    "sport_naked": build_sport_naked,
    "sport_fairing": build_sport_fairing,
}


# ---------------------------------------------------------------- objek & ekspor
def to_objects(kit, mats, collection=None):
    """Bodi + Kemudi (anak Bodi; sumbu Z lokal = sumbu kemudi)."""
    body = kit.body.to_object("Bodi", list(mats), collection)
    st = kit.st
    head = st.at(0.8)
    steer = kit.steer.to_object("Kemudi", list(mats), collection, origin=head)
    steer.data.transform(Matrix.Rotation(st.rake, 4, "Y"))
    steer.rotation_euler = (0, -st.rake, 0)
    steer.parent = body
    body["motor_type"] = kit.name
    steer["rake"] = st.rake
    return body, steer
