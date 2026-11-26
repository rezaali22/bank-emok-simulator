"""Bentuk dasar (atap) + properti kampung yang bisa dipakai ulang.

Semua fungsi menulis ke MeshBuilder dalam koordinat dunia, lewat `Frame`
(koordinat lokal: depan = -Y, diputar `angle` derajat terhadap Z lalu digeser ke `center`).
"""
import math

from mathutils import Matrix, Vector


# MeshBuilder collision global (diisi oleh build script peta). None = props tanpa collision.
COL = None


def collide(fr, center, size, rz=0.0):
    """Tambah kotak collision (koordinat lokal frame) jika COL aktif."""
    if COL is not None:
        COL.box(fr.p(*center), size, "grey", rot=fr.r(0, 0, rz))


class Frame:
    def __init__(self, cx=0.0, cy=0.0, angle=0.0, cz=0.0):
        self.c = Vector((cx, cy, cz))
        self.angle = angle
        self._m = Matrix.Rotation(math.radians(angle), 3, "Z")

    def p(self, x, y, z=0.0):
        return self.c + self._m @ Vector((x, y, z))

    def r(self, rx=0.0, ry=0.0, rz=0.0):
        return (rx, ry, rz + self.angle)

    def sub(self, x, y, angle=0.0):
        """Frame anak (mis. motor di teras)."""
        w = self.p(x, y)
        return Frame(w.x, w.y, self.angle + angle, self.c.z)

    # pembungkus primitif
    def box(self, b, center, size, color, rz=0.0, group=None, bevel=True):
        return b.box(self.p(*center), size, color, group, rot=self.r(0, 0, rz), bevel=bevel)

    def box_mm(self, b, mn, mx, color, group=None, bevel=True):
        mn, mx = Vector(mn), Vector(mx)
        return self.box(b, (mn + mx) / 2, tuple(mx - mn), color, group=group, bevel=bevel)

    def cyl(self, b, center, radius, depth, color, rx=0.0, rz=0.0, **kw):
        return b.cylinder(self.p(*center), radius, depth, color, rot=self.r(rx, 0, rz), **kw)

    def sphere(self, b, center, radius, color, **kw):
        rot = kw.pop("rot", (0, 0, 0))
        return b.sphere(self.p(*center), radius, color, rot=self.r(*rot), **kw)

    def limb(self, b, p0, p1, r0, r1, color, **kw):
        return b.limb(self.p(*p0), self.p(*p1), r0, r1, color, **kw)

    def poly(self, b, verts, faces, color, **kw):
        return b.poly([self.p(*v) for v in verts], faces, color, **kw)

    def text(self, b, body, center, size, color, facing=0.0, **kw):
        """facing: 0 = menghadap -Y lokal (depan)."""
        return b.text(body, self.p(*center), size, color, rot=self.r(90, 0, facing), **kw)


# ---------------------------------------------------------------- atap
# Atap = slab bertebal: permukaan atas (genteng/seng), plafon di bawah, lisplang di keliling,
# bubungan (nok) di punggung & jurai. Tepi dibulatkan (bevel) agar tidak tajam.
RIDGE_COLOR = {"roof": "pot", "roof_dark": "bag", "zinc": "metal", "dome_green": "tunic_dark",
               "red": "red"}


def roof_slab(b, fr, verts, faces, perimeter, color, t=0.14, under="wall_white", edge="wood_dark"):
    """verts/faces: permukaan atas (CCW dari atas). perimeter: index keliling CCW dilihat dari atas.

    Bawah = permukaan atas digeser turun t (plafon, menghadap bawah), sisi = lisplang.
    """
    n = len(verts)
    low = [(x, y, z - t) for x, y, z in verts]
    fr.poly(b, verts, faces, color, bevel=True)
    fr.poly(b, low, [tuple(reversed(f)) for f in faces], under)
    allv = list(verts) + low
    sides = []
    for i, a in enumerate(perimeter):
        c = perimeter[(i + 1) % len(perimeter)]
        sides.append((a + n, c + n, c, a))
    fr.poly(b, allv, sides, edge, bevel=True)


