"""Vegetasi realistis: batang & dahan bertekstur kulit kayu foto + daun dari kartu foto ber-alpha.

Mesh vegetasi memakai DUA material (bukan palet):
    slot 0  M_Bark    -> assets/materials/m_bark.tres    (bark.gdshader: layer kulit kayu di surf_albedo)
    slot 1  M_Foliage -> assets/materials/m_foliage.tres (foliage.gdshader: atlas daun foliage_albedo)

Atribut per vertex:
    UV   kulit kayu: berulang (u keliling, v sepanjang batang; satuan = ukuran ulangan tekstur).
         daun: kotak varian di atlas (CLUSTER/FROND/BANANA_RECTS, sama dengan build_foliage_textures.py).
    UV2  x = kode + 0.5 * ao   (kode: BARK_CODE / LEAF_LAYER; ao 0..1 = gelap di dalam tajuk)
         y = bobot goyang angin (0 = diam di pangkal, 1 = ujung daun)
    normal custom: daun memakai normal "tajuk" (arah keluar dari pusat gumpalan), bukan normal kartu,
         sehingga cahaya membulat seperti volume daun, tidak belang per kartu.

Semua fungsi menulis ke VegBuilder dalam koordinat dunia Blender (Z ke atas, 1 unit = 1 m).
"""
import json
import math
import random

import bmesh
import bpy
from mathutils import Vector

from . import ROOT

UP = Vector((0.0, 0.0, 1.0))
GOLDEN = math.radians(137.5)

BARK_CODE = {"bark": 0, "palm": 1, "banana": 2, "coconut": 3}       # sama dengan bark.gdshader
_BARK_LAYER = {"bark": "bark", "palm": "palm", "banana": "bark", "coconut": "palm"}
LEAF_LAYER = {"cluster": 0, "frond": 1, "banana": 2, "grass": 3, "flower": 4}  # layer foliage_albedo
# layer 3 (rumput) hanya dipakai scripts/world/grass_field.gd: 4 strip setinggi GRASS_STRIP_H px
GRASS_STRIP_H = 256

# Kotak varian di atlas daun (x0, y0, x1, y1): fraksi gambar satu layer (1024 px), y dari ATAS.
# Pangkal daun/ranting = sisi bawah kotak. Diciutkan 1 px agar tidak mencicipi varian tetangga.
ATLAS = 1024
FROND_W = 340
_P = 1.0 / ATLAS
CLUSTER_RECTS = [(ix * 0.5 + _P, iy * 0.5 + _P, ix * 0.5 + 0.5 - _P, iy * 0.5 + 0.5 - _P)
                 for iy in range(2) for ix in range(2)]
FROND_RECTS = [(k * FROND_W / ATLAS + _P, _P, (k + 1) * FROND_W / ATLAS - _P, 1 - _P)
               for k in range(3)]                                     # ke-3 = pelepah kering
BANANA_RECTS = [(k * 0.5 + _P, _P, k * 0.5 + 0.5 - _P, 1 - _P) for k in range(2)]  # ke-2 = sobek
FLOWER_KINDS = ("hedge", "pink", "white", "ixora")                   # urutan kotak 2x2 layer bunga
FLOWER_RECTS = dict(zip(FLOWER_KINDS, CLUSTER_RECTS))


def _bark_sizes():
    """Ukuran ulangan (u, v) meter tiap layer kulit kayu, dari tools/textures/surfaces.json."""
    cfg = json.loads((ROOT / "tools" / "textures" / "surfaces.json").read_text())
    return {layer["name"]: tuple(layer["size_m"]) for layer in cfg["layers"] if "size_m" in layer}


BARK_SIZE = _bark_sizes()


def materials():
    """Material Blender untuk slot 0/1 (diganti material eksternal Godot saat import)."""
    out = []
    for name, color in (("M_Bark", (0.32, 0.25, 0.18, 1.0)), ("M_Foliage", (0.22, 0.40, 0.14, 1.0))):
        mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        mat.diffuse_color = color
        out.append(mat)
    return out


