"""Bangunan kampung. Semua dalam koordinat lokal Frame: depan (pintu) = -Y.

Tiap builder: fn(b, col, fr, W, D, rng, **opsi) -> dict info
    b   : MeshBuilder visual bangunan
    col : MeshBuilder collision global (-colonly)
    W,D : lebar (X lokal) & dalam (Y lokal) kavling dalam meter
    info["door"] = (x, y) lokal titik interaksi di depan pintu
"""
import random
import zlib

from . import props
from .props import gable_roof, hip_roof, pyramid, shed_roof

WALL_COLORS = ("wall_cream", "wall_yellow", "wall_blue", "wall_pink", "wall_white", "wall_paint")
ROOF_COLORS = ("roof", "roof", "roof_dark", "roof")
GROUND_Z = 0.06


def window_style(rng):
    """Gaya jendela satu rumah (semua jendelanya seragam): teralis besi, palang kaca."""
    return {"teralis": rng.random() < 0.35, "muntin": rng.random() < 0.5}


def _window(b, fr, x, y, z, w=1.0, h=1.2, frame_col="wood", rz=0.0, sill="wall_white", style=None):
    """Jendela kayu dua daun di dinding yang menghadap -Y lokal (permukaan dinding di y).

    Kusen menjorok 8 cm; kaca = satu quad material kaca (MeshBuilder.glass, window_glass.gdshader) yang
    menggambar pantulan langit, ruangan di baliknya, gorden & vitrase. Daun jendela berbingkai + palang
    opsional, grendel, ambang, lubang angin berkisi miring di atas, teralis besi opsional.
    """
    style = style or {}
    sub = fr.sub(x, y, rz)
    t, d = 0.07, 0.12
    hw, hh = w / 2, h / 2
    for cx, cz, sx, sz in ((-hw + t / 2, 0, t, h), (hw - t / 2, 0, t, h),
                           (0, hh - t / 2, w - 2 * t, t), (0, -hh + t / 2, w - 2 * t, t)):
        sub.box(b, (cx, -d / 2 + 0.03, z + cz), (sx, d, sz), frame_col)
    gx, gz, gy = hw - t, hh - t, -0.012
    sub.glass(b, [(-gx, gy, z - gz), (gx, gy, z - gz), (gx, gy, z + gz), (-gx, gy, z + gz)])
    # daun jendela: bingkai tiap daun (bertemu di tengah), palang horizontal opsional
    sw, sd = 0.05, 0.035
    ys = gy - sd / 2 - 0.002
    for c0, c1 in ((-gx, 0.0), (0.0, gx)):
        mid, span = (c0 + c1) / 2, c1 - c0
        sub.box(b, (c0 + sw / 2, ys, z), (sw, sd, 2 * gz), frame_col)
        sub.box(b, (c1 - sw / 2, ys, z), (sw, sd, 2 * gz), frame_col)
        sub.box(b, (mid, ys, z + gz - sw / 2), (span - 2 * sw, sd, sw), frame_col)
        sub.box(b, (mid, ys, z - gz + 0.035), (span - 2 * sw, sd, 0.07), frame_col)
        if style.get("muntin"):
            sub.box(b, (mid, ys, z + gz * 0.3), (span - 2 * sw, sd * 0.8, 0.03), frame_col)
    sub.box(b, (0.07, ys - sd / 2 - 0.008, z), (0.014, 0.016, 0.12), "black", bevel=False)  # grendel
    sub.box(b, (0, -0.08, z - hh - 0.03), (w + 0.14, 0.18, 0.06), sill)                     # ambang bawah
    # lubang angin: kusen, rongga gelap, kisi kayu miring
    vz, vw, vh = z + hh + 0.15, w * 0.9, 0.2
    sub.box(b, (0, -0.03, vz), (vw, 0.09, vh), frame_col)
    sub.box(b, (0, -0.077, vz), (vw - 0.08, 0.004, vh - 0.07), "black", bevel=False)
    for k in range(3):
        b.box(sub.p(0, -0.08, vz - 0.04 + k * 0.04), (vw - 0.08, 0.008, 0.042), frame_col,
              rot=sub.r(-40, 0, 0), bevel=False)
    if style.get("teralis"):
        n = max(3, round(2 * gx / 0.12))
        for k in range(n + 1):
            sub.box(b, (-gx + k * 2 * gx / n, -0.1, z), (0.014, 0.014, 2 * gz + 0.06), "black", bevel=False)
        for zz in (z - gz * 0.35, z + gz * 0.35):
            sub.box(b, (0, -0.1, zz), (2 * gx + 0.06, 0.022, 0.012), "black", bevel=False)