def ridge(b, fr, p0, p1, color, r=0.07):
    """Bubungan / jurai: genteng nok setengah silinder di sepanjang garis."""
    fr.limb(b, p0, p1, r, r, RIDGE_COLOR.get(color, color), segments=8, smooth=True)


def hip_roof(b, fr, x0, y0, x1, y1, z0, h, color, edge="wood_dark", under="wall_white"):
    """Atap limasan. Bubungan sejajar sisi terpanjang."""
    w, d = x1 - x0, y1 - y0
    if w < d:  # putar 90 derajat agar bubungan di sumbu panjang
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        sub = fr.sub(cx, cy, 90)
        return hip_roof(b, sub, -d / 2, -w / 2, d / 2, w / 2, z0, h, color, edge, under)
    r = d / 2
    ym = (y0 + y1) / 2
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0 + r, ym, z0 + h), (x1 - r, ym, z0 + h)]
    if w - 2 * r < 0.01:  # persegi -> piramida
        return pyramid(b, fr, (x0 + x1) / 2, ym, r, z0, 0, z0 + h, color, edge=edge, under=under)
    roof_slab(b, fr, v, [(0, 1, 5, 4), (1, 2, 5), (2, 3, 4, 5), (3, 0, 4)], (0, 1, 2, 3), color,
              under=under, edge=edge)
    lift = 0.03
    top = [(x, y, z + lift) for x, y, z in v]
    ridge(b, fr, top[4], top[5], color)
    for c, k in ((0, 4), (3, 4), (1, 5), (2, 5)):
        ridge(b, fr, top[c], top[k], color, r=0.055)


def gable_roof(b, fr, x0, y0, x1, y1, z0, h, color, gable_color=None, wall_x=None,
               edge="wood_dark", under="wall_white"):
    """Atap pelana, bubungan di sumbu X. Segitiga gevel di posisi dinding (wall_x)."""
    ym = (y0 + y1) / 2
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, ym, z0 + h), (x1, ym, z0 + h)]
    roof_slab(b, fr, v, [(0, 1, 5, 4), (2, 3, 4, 5)], (0, 1, 5, 2, 3, 4), color, under=under, edge=edge)
    ridge(b, fr, (x0 - 0.02, ym, z0 + h + 0.03), (x1 + 0.02, ym, z0 + h + 0.03), color)
    if gable_color:
        wx0, wx1 = wall_x if wall_x else (x0, x1)
        k = 0.88  # sedikit di bawah plafon
        for x, order in ((wx1, (0, 1, 2)), (wx0, (1, 0, 2))):
            tri = [(x, y0 + (y1 - y0) * 0.08, z0 - 0.1), (x, y1 - (y1 - y0) * 0.08, z0 - 0.1),
                   (x, ym, z0 + h * k)]
            fr.poly(b, tri, [order], gable_color)


def pyramid(b, fr, cx, cy, half0, z0, half1, z1, color, edge="wood_dark", under="wall_white", ridges=True):
    """Frustum/piramida persegi (half1=0 -> runcing)."""
    x0, y0, x1, y1 = cx - half0, cy - half0, cx + half0, cy + half0
    if half1 <= 0:
        v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (cx, cy, z1)]
        roof_slab(b, fr, v, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], (0, 1, 2, 3), color,
                  under=under, edge=edge)
        if ridges:
            for c in range(4):
                ridge(b, fr, (*v[c][:2], z0 + 0.03), (cx, cy, z1 + 0.03), color, r=0.055)
        return
    t0, s0, t1, s1 = cx - half1, cy - half1, cx + half1, cy + half1
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (t0, s0, z1), (t1, s0, z1), (t1, s1, z1), (t0, s1, z1)]
    roof_slab(b, fr, v, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)],
              (0, 1, 2, 3), color, under=under, edge=edge)
    if ridges:
        for c in range(4):
            ridge(b, fr, (*v[c][:2], z0 + 0.03), (*v[c + 4][:2], z1 + 0.03), color, r=0.055)