# ---------------------------------------------------------------- builder
class VegBuilder:
    BARK, LEAF = 0, 1

    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")
        self.uv2 = self.bm.loops.layers.uv.new("UVMap2")
        self.normals = []  # per vertex, urutan pembuatan (= index vertex mesh)

    def _v(self, co, n):
        n = Vector(n)
        self.normals.append(n.normalized() if n.length > 1e-6 else UP.copy())
        return self.bm.verts.new(co)

    def _f(self, verts, uvs, uv2s, mat):
        f = self.bm.faces.new(verts)
        f.material_index = mat
        f.smooth = True
        for loop, a, c in zip(f.loops, uvs, uv2s):
            loop[self.uv].uv = a
            # exporter glTF membalik V setiap UV (v -> 1 - v). UV atlas sudah memperhitungkannya, UV2.y (bobot
            # angin) belum: tanpa ini pangkal batang bergoyang penuh & ujung daun diam di Godot.
            loop[self.uv2].uv = (c[0], 1.0 - c[1])
        return f

    @property
    def face_count(self):
        return len(self.bm.faces)

    def tube(self, pts, radii, kind="bark", seg=8, ao=1.0, sway=(0.0, 0.0), center=None):
        """Batang/dahan: tabung tanpa tutup sepanjang polyline `pts`, jari-jari per titik.

        ao, sway: nilai tunggal atau (pangkal, ujung). center: normal bola dari titik ini (buah).
        """
        pts = [Vector(p) for p in pts]
        n = len(pts)
        code = BARK_CODE[kind]
        su, sv = BARK_SIZE[_BARK_LAYER[kind]]
        reps = max(1, round(2 * math.pi * (sum(radii) / n) / su))
        ao0, ao1 = ao if isinstance(ao, tuple) else (ao, ao)
        tans = [(pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized() for i in range(n)]
        ref = UP if abs(tans[0].dot(UP)) < 0.9 else Vector((1.0, 0.0, 0.0))
        nrm = (ref - tans[0] * ref.dot(tans[0])).normalized()
        rings, vs, length = [], [], 0.0
        for i, (p, t, r) in enumerate(zip(pts, tans, radii)):
            if i:
                nrm = (nrm - t * nrm.dot(t)).normalized()  # parallel transport: tabung tidak terpilin
                length += (p - pts[i - 1]).length
            bi = t.cross(nrm)
            ring = []
            for j in range(seg):
                a = 2 * math.pi * j / seg
                d = nrm * math.cos(a) + bi * math.sin(a)
                co = p + d * r
                ring.append(self._v(co, (co - Vector(center)) if center is not None else d))
            rings.append(ring)
            vs.append(length / sv)
        for i in range(n - 1):
            k0, k1 = i / (n - 1), (i + 1) / (n - 1)
            c0 = (code + 0.5 * (ao0 + (ao1 - ao0) * k0), sway[0] + (sway[1] - sway[0]) * k0)
            c1 = (code + 0.5 * (ao0 + (ao1 - ao0) * k1), sway[0] + (sway[1] - sway[0]) * k1)
            for j in range(seg):
                j1 = (j + 1) % seg
                u0, u1 = reps * j / seg, reps * (j + 1) / seg
                self._f((rings[i][j], rings[i][j1], rings[i + 1][j1], rings[i + 1][j]),
                        ((u0, vs[i]), (u1, vs[i]), (u1, vs[i + 1]), (u0, vs[i + 1])),
                        (c0, c0, c1, c1), self.BARK)

    def ball(self, c, r, kind, seg=8, ao=1.0, sway=0.0):
        """Bola kecil (buah) dari tabung dengan normal bola."""
        c = Vector(c)
        ang = [math.pi * (0.06 + 0.88 * i / 5) for i in range(6)]
        self.tube([c + UP * (r * math.cos(a)) for a in reversed(ang)], [r * math.sin(a) for a in reversed(ang)],
                  kind, seg=seg, ao=ao, sway=(sway, sway), center=c)

    def card(self, base, axis, right, w, h, rect, layer, normal, shade):
        """Kartu daun: sisi bawah (pangkal ranting) di `base`, lebar `w` searah `right`, memanjang `h`
        ke arah `axis`. normal(co) -> normal vertex; shade(co, k) -> (ao, sway), k = 0 pangkal, 1 ujung."""
        axis, right, base = Vector(axis).normalized(), Vector(right).normalized(), Vector(base)
        b0, b1 = base - right * (w / 2), base + right * (w / 2)
        x0, y0, x1, y1 = rect
        corners = ((b0, x0, 1 - y1, 0.0), (b1, x1, 1 - y1, 0.0),
                   (b1 + axis * h, x1, 1 - y0, 1.0), (b0 + axis * h, x0, 1 - y0, 1.0))
        verts, uvs, c2 = [], [], []
        for co, u, v, k in corners:
            verts.append(self._v(co, normal(co)))
            uvs.append((u, v))
            a, s = shade(co, k)
            c2.append((layer + 0.5 * a, s))
        self._f(verts, uvs, c2, self.LEAF)

    def ribbon(self, spine, halfw, fold, rect, layer, normal, shade):
        """Daun panjang (pelepah kelapa, daun pisang): baris 3 vertex (kiri, tulang, kanan) sepanjang
        `spine` (pangkal -> ujung). Sisi turun `fold` rad di bawah tulang daun.
        normal(co, n_permukaan) -> normal vertex; shade(co, k) -> (ao, sway)."""
        spine = [Vector(p) for p in spine]
        n = len(spine)
        x0, y0, x1, y1 = rect
        rows = []
        for i, p in enumerate(spine):
            k = i / (n - 1)
            t = (spine[min(i + 1, n - 1)] - spine[max(i - 1, 0)]).normalized()
            s = t.cross(UP)
            s = s.normalized() if s.length > 1e-3 else Vector((1.0, 0.0, 0.0))
            un = s.cross(t)                                   # normal permukaan (sisi atas)
            hw = halfw(k) if callable(halfw) else halfw
            drop = un * (hw * math.sin(fold))
            v = 1 - (y1 + (y0 - y1) * k)
            row = []
            for co, u in ((p - s * (hw * math.cos(fold)) - drop, x0), (p, (x0 + x1) / 2),
                          (p + s * (hw * math.cos(fold)) - drop, x1)):
                a, sw = shade(co, k)
                row.append((self._v(co, normal(co, un)), (u, v), (layer + 0.5 * a, sw)))
            rows.append(row)
        for i in range(n - 1):
            for a, c in ((0, 1), (1, 2)):
                q = (rows[i][a], rows[i][c], rows[i + 1][c], rows[i + 1][a])
                self._f([e[0] for e in q], [e[1] for e in q], [e[2] for e in q], self.LEAF)

    def to_object(self, name, collection=None):
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in materials():
            me.materials.append(m)
        me.normals_split_custom_set_from_vertices([tuple(n) for n in self.normals])
        obj = bpy.data.objects.new(name, me)
        (collection or bpy.context.scene.collection).objects.link(obj)
        return obj


# ---------------------------------------------------------------- util
def _rand_dir(rng):
    while True:
        v = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1)))
        if 0.05 < v.length <= 1.0:
            return v.normalized()