def _door(b, fr, x, y, z0, w=0.9, h=2.1, col="wood_dark", frame="wood"):
    """Pintu panel: kusen bingkai menjorok, daun pintu mundur 5 cm, dua panel timbul."""
    t = 0.08
    fr.box_mm(b, (x - w / 2 - t, y - 0.1, z0), (x - w / 2, y + 0.02, z0 + h + t), frame)
    fr.box_mm(b, (x + w / 2, y - 0.1, z0), (x + w / 2 + t, y + 0.02, z0 + h + t), frame)
    fr.box_mm(b, (x - w / 2, y - 0.1, z0 + h), (x + w / 2, y + 0.02, z0 + h + t), frame)
    fr.box_mm(b, (x - w / 2, y - 0.05, z0), (x + w / 2, y + 0.01, z0 + h), col)
    for zc in (0.3, 0.72):
        fr.box(b, (x, y - 0.06, z0 + h * zc), (w * 0.7, 0.03, h * 0.3), frame)
    fr.sphere(b, (x + w * 0.35, y - 0.1, z0 + 1.0), 0.03, "gold", segments=8, rings=6)


def _parabola(b, fr, x, y, z, rng):
    """Antena parabola di atas atap (khas kampung): tiang, piringan miring ke depan, LNB."""
    fr.limb(b, (x, y, z - 0.2), (x, y, z + 0.5), 0.025, 0.025, "black", segments=6)
    col = rng.choice(("plastic_white", "grey", "metal"))
    yaw = rng.uniform(-30, 30)
    fr.cyl(b, (x, y - 0.05, z + 0.68), 0.07, 0.14, col, rx=40, rz=yaw, segments=16, radius_top=0.4)
    sub = fr.sub(x, y, yaw)
    sub.limb(b, (0, -0.05, z + 0.68), (0, -0.42, z + 0.98), 0.012, 0.012, "black", segments=4)
    sub.sphere(b, (0, -0.44, z + 0.99), 0.04, "grey", segments=6, rings=4)


def _fence(b, col, fr, x0, x1, y, gap, wall, rng, rz=0.0):
    """Pagar: tembok rendah + jeruji besi. gap = (gx0, gx1) celah pintu pagar atau None."""
    segs = [(x0, x1)] if not gap else [(x0, gap[0]), (gap[1], x1)]
    sub = fr.sub(0, 0, rz)
    for a, c in segs:
        if c - a < 0.2:
            continue
        sub.box_mm(b, (a, y - 0.08, GROUND_Z), (c, y + 0.08, GROUND_Z + 0.45), wall)
        sub.box_mm(b, (a, y - 0.09, GROUND_Z + 0.45), (c, y + 0.09, GROUND_Z + 0.5), "stone")
        sub.box_mm(b, (a, y - 0.02, GROUND_Z + 1.05), (c, y + 0.02, GROUND_Z + 1.1), "black")
        x = a + 0.1
        while x < c - 0.05:
            sub.box(b, (x, y, GROUND_Z + 0.78), (0.025, 0.025, 0.56), "black")
            x += 0.2
        for px in (a, c):
            sub.box(b, (px, y, GROUND_Z + 0.6), (0.2, 0.2, 1.2), wall)
        # collision di koordinat dunia
        mid = sub.p((a + c) / 2, y, GROUND_Z + 0.6)
        col.box(mid, (c - a, 0.2, 1.2), "grey", rot=sub.r())


# ====================================================================== rumah
def _teras_items(b, fr, x0, x1, ty0, ty1, tz, door_x, rng, ketua, owner):
    """Teras (x0..x1, kedalaman ty0..ty1 = depan..dinding): motor sejajar dinding di kiri/kanan pintu.

    Undian motor memakai rng sendiri (per rumah) agar undian lain rumah ini tidak bergeser."""
    from . import motor_spec
    mrng = random.Random(zlib.crc32(f"motor:{owner}".encode()))
    gap = 0.55                                    # pintu 0.9 m + ruang lewat
    spans = [[x0 + 0.2, door_x - gap], [door_x + gap, x1 - 0.2]]
    used = []                                     # rentang x terpakai (untuk pot)
    order = sorted(range(2), key=lambda i: spans[i][1] - spans[i][0], reverse=True)
    n_motor = 2 if mrng.random() < 0.4 else 1
    motor_spans = []
    for k, i in enumerate(order[:n_motor]):
        a, c = spans[i]
        room = c - a + (0.3 if k == 0 else 0.0)   # motor pertama boleh sedikit menutupi depan pintu
        if room < 1.8:
            continue
        kind = motor_spec.pick_type(mrng, max_length=room - 0.05)
        L = motor_spec.TYPES[kind]["length"]
        slack = max(0.0, (c - a) - L)
        if i == 0:   # kiri pintu: rapat ke ujung luar bila sempit
            cx = a + L / 2 + mrng.uniform(0.0, slack) if slack > 0 else c + 0.3 - L / 2 - 0.02
            cx = max(cx, a + L / 2 - 0.1)
        else:
            cx = c - L / 2 - mrng.uniform(0.0, slack) if slack > 0 else a - 0.3 + L / 2 + 0.02
            cx = min(cx, c - L / 2 + 0.1)
        y = ty0 + 0.78 + mrng.uniform(-0.06, 0.06)
        props.parked_motor(fr, cx, y, tz, mrng, kind=kind, owner=owner)
        used.append((cx - L / 2, cx + L / 2))
        motor_spans.append(i)
    free = [i for i in range(2) if i not in motor_spans]
    if ketua:
        # bangku kayu panjang di sisi tanpa motor (atau sisi terluas yang masih muat)
        i = free[0] if free else order[0]
        a, c = spans[i]
        bx0 = a + 0.1 if i == 0 else c - 1.7
        if c - a >= 1.7:
            yb = ty1
            fr.box_mm(b, (bx0, yb - 0.6, tz + 0.4), (bx0 + 1.6, yb - 0.15, tz + 0.45), "wood")
            fr.box_mm(b, (bx0, yb - 0.2, tz + 0.45), (bx0 + 1.6, yb - 0.15, tz + 0.9), "wood")
            for lx in (bx0 + 0.05, bx0 + 1.55):
                fr.box(b, (lx, yb - 0.4, tz + 0.2), (0.06, 0.4, 0.4), "wood_dark")
            props.collide(fr, (bx0 + 0.8, yb - 0.38, tz + 0.45), (1.6, 0.46, 0.9))
    elif free and rng.random() < 0.7:
        a, c = spans[free[0]]
        if c - a >= 1.1:
            cx = a + 0.55 if free[0] == 0 else c - 0.55
            for dx in (-0.3, 0.3):
                props.plastic_chair(b, fr, cx + dx, ty1 - 0.5, tz, rng.choice(("red", "galon", "plastic_white")))
    # pot bunga di tepi depan teras, hanya di tempat yang tidak tertutup motor
    spots = [x0 + 0.35, x1 - 0.35, door_x - 0.85, door_x + 0.85]
    n_pot = 3 if ketua else rng.randint(0, 2)
    for px in spots:
        if n_pot <= 0:
            break
        if x0 + 0.3 <= px <= x1 - 0.3 and not any(u0 - 0.3 < px < u1 + 0.3 for u0, u1 in used) \
                and abs(px - door_x) > 0.7:
            props.flower_pot(b, fr, px, ty0 + 0.35, tz, rng)
            n_pot -= 1