def shed_roof(b, fr, x0, y_front, x1, y_back, z_front, z_back, color, thick=0.1,
              edge="wood", under="wood_light"):
    """Atap miring satu arah (rendah di depan)."""
    v = [(x0, y_front, z_front), (x1, y_front, z_front), (x1, y_back, z_back), (x0, y_back, z_back)]
    roof_slab(b, fr, v, [(0, 1, 2, 3)], (0, 1, 2, 3), color, t=thick, under=under, edge=edge)


# ---------------------------------------------------------------- vegetasi
GREENS = ("plant", "plant_dark", "plant", "plant_dark")  # bukan grass*: id 10 = pola tanah


def blob(b, center, radius, color, rng, segments=12, rings=8, lumps=0.12):
    """Gumpalan daun halus: ellipsoid smooth dengan tonjolan frekuensi rendah (bukan noise per vertex,
    yang membuat shading smooth jadi belang)."""
    if isinstance(radius, (int, float)):
        radius = (radius, radius, radius)
    c = Vector(center)
    faces = b.sphere(c, radius, color, segments=segments, rings=rings, smooth=True)
    waves = [(Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized() * rng.uniform(2, 4),
              rng.uniform(0, 6.28)) for _ in range(3)]
    for v in {v for f in faces for v in f.verts}:
        d = v.co - c
        n = d.normalized()
        k = 1.0 + lumps * sum(math.sin(n.dot(w) + ph) for w, ph in waves) / 3
        v.co = c + d * k
    return faces


def leaf(b, base, direction, length, width, rise, droop, color, fold=0.35, n=8):
    """Daun/pelepah melengkung: lebar meruncing ke ujung, lipatan tengah (V), dua sisi.

    Pusat daun di t: base + arah*length*t + Z*(rise*t - droop*t^2). width = setengah lebar maksimum.
    """
    d = Vector(direction)
    d.z = 0
    d.normalize()
    side = Vector((-d.y, d.x, 0))
    up = Vector((0, 0, 1))
    top = []
    for i in range(n + 1):
        t = i / n
        c = Vector(base) + d * length * t + up * (rise * t - droop * t * t)
        w = max(0.01, width * math.sin(math.pi * (0.12 + 0.88 * t)) ** 0.8)
        drop = up * (-fold * w)
        top += [c - side * w + drop, c, c + side * w + drop]
    bot = [v - up * 0.006 for v in top]
    faces_top, faces_bot = [], []
    k = len(top)
    for i in range(n):
        l0, c0, r0 = 3 * i, 3 * i + 1, 3 * i + 2
        l1, c1, r1 = l0 + 3, c0 + 3, r0 + 3
        faces_top += [(l0, l1, c1, c0), (c0, c1, r1, r0)]
        faces_bot += [(c0 + k, c1 + k, l1 + k, l0 + k), (r0 + k, r1 + k, c1 + k, c0 + k)]
    return b.poly(top + bot, faces_top + faces_bot, color, smooth=True)


def tree(b, col, x, y, rng, z=0.06):
    """Pohon rindang (mangga/jambu): batang + 2 dahan + tajuk gumpalan."""
    h = rng.uniform(1.6, 2.4)
    b.cylinder((x, y, z + h / 2), 0.17, h, "trunk", segments=12, radius_top=0.12, smooth=True)
    top = Vector((x, y, z + h))
    for _ in range(2):
        a = rng.uniform(0, 6.28)
        b.limb(top - Vector((0, 0, 0.3)), top + Vector((math.cos(a) * 0.6, math.sin(a) * 0.6, 0.7)),
               0.09, 0.05, "trunk", segments=8)
    for _ in range(rng.randint(5, 7)):
        r = rng.uniform(0.65, 1.05)
        blob(b, (x + rng.uniform(-0.75, 0.75), y + rng.uniform(-0.75, 0.75), z + h + rng.uniform(0.3, 1.3)),
             (r, r, r * 0.85), rng.choice(GREENS), rng)
    col.box((x, y, z + 1.0), (0.4, 0.4, 2.0), "grey")