def _perp(axis, rng):
    s = axis.cross(_rand_dir(rng))
    if s.length < 1e-3:
        s = axis.cross(Vector((1.0, 0.0, 0.0)))
    return s.normalized()


def _bezier(p0, p1, p2, n):
    return [p0 * (1 - t) ** 2 + p1 * (2 * t * (1 - t)) + p2 * (t * t) for t in (i / (n - 1) for i in range(n))]


def _taper(r0, r1, n):
    return [r0 + (r1 - r0) * i / (n - 1) for i in range(n)]


def _clamp(x, a=0.0, b=1.0):
    return min(b, max(a, x))


# ---------------------------------------------------------------- pohon rindang
def broadleaf_tree(vb, x, y, z, rng, scale=1.0, lod=0):
    """Pohon rindang (mangga/jambu): batang pendek ber-akar melebar, 3-5 dahan ke gumpalan tajuk,
    ranting kecil, ±150 kartu ranting berdaun. lod 1 (latar jauh): kartu sedikit & besar, tanpa ranting.
    Return tinggi pohon (m)."""
    s = scale * rng.uniform(0.9, 1.1)
    base = Vector((x, y, z))
    lean = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0.0)) * (0.15 * s)
    fork_h = rng.uniform(1.3, 1.9) * s
    fork = base + UP * fork_h + lean
    r0 = rng.uniform(0.14, 0.19) * s
    seg = 10 if lod == 0 else 5
    vb.tube([base - UP * 0.15, base + UP * 0.15 + lean * 0.1, base + UP * (fork_h * 0.5) + lean * 0.45, fork],
            [r0 * 1.6, r0 * 1.15, r0, r0 * 0.85], "bark", seg=seg, ao=(0.7, 0.85))

    lobes, limbs = [], []
    n = rng.randint(3, 5)
    az0 = rng.uniform(0, 2 * math.pi)
    for i in range(n):
        az = az0 + 2 * math.pi * i / n + rng.uniform(-0.4, 0.4)
        out = Vector((math.cos(az), math.sin(az), 0.0))
        d, h = rng.uniform(0.75, 1.45) * s, rng.uniform(1.0, 2.0) * s
        end = fork + out * d + UP * h
        pts = _bezier(fork - UP * (0.25 * s), fork + out * (d * 0.25) + UP * (h * 0.6), end, 5 if lod == 0 else 3)
        rl = r0 * rng.uniform(0.5, 0.65)
        vb.tube(pts, _taper(rl, rl * 0.35, len(pts)), "bark", seg=7 if lod == 0 else 4, ao=(0.6, 0.45),
                sway=(0.0, 0.12))
        limbs.append(pts)
        lobes.append((end + UP * (0.3 * s), rng.uniform(0.95, 1.3) * s))
    top = fork + UP * (rng.uniform(2.3, 2.9) * s) + lean * 0.6
    pts = _bezier(fork - UP * (0.2 * s), fork + UP * (1.2 * s), top, 4 if lod == 0 else 3)
    vb.tube(pts, _taper(r0 * 0.6, r0 * 0.25, len(pts)), "bark", seg=7 if lod == 0 else 4, ao=(0.6, 0.45),
            sway=(0.0, 0.12))
    limbs.append(pts)
    lobes.append((top + UP * (0.25 * s), rng.uniform(1.0, 1.25) * s))

    C = sum((c for c, _ in lobes), Vector()) / len(lobes)
    Rc = max((c - C).length + r for c, r in lobes)
    zbot = min(c.z - r for c, r in lobes)

    if lod == 0:  # ranting dari ujung dahan ke permukaan gumpalan
        for pts, (lc, lr) in zip(limbs, lobes):
            for _ in range(rng.randint(2, 3)):
                d = _rand_dir(rng)
                d.z = abs(d.z) * 0.6 + 0.2
                tip = lc + d.normalized() * (lr * 0.75)
                start = pts[rng.randint(len(pts) - 3, len(pts) - 1)]
                vb.tube([start, (start + tip) / 2 + _rand_dir(rng) * 0.12 * s, tip], [0.035 * s, 0.025 * s, 0.012 * s],
                        "bark", seg=5, ao=(0.45, 0.6), sway=(0.1, 0.35))

    def shade(co, k):
        depth = _clamp((co - C).length / Rc)
        hgt = _clamp((co.z - zbot) / (2 * Rc))
        ao = _clamp((0.2 + 0.8 * depth ** 1.3) * (0.65 + 0.35 * hgt), 0.15, 1.0)
        return ao, (0.25 + 0.75 * k) * (0.55 + 0.45 * hgt)

    density, size_k = (30, 1.0) if lod == 0 else (7, 2.0)
    for lc, lr in lobes:
        def normal(co, lc=lc):
            return (co - lc).normalized() * 0.7 + (co - C).normalized() * 0.5 + UP * 0.15

        for _ in range(max(5, int(density * (lr / s) ** 2))):
            d = _rand_dir(rng)
            if d.z < -0.25 and rng.random() < 0.5:
                d.z = -d.z  # bawah tajuk lebih jarang
            p = lc + Vector((d.x * lr, d.y * lr, d.z * lr * 0.8)) * rng.uniform(0.35, 0.9)
            axis = (d + UP * 0.35 + _rand_dir(rng) * 0.35).normalized()
            size = rng.uniform(0.75, 1.05) * s * size_k
            vb.card(p - axis * (size * 0.3), axis, _perp(axis, rng), size, size, rng.choice(CLUSTER_RECTS),
                    LEAF_LAYER["cluster"], normal, shade)
    return max(c.z + r for c, r in lobes) - z