def house(b, col, fr, W, D, rng, wall=None, roof=None, roof_type=None, fence=None, ketua=False, owner=""):
    wall = wall or rng.choice(WALL_COLORS)
    roof = roof or rng.choice(ROOF_COLORS)
    roof_type = roof_type or rng.choice(("hip", "hip", "gable"))
    fence = rng.random() < 0.65 if fence is None else fence

    fence_y = -D / 2 + 0.15
    teras_y0 = -D / 2 + 1.0
    x0, x1 = -W / 2 + 0.45, W / 2 - 0.45
    y0, y1 = teras_y0 + 1.5, D / 2 - 0.45
    H = 3.0
    z = GROUND_Z

    # pondasi & dinding
    fr.box_mm(b, (x0 - 0.06, y0 - 0.06, 0), (x1 + 0.06, y1 + 0.06, z + 0.25), "stone")
    fr.box_mm(b, (x0, y0, z + 0.25), (x1, y1, z + 0.8), "stone" if wall != "wall_paint" else "wall_lower")
    fr.box_mm(b, (x0, y0, z + 0.8), (x1, y1, H), wall)
    col.box(fr.p((x0 + x1) / 2, (y0 + y1) / 2, 1.5), (x1 - x0, y1 - y0, 3.0), "grey", rot=fr.r())

    # teras
    fr.box_mm(b, (x0, teras_y0, 0), (x1, y0, z + 0.2), "floor_a")
    fr.box_mm(b, (x0, teras_y0 - 0.25, 0), (x1, teras_y0, z + 0.1), "stone")  # undakan
    props.collide(fr, ((x0 + x1) / 2, (teras_y0 + y0) / 2, (z + 0.2) / 2), (x1 - x0, y0 - teras_y0, z + 0.2))
    props.collide(fr, ((x0 + x1) / 2, teras_y0 - 0.125, (z + 0.1) / 2), (x1 - x0, 0.25, z + 0.1))
    for px in (x0 + 0.15, x1 - 0.15):
        fr.box(b, (px, teras_y0 + 0.15, (z + 0.2 + H) / 2), (0.2, 0.2, H - z - 0.2), "wall_white")
        col.box(fr.p(px, teras_y0 + 0.15, 1.5), (0.2, 0.2, 3.0), "grey", rot=fr.r())
    fr.box_mm(b, (x0, teras_y0 + 0.05, H - 0.2), (x1, teras_y0 + 0.25, H), "wall_white")

    # fasad depan
    door_x = rng.choice((0.0, -(x1 - x0) * 0.22, (x1 - x0) * 0.22)) if W > 5 else 0.0
    frame = rng.choice(("wood", "wood", "wood_dark", "wall_white"))
    style = window_style(rng)
    _door(b, fr, door_x, y0, z + 0.2, frame=frame if frame != "wall_white" else "wood")
    for wx in (door_x - 1.35, door_x + 1.35):
        if x0 + 0.6 < wx < x1 - 0.6:
            _window(b, fr, wx, y0, 1.65, frame_col=frame, style=style)
    # jendela samping
    for side, xx in ((90, x1), (-90, x0)):
        if y1 - y0 > 2.4:
            _window(b, fr.sub(xx, (y0 + y1) / 2, side), 0, 0, 1.65, w=0.9, frame_col=frame, style=style)

    # atap (lisplang = sisi slab atap)
    rx0, rx1, ry0, ry1 = x0 - 0.5, x1 + 0.5, teras_y0 - 0.45, y1 + 0.5
    rh = min(1.7, 0.45 * (ry1 - ry0))
    edge = rng.choice(("wood_dark", "wood_dark", "wall_white"))
    if roof_type == "hip":
        hip_roof(b, fr, rx0, ry0, rx1, ry1, H, rh, roof, edge=edge)
    else:
        gable_roof(b, fr, rx0, ry0, rx1, ry1, H, rh, roof, gable_color=wall, wall_x=(x0, x1), edge=edge)
    # parabola di lereng atap depan (hanya jika lereng depan memanjang di X)
    r = (ry1 - ry0) / 2
    if rng.random() < 0.3 and (roof_type == "gable" or rx1 - rx0 > ry1 - ry0) and rx1 - rx0 > 4.0:
        py = ry0 + r * 0.55
        _parabola(b, fr, rng.choice((rx0 + r + 0.4, rx1 - r - 0.4)), py, H + rh * (py - ry0) / r, rng)

    # isi teras: tiap rumah punya motor (kadang dua), lalu bangku/kursi & pot di ruang yang tersisa
    _teras_items(b, fr, x0, x1, teras_y0, y0, z + 0.2, door_x, rng, ketua, owner)

    # pagar depan + samping
    gap = (door_x - 0.8, door_x + 0.8)
    if fence:
        _fence(b, col, fr, -W / 2 + 0.15, W / 2 - 0.15, fence_y, gap, wall, rng)
        if rng.random() < 0.35:
            props.clothes_on_fence(b, fr, -W / 2 + 0.3, gap[0], fence_y, GROUND_Z + 1.1, rng)
        # bedeng bunga di balik pagar (halaman antara pagar & undakan teras ±0.6 m)
        for a, c in ((-W / 2 + 0.4, gap[0] - 0.1), (gap[1] + 0.1, W / 2 - 0.4)):
            if props.FLOWER_RNG.random() < 0.8:
                props.flower_bed(b, fr, a, c, fence_y + 0.36, z=GROUND_Z)
    else:
        for bx in (-W / 2 + 0.6, W / 2 - 0.6):
            if rng.random() < 0.7:
                props.bush(b, *fr.p(bx, fence_y + 0.3)[:2], rng, scale=0.8)
        # tanpa pagar: bedeng bunga di antara dua semak, sisi pintu tetap terbuka
        for a, c in ((-W / 2 + 1.1, door_x - 0.9), (door_x + 0.9, W / 2 - 1.1)):
            if props.FLOWER_RNG.random() < 0.6:
                props.flower_bed(b, fr, a, c, fence_y + 0.3, z=GROUND_Z)
    return {"door": (door_x, -D / 2 + 0.55), "wall": wall}