def coconut(b, col, x, y, rng, z=0.06):
    """Pohon kelapa: batang melengkung + pelepah melengkung menjuntai."""
    h = rng.uniform(5.0, 6.5)
    lean = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0)).normalized() * rng.uniform(0.4, 0.9)
    pts = [Vector((x, y, z)) + lean * (t * t) + Vector((0, 0, h * t)) for t in (0, 0.25, 0.5, 0.75, 1.0)]
    for i in range(4):
        b.limb(pts[i], pts[i + 1], 0.17 - i * 0.02, 0.15 - i * 0.02, "trunk", segments=10)
    top = pts[-1]
    n = rng.randint(8, 10)
    for i in range(n):
        a = 2 * math.pi * i / n + rng.uniform(-0.2, 0.2)
        d = Vector((math.cos(a), math.sin(a), 0))
        leaf(b, top, d, rng.uniform(2.0, 2.5), 0.3, rng.uniform(0.8, 1.1), rng.uniform(1.4, 1.9),
             "plant" if i % 2 else "plant_dark")
    for i in range(3):
        a = 2 * math.pi * i / 3
        b.sphere(top + Vector((math.cos(a) * 0.18, math.sin(a) * 0.18, -0.2)), 0.12, "plant_dark",
                 segments=10, rings=8)
    col.box((x, y, z + 1.0), (0.4, 0.4, 2.0), "grey")


def banana(b, col, x, y, rng, z=0.06):
    for k in range(rng.randint(1, 3)):
        ox, oy = rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.4)
        h = rng.uniform(1.4, 2.0)
        bx, by = x + ox, y + oy
        b.cylinder((bx, by, z + h / 2), 0.12, h, "plant_dark", segments=10, radius_top=0.09, smooth=True)
        for i in range(5):
            a = 2 * math.pi * i / 5 + rng.uniform(0, 1)
            leaf(b, (bx, by, z + h - 0.05), (math.cos(a), math.sin(a), 0), rng.uniform(1.1, 1.4), 0.24,
                 rng.uniform(0.6, 0.9), rng.uniform(0.5, 0.8), "plant", fold=0.25, n=7)
    col.box((x, y, z + 0.8), (0.4, 0.4, 1.6), "grey")


def bush(b, x, y, rng, z=0.06, scale=1.0):
    for _ in range(rng.randint(2, 4)):
        r = rng.uniform(0.3, 0.5) * scale
        blob(b, (x + rng.uniform(-0.35, 0.35), y + rng.uniform(-0.35, 0.35), z + r * 0.7), r,
             rng.choice(GREENS), rng, segments=10, rings=7)


def flower_pot(b, fr, x, y, z, rng):
    collide(fr, (x, y, z + 0.3), (0.34, 0.34, 0.6))
    fr.cyl(b, (x, y, z + 0.15), 0.13, 0.3, "pot", segments=12, radius_top=0.16)
    blob(b, fr.p(x, y, z + 0.42), (0.22, 0.22, 0.2), rng.choice(("plant", "plant_dark")), rng,
         segments=10, rings=7)
    if rng.random() < 0.6:
        fr.sphere(b, (x + 0.06, y - 0.05, z + 0.58), 0.06, rng.choice(("red", "yellow", "hijab")),
                  segments=8, rings=6)


def _rot_to(direction):
    """Euler (derajat) yang memutar sumbu Y lokal box ke `direction`."""
    q = Vector((0, 1, 0)).rotation_difference(direction.normalized())
    return tuple(math.degrees(a) for a in q.to_euler("XYZ"))


# ---------------------------------------------------------------- benda
MOTOR_COLORS = ("red", "banner_blue", "black", "fridge_red", "white")