# ---------------------------------------------------------------- kelapa
def _frond(vb, base, az, elev, L, droop, fold, rect, crown, shade_k):
    dirh = Vector((math.cos(az), math.sin(az), 0.0))
    spine = [base + dirh * (L * t * math.cos(elev)) + UP * (L * t * math.sin(elev) - droop * L * t * t)
             for t in (i / 8 for i in range(9))]

    def normal(co, un):
        return un * 0.5 + (co - crown).normalized() * 0.6 + UP * 0.4

    def shade(co, k):
        return (0.4 + 0.6 * k) * shade_k, k ** 1.2

    vb.ribbon(spine, L / 6, fold, rect, LEAF_LAYER["frond"], normal, shade)


def coconut_palm(vb, x, y, z, rng, scale=1.0, lod=0):
    """Pohon kelapa: batang ramping melengkung bercincin (pangkal menggembung), 16-21 pelepah berspiral
    (pucuk tegak, tua menjuntai, 1-2 kering tergantung), buah di ketiak pelepah. Return tinggi (m)."""
    s = scale
    h = rng.uniform(5.5, 7.5) * s
    lean = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0.0)).normalized() * (rng.uniform(0.4, 1.2) * s)
    ts = (0.0, 0.04, 0.12, 0.3, 0.5, 0.7, 0.85, 1.0) if lod == 0 else (0.0, 0.1, 0.5, 1.0)
    base = Vector((x, y, z))
    pts = [base + lean * (t * t) + UP * (h * t) - UP * (0.2 if t == 0 else 0.0) for t in ts]
    radii = [(0.25 - 0.12 * min(1.0, t * 4) ** 0.5 - 0.02 * t) * s for t in ts]
    vb.tube(pts, radii, "palm", seg=10 if lod == 0 else 6, ao=(0.8, 0.65), sway=(0.0, 0.05))
    top = pts[-1]
    vb.tube([top - UP * 0.1, top + UP * (0.4 * s)], [0.15 * s, 0.09 * s], "palm", seg=8 if lod == 0 else 5,
            ao=0.45, sway=(0.05, 0.06))
    crown = top + UP * (0.25 * s)
    n = rng.randint(16, 21) if lod == 0 else 11
    reach = 0.0
    for i in range(n):
        age = i / (n - 1)
        az = i * GOLDEN + rng.uniform(-0.15, 0.15)
        if age > 0.85 and rng.random() < 0.55:
            L = rng.uniform(2.8, 3.5) * s
            _frond(vb, crown, az, math.radians(rng.uniform(-80, -62)), L, 0.1, math.radians(18), FROND_RECTS[2],
                   crown, 0.8)
            continue
        L = rng.uniform(3.0, 4.0) * s * (0.8 + 0.2 * min(1.0, age * 2))
        elev = math.radians(70 - 65 * age + rng.uniform(-8, 8))
        _frond(vb, crown, az, elev, L, 0.2 + 0.55 * age, math.radians(rng.uniform(32, 42)),
               FROND_RECTS[rng.randrange(2)], crown, 1.0 - 0.25 * age)
        reach = max(reach, L * math.sin(elev))
    if lod == 0:
        for _ in range(rng.randint(4, 9)):
            a = rng.uniform(0, 2 * math.pi)
            c = top + Vector((math.cos(a) * 0.22, math.sin(a) * 0.22, rng.uniform(-0.2, 0.1))) * s
            vb.ball(c, 0.11 * s, "coconut", seg=7, ao=0.7)
    return top.z + reach - z