# ====================================================================== kantor
def kantor(b, col, fr, W, D, rng):
    """Kantor Bank Emok: ruko 1 lantai dengan papan nama, warna seragam (toska)."""
    z = GROUND_Z
    x0, x1 = -W / 2 + 0.4, W / 2 - 0.4
    y0, y1 = -D / 2 + 2.4, D / 2 - 0.4
    H = 3.6
    fr.box_mm(b, (x0 - 0.1, -D / 2 + 0.2, 0), (x1 + 0.1, y1 + 0.1, z + 0.18), "floor_a")
    props.collide(fr, (0, (-D / 2 + 0.2 + y1 + 0.1) / 2, (z + 0.18) / 2), (x1 - x0 + 0.2, y1 + 0.1 + D / 2 - 0.2, z + 0.18))
    fr.box_mm(b, (x0, y0, z), (x1, y1, z + 0.6), "tunic")
    fr.box_mm(b, (x0, y0, z + 0.6), (x1, y1, H), "wall_white")
    fr.box_mm(b, (x0, y1 - 0.2, H), (x1, y1, H + 0.6), "wall_white")
    props.roof_slab(b, fr, [(x0, y0 + 0.2, H + 1.0), (x1, y0 + 0.2, H + 1.0), (x1, y1, H + 0.5),
                            (x0, y1, H + 0.5)], [(0, 1, 2, 3)], (0, 1, 2, 3), "zinc", t=0.1,
                    under="metal", edge="metal")
    for side, xx in ((90, x1), (-90, x0)):
        n = max(1, int((y1 - y0) / 2.2))
        for k in range(n):
            yy = y0 + (k + 0.5) * (y1 - y0) / n
            _window(b, fr.sub(xx, yy, side), 0, 0, 1.9, w=1.2, h=1.4, frame_col="metal")
    # fasad + parapet + papan nama
    fr.box_mm(b, (x0 - 0.1, y0 - 0.2, z), (x1 + 0.1, y0, H + 1.3), "wall_white")
    fr.box_mm(b, (x0 + 0.2, y0 - 0.32, H + 0.05), (x1 - 0.2, y0 - 0.2, H + 1.15), "tunic")
    fr.text(b, "BANK EMOK", (0, y0 - 0.34, H + 0.62), 0.62, "white")
    fr.box_mm(b, (x0 + 0.2, y0 - 0.34, H + 0.08), (x1 - 0.2, y0 - 0.32, H + 0.16), "yellow")
    # kaca etalase (ruangan kantor di baliknya digambar shader) & pintu kaca
    gy = y0 - 0.23
    for gx0, gx1 in ((x0 + 0.4, -0.8), (0.8, x1 - 0.4)):
        fr.glass(b, [(gx0, gy, z + 0.6), (gx1, gy, z + 0.6), (gx1, gy, z + 2.6), (gx0, gy, z + 2.6)])
    for xx in (x0 + 0.4, -0.8, 0.8, x1 - 0.4):
        fr.box(b, (xx, y0 - 0.25, z + 1.6), (0.08, 0.1, 2.0), "metal")
    fr.glass(b, [(-0.75, gy, z + 0.18), (0.75, gy, z + 0.18), (0.75, gy, z + 2.5), (-0.75, gy, z + 2.5)])
    fr.box(b, (0, y0 - 0.27, z + 1.35), (0.05, 0.05, 2.3), "metal")
    fr.box_mm(b, (-0.85, y0 - 0.28, z + 2.5), (0.85, y0 - 0.2, z + 2.62), "metal")
    # kanopi teras
    cy0 = -D / 2 + 0.5
    fr.box_mm(b, (x0, cy0, 2.9), (x1, y0 - 0.2, 3.0), "tunic")
    for px in (x0 + 0.2, x1 - 0.2):
        fr.box(b, (px, cy0 + 0.15, 1.5), (0.14, 0.14, 2.9), "metal")
        col.box(fr.p(px, cy0 + 0.15, 1.5), (0.2, 0.2, 3.0), "grey", rot=fr.r())
    # motor dinas & tamu: parkir tegak lurus menghadap etalase, berjajar di kiri teras
    from . import motor_spec
    mrng = random.Random(zlib.crc32(b"motor:Kantor"))
    for i in range(3):
        kind = motor_spec.pick_type(mrng)
        L = motor_spec.TYPES[kind]["length"]
        props.parked_motor(fr, x0 + 0.75 + i * 0.85, y0 - 0.25 - L / 2, z + 0.18, mrng, kind=kind,
                           angle=90.0 + mrng.uniform(-4.0, 4.0), owner="Kantor")
    for px in (x1 - 0.5, 1.2):
        props.flower_pot(b, fr, px, y0 - 0.6, z + 0.18, rng)
    col.box(fr.p((x0 + x1) / 2, (y0 + y1) / 2 - 0.1, 1.8), (x1 - x0, y1 - y0 + 0.2, 3.6), "grey", rot=fr.r())
    return {"door": (0.0, -D / 2 + 0.6)}