def motor(b, fr, color="red"):
    """Motor bebek, panjang ±1.8 m sepanjang sumbu X lokal, di origin frame."""
    for x in (-0.62, 0.62):
        fr.cyl(b, (x, 0, 0.3), 0.29, 0.1, "black", rx=90, segments=12)
        fr.cyl(b, (x, 0, 0.3), 0.15, 0.12, "metal", rx=90, segments=8)
    fr.box(b, (-0.05, 0, 0.55), (0.9, 0.24, 0.3), color)                  # bodi tengah
    fr.box(b, (-0.3, 0, 0.78), (0.65, 0.26, 0.12), "black")               # jok
    fr.box(b, (-0.55, 0, 0.62), (0.45, 0.28, 0.22), color)                # bodi belakang
    fr.limb(b, (0.62, 0, 0.3), (0.42, 0, 0.95), 0.03, 0.03, "metal", segments=8)
    fr.box(b, (0.45, 0, 0.82), (0.25, 0.3, 0.3), color)                   # tameng depan
    fr.box(b, (0.42, 0, 1.0), (0.06, 0.62, 0.04), "black")                # stang
    fr.sphere(b, (0.56, 0, 0.96), 0.07, "yellow", segments=8, rings=6)
    fr.box(b, (-0.78, 0, 0.66), (0.12, 0.2, 0.08), "red")                 # lampu belakang
    collide(fr, (0, 0, 0.5), (1.75, 0.45, 1.0))


def plastic_chair(b, fr, x, y, z, color, facing=0.0):
    sub = fr.sub(x, y, facing)
    sub.box(b, (0, 0, z + 0.42), (0.42, 0.42, 0.04), color)
    sub.box(b, (0, 0.2, z + 0.65), (0.42, 0.04, 0.42), color)
    for sx in (-0.18, 0.18):
        for sy in (-0.18, 0.18):
            sub.box(b, (sx, sy, z + 0.21), (0.04, 0.04, 0.42), color)
    collide(sub, (0, 0, z + 0.45), (0.45, 0.45, 0.9))


def electric_pole(b, col, x, y, z=0.0):
    """Tiang listrik beton. Return titik ujung untuk kabel (dua kabel)."""
    h = 7.0
    b.cylinder((x, y, z + h / 2), 0.13, h, "grey", segments=12, radius_top=0.09, smooth=True)
    b.box((x, y, z + h - 0.35), (1.3, 0.1, 0.1), "black")
    pts = []
    for dx in (-0.55, 0.55):
        b.cylinder((x + dx, y, z + h - 0.25), 0.04, 0.12, "plastic_white", segments=8, smooth=True)
        pts.append(Vector((x + dx, y, z + h - 0.2)))
    b.box((x, y + 0.14, z + 4.0), (0.3, 0.12, 0.4), "grey")              # kotak trafo kecil / meteran
    col.box((x, y, z + 1.0), (0.3, 0.3, 2.0), "grey")
    return pts


def wire(b, p0, p1, sag=0.6, segments=4):
    pts = []
    for i in range(segments + 1):
        t = i / segments
        p = p0.lerp(p1, t)
        p.z -= sag * 4 * t * (1 - t)
        pts.append(p)
    for a, c in zip(pts, pts[1:]):
        b.limb(a, c, 0.012, 0.012, "black", segments=3, smooth=False, caps=False)


def clothes_on_fence(b, fr, x0, x1, y, z, rng):
    """Jemuran di atas pagar: kain warna-warni tersampir."""
    x = x0
    while x < x1 - 0.4:
        w = rng.uniform(0.35, 0.6)
        if rng.random() < 0.6:
            fr.box(b, (x + w / 2, y, z - 0.25), (w, 0.05, 0.55),
                   rng.choice(("hijab", "cloth_purple", "banner_blue", "yellow", "white", "tunic", "red")))
        x += w + rng.uniform(0.05, 0.3)