# ---------------------------------------------------------------- pisang
def banana(vb, x, y, z, rng):
    """Rumpun pisang: 1-3 batang semu, daun lebar bertangkai (muda tegak, tua sobek & menjuntai),
    pucuk daun menggulung."""
    for k in range(rng.randint(1, 3)):
        off = Vector((0.0, 0.0, 0.0)) if k == 0 else Vector((rng.uniform(-0.6, 0.6), rng.uniform(-0.6, 0.6), 0.0))
        h = rng.uniform(1.8, 2.6) if k == 0 else rng.uniform(1.0, 1.7)
        hs = h / 2.4
        b0 = Vector((x, y, z)) + off
        top = b0 + UP * h + Vector((rng.uniform(-0.1, 0.1), rng.uniform(-0.1, 0.1), 0.0))
        vb.tube([b0 - UP * 0.1, b0 + UP * 0.3, (b0 + top) / 2, top], [r * hs ** 0.5 for r in (0.15, 0.13, 0.1, 0.085)],
                "banana", seg=8, ao=(0.65, 0.9), sway=(0.0, 0.08))
        vb.tube([top, top + UP * (0.55 * hs)], [0.045 * hs, 0.012], "banana", seg=5, ao=0.9, sway=(0.08, 0.5))
        crown = top + UP * 0.2
        n = rng.randint(6, 9) if k == 0 else rng.randint(4, 6)
        for i in range(n):
            age = i / max(1, n - 1)
            az = i * GOLDEN + rng.uniform(-0.3, 0.3)
            elev = math.radians(72 - 82 * age + rng.uniform(-8, 8))
            L = rng.uniform(1.5, 2.1) * hs ** 0.6
            dirh = Vector((math.cos(az), math.sin(az), 0.0))
            sd = (dirh * math.cos(elev) + UP * math.sin(elev)).normalized()
            p0 = top - UP * 0.05
            p1 = p0 + sd * (0.35 * hs)
            vb.tube([p0, p1], [0.03, 0.022], "banana", seg=5, ao=0.8, sway=(0.08, 0.3))
            droop = 0.15 + 0.6 * age
            spine = [p1 + dirh * (L * t * math.cos(elev)) + UP * (L * t * math.sin(elev) - droop * L * t * t)
                     for t in (j / 6 for j in range(7))]
            rect = BANANA_RECTS[1] if age > 0.55 and rng.random() < 0.75 else BANANA_RECTS[0]

            def normal(co, un, crown=crown):
                return un * 0.7 + (co - crown).normalized() * 0.4 + UP * 0.3

            def shade(co, kk, age=age):
                return 0.55 + 0.45 * kk - 0.1 * age, 0.3 + 0.7 * kk

            vb.ribbon(spine, L / 6, math.radians(12), rect, LEAF_LAYER["banana"], normal, shade)