# ====================================================================== warung
PRODUCT_COLORS = ("red", "yellow", "galon", "plant", "white", "tunic", "fridge_red", "banner_blue",
                  "hijab", "gold", "cloth_purple")


def warung(b, col, fr, W, D, rng):
    """Warung kelontong: ruang belakang, etalase, rak barang, renteng sachet, kulkas."""
    z = GROUND_Z
    x0, x1 = -W / 2 + 0.25, W / 2 - 0.25
    yb0, yb1 = 0.2, D / 2 - 0.2            # ruang belakang
    yf = -D / 2 + 0.5                      # tepi depan atap
    fr.box_mm(b, (x0, yf - 0.1, 0), (x1, yb1, z + 0.12), "floor_b")
    props.collide(fr, ((x0 + x1) / 2, (yf - 0.1 + yb1) / 2, (z + 0.12) / 2), (x1 - x0, yb1 - yf + 0.1, z + 0.12))
    fr.box_mm(b, (x0, yb0, z), (x1, yb1, z + 0.5), "stone")
    fr.box_mm(b, (x0, yb0, z + 0.5), (x1, yb1, 2.6), "bamboo")
    for k in range(int((x1 - x0) / 0.5)):
        xx = x0 + 0.25 + k * 0.5
        fr.box(b, (xx, yb0 - 0.01, 1.55), (0.03, 0.03, 2.1), "wood_light")
    col.box(fr.p((x0 + x1) / 2, (yb0 + yb1) / 2, 1.3), (x1 - x0, yb1 - yb0, 2.6), "grey", rot=fr.r())
    # rak barang
    for zz in (0.75, 1.25, 1.75, 2.2):
        fr.box_mm(b, (x0 + 0.2, yb0 - 0.35, zz - 0.03), (x1 - 0.2, yb0 - 0.02, zz), "wood_light")
        if zz > 2.1:
            continue
        x = x0 + 0.25
        while x < x1 - 0.3:
            w = rng.uniform(0.1, 0.22)
            h = rng.uniform(0.15, 0.35)
            fr.box(b, (x + w / 2, yb0 - 0.18, zz + h / 2), (w, 0.22, h), rng.choice(PRODUCT_COLORS))
            x += w + 0.03
    for k in range(6):  # toples kerupuk di rak atas
        fr.cyl(b, (x0 + 0.5 + k * 0.45, yb0 - 0.2, 2.35), 0.11, 0.28, "glass", segments=8)
        fr.cyl(b, (x0 + 0.5 + k * 0.45, yb0 - 0.2, 2.53), 0.08, 0.06, "red", segments=8)
    # etalase / meja jualan
    cy = -0.75
    fr.box_mm(b, (x0 + 0.3, cy - 0.3, z), (x1 - 1.3, cy + 0.3, z + 0.9), "wood")
    fr.box_mm(b, (x0 + 0.25, cy - 0.35, z + 0.9), (x1 - 1.25, cy + 0.35, z + 0.95), "wood_light")
    fr.box_mm(b, (x0 + 0.4, cy - 0.31, z + 0.35), (x1 - 1.4, cy - 0.29, z + 0.8), "glass")
    for k in range(4):
        cx = x0 + 0.6 + k * 0.55
        fr.cyl(b, (cx, cy, z + 1.1), 0.12, 0.3, "glass", segments=8)
        fr.cyl(b, (cx, cy, z + 1.05), 0.1, 0.16, rng.choice(("yellow", "gold", "red")), segments=8)
    col.box(fr.p((x0 + x1 - 1.0) / 2, cy, 0.5), (x1 - x0 - 1.6, 0.6, 1.0), "grey", rot=fr.r())
    # atap miring + tiang
    shed_roof(b, fr, x0 - 0.3, yf - 0.4, x1 + 0.3, yb1 + 0.3, 2.45, 3.05, "roof")
    for px in (x0 + 0.05, x1 - 0.05):
        fr.box(b, (px, yf, 1.25), (0.12, 0.12, 2.4), "wood")
        col.box(fr.p(px, yf, 1.25), (0.15, 0.15, 2.5), "grey", rot=fr.r())
    fr.box_mm(b, (x0, yf - 0.06, 2.28), (x1, yf + 0.06, 2.4), "wood")
    # renteng sachet bergantung
    x = x0 + 0.4
    while x < x1 - 0.4:
        c = rng.choice(("yellow", "red", "banner_blue", "tunic", "gold"))
        for k in range(5):
            fr.box(b, (x, yf + 0.05, 2.15 - k * 0.13), (0.11, 0.02, 0.11), c)
        x += rng.uniform(0.3, 0.5)
    # papan nama
    fr.box_mm(b, (-1.4, yf - 0.48, 2.45), (1.4, yf - 0.42, 3.0), "banner_blue")
    fr.text(b, "WARUNG", (0, yf - 0.5, 2.72), 0.38, "white")
    # kulkas minuman
    fx, fy = x1 - 0.65, cy - 0.1
    fr.box(b, (fx, fy, z + 0.85), (0.65, 0.6, 1.7), "fridge_red")
    fr.box(b, (fx, fy - 0.31, z + 1.0), (0.5, 0.03, 1.15), "glass")
    for row in range(3):
        for k in range(4):
            fr.cyl(b, (fx - 0.18 + k * 0.12, fy - 0.2, z + 0.55 + row * 0.38), 0.035, 0.22,
                   rng.choice(("galon", "red", "plant", "yellow")), segments=6)
    fr.box(b, (fx, fy - 0.32, z + 1.62), (0.6, 0.03, 0.12), "white")
    col.box(fr.p(fx, fy, 0.85), (0.65, 0.6, 1.7), "grey", rot=fr.r())
    # bale-bale & galon
    fr.box_mm(b, (x0 + 0.2, yf - 1.05, z + 0.42), (x0 + 1.8, yf - 0.55, z + 0.48), "bamboo")
    for lx in (x0 + 0.3, x0 + 1.7):
        for ly in (yf - 0.95, yf - 0.65):
            fr.box(b, (lx, ly, z + 0.21), (0.06, 0.06, 0.42), "bamboo")
    props.collide(fr, (x0 + 1.0, yf - 0.8, z + 0.25), (1.6, 0.5, 0.5))
    for k, (gx, gz) in enumerate(((x1 + 0.05, 0.25), (x1 + 0.05, 0.75))):
        fr.cyl(b, (gx, yb0 - 0.3, z + gz), 0.14, 0.46, "galon", segments=10, rx=90, rz=90)
    return {"door": (0.0, -D / 2 + 0.2)}


# ====================================================================== masjid
def masjid(b, col, fr, W, D, rng):
    """Masjid beratap tumpang dua tingkat + menara. Depan (serambi) = -Y lokal."""
    z = GROUND_Z
    half = min(W, D) / 2 - 1.6
    cy = 1.0
    bx0, bx1, by0, by1 = -half, half, cy - half, cy + half
    # pelataran
    fr.box_mm(b, (-W / 2 + 0.4, -D / 2 + 0.4, 0), (W / 2 - 0.4, by1 + 0.4, z + 0.45), "stone")
    fr.box_mm(b, (-W / 2 + 0.5, -D / 2 + 0.5, z + 0.45), (W / 2 - 0.5, by1 + 0.3, z + 0.5), "floor_a")
    fr.box_mm(b, (-1.2, -D / 2 + 0.0, 0), (1.2, -D / 2 + 0.4, z + 0.22), "stone")  # tangga
    props.collide(fr, (0, (-D / 2 + 0.4 + by1 + 0.4) / 2, (z + 0.5) / 2), (W - 0.8, by1 + D / 2, z + 0.5))
    props.collide(fr, (0, -D / 2 + 0.2, (z + 0.22) / 2), (2.4, 0.4, z + 0.22))
    zf = z + 0.5
    # badan
    fr.box_mm(b, (bx0, by0, zf), (bx1, by1, zf + 0.5), "dome_green")
    fr.box_mm(b, (bx0, by0, zf + 0.5), (bx1, by1, zf + 3.6), "wall_white")
    col.box(fr.p(0, cy, 2.0), (2 * half, 2 * half, 4.0), "grey", rot=fr.r())
    for side in (0, 90, -90, 180):
        sub = fr.sub(0, cy, side)
        n = 3
        for k in range(n):
            x = -half + (k + 0.5) * (2 * half / n)
            if side == 0:
                sub.box(b, (x, -half - 0.03, zf + 1.55), (1.0, 0.08, 2.3), "dome_green")
                sub.box(b, (x, -half - 0.06, zf + 1.5), (0.8, 0.08, 2.15), "wood")
            else:
                sub.box(b, (x, -half - 0.03, zf + 2.0), (0.9, 0.08, 1.6), "dome_green")
                gy = -half - 0.075
                sub.glass(b, [(x - 0.35, gy, zf + 1.3), (x + 0.35, gy, zf + 1.3), (x + 0.35, gy, zf + 2.7),
                              (x - 0.35, gy, zf + 2.7)])
                sub.box(b, (x, gy - 0.02, zf + 2.0), (0.05, 0.04, 1.4), "dome_green")
                sub.box(b, (x, gy - 0.02, zf + 2.25), (0.7, 0.04, 0.05), "dome_green")
            sub.sphere(b, (x, -half - 0.05, zf + 2.9 if side else zf + 2.75), (0.4 if side else 0.5, 0.05, 0.25),
                       "dome_green", segments=10, rings=4)
    # atap tumpang
    zt = zf + 3.6
    pyramid(b, fr, 0, cy, half + 0.7, zt, half * 0.42, zt + 1.7, "dome_green", edge="wall_white")
    fr.box_mm(b, (-half * 0.42, cy - half * 0.42, zt + 1.7), (half * 0.42, cy + half * 0.42, zt + 2.3), "wall_white")
    pyramid(b, fr, 0, cy, half * 0.62, zt + 2.3, 0, zt + 4.0, "dome_green", edge="wall_white")
    fr.sphere(b, (0, cy, zt + 4.1), 0.22, "gold", segments=10, rings=8)
    fr.limb(b, (0, cy, zt + 4.2), (0, cy, zt + 4.9), 0.05, 0.01, "gold", segments=6)
    # serambi
    sy0 = -D / 2 + 0.7
    fr.box_mm(b, (bx0 - 0.3, sy0 - 0.2, zf + 3.0), (bx1 + 0.3, by0, zf + 3.2), "dome_green")
    fr.box_mm(b, (bx0 - 0.3, sy0 - 0.25, zf + 2.75), (bx1 + 0.3, sy0 - 0.15, zf + 3.0), "wall_white")
    fr.text(b, "MASJID AL-IKHLAS", (0, sy0 - 0.27, zf + 2.87), 0.2, "dome_green")
    for k in range(5):
        x = bx0 + k * (bx1 - bx0) / 4
        fr.box(b, (x, sy0, zf + 1.4), (0.25, 0.25, 2.8), "wall_white")
        col.box(fr.p(x, sy0, 1.5), (0.3, 0.3, 3.0), "grey", rot=fr.r())
    # menara
    mx, my = W / 2 - 0.9, -D / 2 + 0.9
    fr.cyl(b, (mx, my, 4.5), 0.55, 9.0, "wall_white", segments=12, radius_top=0.45)
    for hz in (3.0, 6.0):
        fr.cyl(b, (mx, my, hz), 0.56, 0.3, "dome_green", segments=12)
    fr.cyl(b, (mx, my, 7.8), 0.85, 0.15, "dome_green", segments=12)
    fr.cyl(b, (mx, my, 8.2), 0.5, 0.8, "wall_white", segments=12)
    fr.sphere(b, (mx, my, 8.85), (0.55, 0.55, 0.6), "dome_green", segments=12, rings=8)
    fr.limb(b, (mx, my, 9.4), (mx, my, 10.0), 0.05, 0.01, "gold", segments=6)
    col.box(fr.p(mx, my, 2.0), (1.1, 1.1, 4.0), "grey", rot=fr.r())
    # bedug di serambi & tanaman
    fr.cyl(b, (bx1 - 0.5, sy0 + 1.0, zf + 0.9), 0.4, 0.8, "wood", rx=90, segments=12)
    props.collide(fr, (bx1 - 0.5, sy0 + 1.0, zf + 0.9), (0.8, 0.8, 0.8))
    for px in (-W / 2 + 0.9, -2.0, 2.0):
        props.flower_pot(b, fr, px, -D / 2 + 0.8, z + 0.5, rng)
    return {"door": (0.0, -D / 2 - 0.2)}