# ---------------------------------------------------------------- semak & tanaman pot
def _card_mound(vb, c, R, n, size, rng, rects=CLUSTER_RECTS, layer=LEAF_LAYER["cluster"]):
    """Gundukan kartu daun di sekitar ellipsoid (c, R). rects: kotak varian yang diundi per kartu."""
    bottom = c.z - R.z

    def normal(co):
        return (co - c).normalized() + UP * 0.4

    def shade(co, k):
        hgt = _clamp((co.z - bottom) / (2 * R.z))
        return 0.35 + 0.65 * hgt, (0.2 + 0.5 * k) * (0.4 + 0.6 * hgt)

    for _ in range(n):
        d = _rand_dir(rng)
        if d.z < 0:
            d.z *= 0.3
        p = c + Vector((d.x * R.x, d.y * R.y, d.z * R.z)) * rng.uniform(0.2, 0.75)
        axis = (d + UP * 0.6).normalized()
        sz = size * rng.uniform(0.8, 1.2)
        vb.card(p - axis * (sz * 0.25), axis, _perp(axis, rng), sz, sz, rng.choice(rects), layer, normal, shade)


class _NullVeg:
    """VegBuilder yang membuang geometri. Semak & pot dulu memakai rng peta secara langsung; undian lama
    tetap dihabiskan lewat builder ini supaya acakan sesudahnya (pohon, warna rumah) tidak bergeser.
    Bentuk baru diundi dari rng lokal berbasis posisi (_local_rng)."""

    def card(self, *args, **kwargs):
        pass