# ====================================================================== pos ronda
def pos_ronda(b, col, fr, W, D, rng):
    z = GROUND_Z
    x0, x1 = -W / 2 + 0.4, W / 2 - 0.4
    y0, y1 = -D / 2 + 0.3, D / 2 - 0.3
    fr.box_mm(b, (x0, y0, z + 0.45), (x1, y1, z + 0.55), "bamboo")
    for px in (x0 + 0.08, x1 - 0.08):
        for py in (y0 + 0.08, y1 - 0.08):
            fr.box(b, (px, py, 1.25), (0.1, 0.1, 2.5), "bamboo")
    fr.box_mm(b, (x0, y1 - 0.1, z + 0.55), (x1, y1, z + 1.1), "bamboo")  # sandaran belakang
    gable_roof(b, fr, x0 - 0.4, y0 - 0.45, x1 + 0.4, y1 + 0.45, 2.5, 0.8, "zinc", edge="wood", under="bamboo")
    fr.box_mm(b, (-0.7, y0 - 0.5, 2.25), (0.7, y0 - 0.44, 2.55), "white")
    fr.text(b, "POS RONDA", (0, y0 - 0.52, 2.4), 0.17, "black")
    fr.limb(b, (x1 - 0.08, y0 - 0.02, 2.2), (x1 - 0.08, y0 - 0.02, 1.95), 0.01, 0.01, "black", segments=3)
    fr.cyl(b, (x1 - 0.08, y0 - 0.02, 1.7), 0.08, 0.5, "wood", segments=8)  # kentongan
    col.box(fr.p(0, 0, 0.3), (x1 - x0, y1 - y0, 0.6), "grey", rot=fr.r())
    return {"door": (0.0, -D / 2 - 0.3)}


# ====================================================================== gapura
def gapura(b, col, fr, W, D, rng, text="SELAMAT DATANG", subtext="KP. SUKAMAJU"):
    """Gapura merah-putih melintang jalan (jalan sejajar Y lokal, lebar W)."""
    px = W / 2 + 0.45
    H = 4.4
    for x in (-px, px):
        k, zz = 0, 0.0
        while zz < H:
            h = min(0.55, H - zz)
            fr.box(b, (x, 0, zz + h / 2), (0.75, 0.75, h), "red" if k % 2 == 0 else "wall_white")
            zz += h
            k += 1
        pyramid(b, fr, x, 0, 0.45, H, 0, H + 0.8, "red", edge="red", ridges=False)
        col.box(fr.p(x, 0, 1.5), (0.75, 0.75, 3.0), "grey", rot=fr.r())
    fr.box_mm(b, (-px - 0.2, -0.3, H - 0.9), (px + 0.2, 0.3, H - 0.1), "red")
    fr.box_mm(b, (-px - 0.2, -0.32, H - 0.12), (px + 0.2, 0.32, H), "wall_white")
    fr.text(b, text, (0, -0.32, H - 0.5), 0.42, "white")
    fr.text(b, subtext, (0, 0.32, H - 0.5), 0.42, "white", facing=180)
    return {"door": (0.0, -1.5)}


# ====================================================================== lapangan
def lapangan(b, col, fr, W, D, rng):
    """Lapangan bola tanah + gawang bambu di kedua ujung sumbu panjang."""
    long_x = W >= D
    L = (W if long_x else D) / 2 - 0.6
    sub = fr if long_x else fr.sub(0, 0, 90)
    for s in (-1, 1):
        x = s * L
        for y in (-1.3, 1.3):
            sub.limb(b, (x, y, 0.04), (x, y, 1.9), 0.05, 0.05, "wall_white", segments=6)
            props.collide(sub, (x, y, 1.0), (0.12, 0.12, 2.0))
        sub.limb(b, (x, -1.3, 1.9), (x, 1.3, 1.9), 0.05, 0.05, "wall_white", segments=6)
    # garis tengah (kapur)
    zl = GROUND_Z + 0.004  # sedikit di atas tanah (hindari z-fighting)
    sub.box(b, (0, 0, zl), (0.08, (D if long_x else W) - 1.5, 0.008), "road_line")
    sub.cyl(b, (0, 0, zl), 1.6, 0.008, "road_line", segments=20)
    sub.cyl(b, (0, 0, zl + 0.002), 1.5, 0.008, "dirt", segments=20)
    return {"door": (0.0, 0.0)}


BUILDERS = {
    "H": house, "h": house, "R": house, "K": kantor, "W": warung,
    "M": masjid, "P": pos_ronda, "G": gapura, "L": lapangan,
}