_NULL = _NullVeg()


def _local_rng(tag, x, y):
    return random.Random(f"{tag}:{x:.3f}:{y:.3f}")


def _flower_mound(vb, c, R, n, size, rng, kinds):
    """Gundukan kartu layer bunga; kinds = daftar jenis (FLOWER_KINDS) yang diundi per kartu."""
    _card_mound(vb, c, R, n, size, rng, rects=[FLOWER_RECTS[k] for k in kinds], layer=LEAF_LAYER["flower"])


def bush(vb, x, y, z, rng, scale=1.0, kind=None):
    """Semak rapat (±0.7 m) berdaun kecil; sebagian berbunga (tapak dara / soka). kind: jenis bunga
    (FLOWER_KINDS) atau None = diundi."""
    k = scale * rng.uniform(0.85, 1.15)
    c, R = Vector((x, y, z + 0.3 * k)), Vector((0.7, 0.7, 0.45)) * k
    _card_mound(_NULL, c, R, int(16 * k * k) + 6, 0.55 * k, rng)  # undian lama (lihat _NullVeg)
    lr = _local_rng("bush", x, y)
    kind = kind or lr.choices(FLOWER_KINDS, weights=(5, 2, 1, 2))[0]
    kinds = ["hedge"] * 2 + [kind] if kind != "hedge" else ["hedge"]
    _flower_mound(vb, c, R, int(34 * k * k) + 10, 0.42 * k, lr, kinds)


def potted_plant(vb, p, rng):
    """Tanaman hias di pot: gumpalan kecil berdaun rapat, umumnya berbunga."""
    c, R = Vector(p) + UP * 0.12, Vector((0.2, 0.2, 0.16))
    _card_mound(_NULL, c, R, 8, 0.3, rng)  # undian lama (lihat _NullVeg)
    lr = _local_rng("pot", p[0], p[1])
    kind = lr.choices(FLOWER_KINDS, weights=(1, 2, 1, 2))[0]
    _flower_mound(vb, c + UP * 0.03, R * 1.1, 11, 0.3, lr, [kind, kind, "hedge"])


def flower_bed(vb, a, b, z, rng, kind=None):
    """Bedeng bunga sepanjang garis a -> b (x, y dunia): rumpun ±0.45 m rapat, satu jenis utama + sela daun."""
    a, b = Vector((a[0], a[1], 0.0)), Vector((b[0], b[1], 0.0))
    length = (b - a).length
    if length < 0.3:
        return
    kind = kind or rng.choice(FLOWER_KINDS[1:])
    side = (b - a).normalized().cross(UP)
    n = max(1, int(length / 0.32))
    for i in range(n):
        p = a + (b - a) * ((i + 0.5) / n) + side * rng.uniform(-0.05, 0.05)
        s = rng.uniform(0.85, 1.15)
        # ±0.75 m: menyembul di atas tembok pagar (0.45 m) & di sela jeruji
        c, R = Vector((p.x, p.y, z + 0.36 * s)), Vector((0.26, 0.22, 0.36)) * s
        _flower_mound(vb, c, R, 12, 0.36 * s, rng, [kind, kind, "hedge"])


def flower_patch(vb, x, y, z, rng):
    """Tapak dara liar di rumput: 2-4 rumpun rendah."""
    kind = rng.choice(("pink", "pink", "white"))
    for _ in range(rng.randint(2, 4)):
        p = Vector((x + rng.uniform(-0.5, 0.5), y + rng.uniform(-0.5, 0.5), z))
        s = rng.uniform(0.6, 0.9)
        _flower_mound(vb, p + UP * (0.15 * s), Vector((0.22, 0.22, 0.17)) * s, 6, 0.28 * s, rng, [kind, kind, "hedge"])
