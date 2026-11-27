"""Peta open world kampung dari file ASCII.

Jalankan:  tools/blender/build.sh map_kampung
Input   :  data/maps/kampung_sukamaju.txt   (40 x 40 sel, legenda di header file)
Output  :  assets/models/world/kampung_sukamaju.glb
           data/maps/kampung_sukamaju.json   (bangunan, pintu, spawn - koordinat Godot)
           assets/blend/world/kampung_sukamaju.blend
           docs/images/models/kampung_*.png

Mengikuti patokan docs/analisa/12-pipeline-aset-3d.md (1 unit = 1 m, palet tunggal, depan = -Y).
"""
import json
import math
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bpy  # noqa: E402
from bemok import ASSETS, MODELS, PREVIEWS, ROOT, buildings, foliage, props, scene  # noqa: E402
from bemok.mesh import MeshBuilder  # noqa: E402
from mathutils import Vector  # noqa: E402

MAP_NAME = "kampung_sukamaju"
MAP_FILE = ROOT / "data" / "maps" / f"{MAP_NAME}.txt"
CELL = 2.0          # meter per sel
SEED = 1945

ROAD = set("=GB")
PATH = set("=GB-_")
PATH_SCORE = {"=": 4, "G": 4, "B": 4, "-": 3, "_": 2}   # jalan utama > gang > setapak
WATER = set("~S")
BUILDING = set(buildings.BUILDERS.keys())

HEIGHT = {"=": 0.0, "G": 0.0, "B": 0.0, "-": 0.03, "_": 0.05, "S": -0.12, "~": -0.55}
DEFAULT_H = buildings.GROUND_Z
EDGE_DEPTH = -1.4

TOP_COLOR = {"=": "asphalt", "G": "asphalt", "B": "asphalt", "-": "paving", "_": "dirt",
             "S": "sawah_water", "~": "water", ".": "grass", "L": "dirt",  # ".": bercak tanah dari shader (id 10), bukan kotak 2 m
             "K": "paving", "W": "paving", "M": "paving", "P": "dirt", "p": "dirt"}

NAMES = ["Euis", "Iis", "Nining", "Yayah", "Cucu", "Neneng", "Popon", "Dede", "Tati", "Entin",
         "Lilis", "Atikah", "Ijah", "Onah", "Kokom", "Eneng", "Titin", "Wati", "Imas", "Enok",
         "Yati", "Odah", "Mimin", "Ela", "Rohaeti", "Nani", "Iyah", "Juju", "Uum", "Siti",
         "Aisyah", "Komariah", "Cicih", "Yeyen", "Lia", "Mumun", "Engkus", "Nunung", "Rina", "Ratna"]


# ------------------------------------------------------------------ grid
def load_map(path):
    rows = [ln.rstrip("\n") for ln in path.read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("#")]
    n = len(rows)
    bad = [i for i, r in enumerate(rows) if len(r) != n]
    if bad:
        raise ValueError(f"peta harus persegi {n}x{n}; baris salah panjang: {bad}")
    return rows


class Grid:
    def __init__(self, rows):
        self.rows = rows
        self.n = len(rows)

    def at(self, r, c):
        if 0 <= r < self.n and 0 <= c < self.n:
            return self.rows[r][c]
        return None

    def bounds(self, r, c):
        x0 = (c - self.n / 2) * CELL
        y1 = (self.n / 2 - r) * CELL
        return x0, y1 - CELL, x0 + CELL, y1

    def center(self, r, c):
        x0, y0, x1, y1 = self.bounds(r, c)
        return (x0 + x1) / 2, (y0 + y1) / 2

    def height(self, r, c):
        ch = self.at(r, c)
        if ch is None:
            return EDGE_DEPTH
        return HEIGHT.get(ch, DEFAULT_H)

    def cells(self):
        for r in range(self.n):
            for c in range(self.n):
                yield r, c, self.rows[r][c]

    def components(self, chars):
        seen, out = set(), []
        for r, c, ch in self.cells():
            if ch in chars and (r, c) not in seen:
                stack, comp = [(r, c)], []
                seen.add((r, c))
                while stack:
                    a, b = stack.pop()
                    comp.append((a, b))
                    for da, db in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        x, y = a + da, b + db
                        if self.at(x, y) == ch and (x, y) not in seen:
                            seen.add((x, y))
                            stack.append((x, y))
                rs = [p[0] for p in comp]
                cs = [p[1] for p in comp]
                r0, c0 = min(rs), min(cs)
                h, w = max(rs) - r0 + 1, max(cs) - c0 + 1
                if h * w != len(comp):
                    raise ValueError(f"bangunan '{ch}' di ({r0},{c0}) bukan persegi panjang")
                out.append((ch, r0, c0, h, w))
        return out


DIRS = {"N": (-1, 0), "S": (1, 0), "E": (0, 1), "W": (0, -1)}
ANGLE = {"S": 0.0, "E": 90.0, "N": 180.0, "W": -90.0}


def side_cells(r0, c0, h, w, side):
    if side == "N":
        return [(r0 - 1, c) for c in range(c0, c0 + w)]
    if side == "S":
        return [(r0 + h, c) for c in range(c0, c0 + w)]
    if side == "W":
        return [(r, c0 - 1) for r in range(r0, r0 + h)]
    return [(r, c0 + w) for r in range(r0, r0 + h)]


def door_side(g, ch, r0, c0, h, w):
    if ch == "M":
        return "E"  # kiblat di barat -> pintu masjid di timur
    bias = {"S": 0.6, "E": 0.4, "W": 0.1, "N": 0.0}
    best, best_score = "S", -1e9
    for side in ("S", "E", "W", "N"):
        score = bias[side]
        for rr, cc in side_cells(r0, c0, h, w, side):
            t = g.at(rr, cc)
            if t is None:
                continue
            if t in PATH:
                score += PATH_SCORE[t]
            elif t in BUILDING:
                score -= 4
            elif t in WATER:
                score -= 2
            else:
                score += 1
        if score > best_score:
            best, best_score = side, score
    return best


def to_godot(v):
    return [round(v.x, 3), round(v.z, 3), round(-v.y, 3)]


# ------------------------------------------------------------------ terrain
BEVEL = 0.09  # lebar bevel maksimum bangunan (m); benda kecil dibatasi 30% sisi terpendeknya


def build_terrain(g, mat, rng):
    b = MeshBuilder()
    for r, c, ch in g.cells():
        x0, y0, x1, y1 = g.bounds(r, c)
        h = g.height(r, c)
        color = TOP_COLOR.get(ch)
        if color is None:
            color = "grass" if rng.random() < 0.78 else "grass_dark"
        b.poly([(x0, y0, h), (x1, y0, h), (x1, y1, h), (x0, y1, h)], [(0, 1, 2, 3)], color)
        for side, (dr, dc) in DIRS.items():
            hn = g.height(r + dr, c + dc)
            if hn >= h - 1e-4:
                continue
            side_col = "stone" if ch in PATH or ch == "B" else "dirt"
            if side == "E":
                v = [(x1, y0, hn), (x1, y1, hn), (x1, y1, h), (x1, y0, h)]
            elif side == "W":
                v = [(x0, y1, hn), (x0, y0, hn), (x0, y0, h), (x0, y1, h)]
            elif side == "N":
                v = [(x1, y1, hn), (x0, y1, hn), (x0, y1, h), (x1, y1, h)]
            else:
                v = [(x0, y0, hn), (x1, y0, hn), (x1, y0, h), (x0, y0, h)]
            b.poly(v, [(0, 1, 2, 3)], side_col)
    return b.to_object("Ground-col", mat)


def build_roads(g, mat, col):
    """Marka, trotoar hitam-putih, pagar jembatan, tiang listrik + kabel."""
    b = MeshBuilder(bevel=0.02)
    is_road = lambda r, c: g.at(r, c) in ROAD  # noqa: E731
    for r, c, ch in g.cells():
        x0, y0, x1, y1 = g.bounds(r, c)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if ch in ("=", "G"):
            # marka tengah (jalan 2 sel)
            if is_road(r, c + 1) and not is_road(r, c - 1) and not is_road(r, c + 2):
                b.box((x1, cy, 0.006), (0.12, 1.0, 0.012), "road_line")
            if is_road(r + 1, c) and not is_road(r - 1, c) and not is_road(r + 2, c):
                b.box((cx, y0, 0.006), (1.0, 0.12, 0.012), "road_line")
            # trotoar / kanstin hitam-putih
            for side, (dr, dc) in DIRS.items():
                if g.at(r + dr, c + dc) in PATH or g.at(r + dr, c + dc) is None:
                    continue
                for k in range(2):
                    color = "black" if (r + c + k) % 2 == 0 else "wall_white"
                    if side in ("E", "W"):
                        x = x1 - 0.09 if side == "E" else x0 + 0.09
                        y = y0 + 0.5 + k
                        b.box((x, y, 0.06), (0.18, 1.0, 0.12), color)
                        col.box((x, y, 0.06), (0.18, 1.0, 0.12), "grey")
                    else:
                        y = y1 - 0.09 if side == "N" else y0 + 0.09
                        x = x0 + 0.5 + k
                        b.box((x, y, 0.06), (1.0, 0.18, 0.12), color)
                        col.box((x, y, 0.06), (1.0, 0.18, 0.12), "grey")
        if ch == "B":
            for side, (dr, dc) in DIRS.items():
                if g.at(r + dr, c + dc) != "~":
                    continue
                if side in ("N", "S"):
                    y = y1 - 0.1 if side == "N" else y0 + 0.1
                    b.box((cx, y, 0.95), (CELL, 0.1, 0.08), "wall_white")
                    col.box((cx, y, 0.5), (CELL, 0.3, 1.0), "grey")
                    b.box((cx, y, 0.55), (CELL, 0.06, 0.06), "red")
                    b.box((cx, y, 0.1), (CELL, 0.3, 0.2), "stone")
                    for k in range(4):
                        b.box((x0 + 0.25 + k * 0.5, y, 0.5), (0.12, 0.12, 0.9), "wall_white")
                else:
                    x = x1 - 0.1 if side == "E" else x0 + 0.1
                    b.box((x, cy, 0.95), (0.1, CELL, 0.08), "wall_white")
    # tiang listrik: sisi timur jalan U-S dan sisi selatan jalan B-T
    lines = {"ns": [], "ew": []}
    for r, c, ch in g.cells():
        x0, y0, x1, y1 = g.bounds(r, c)
        if ch == "=" and g.at(r, c - 1) == "=" and g.at(r, c + 1) not in ROAD and r % 4 == 2:
            lines["ns"].append(props.electric_pole(b, col, x1 - 0.35, (y0 + y1) / 2))
        if ch == "=" and g.at(r - 1, c) == "=" and g.at(r + 1, c) not in ROAD and c % 4 == 1:
            lines["ew"].append(props.electric_pole(b, col, (x0 + x1) / 2, y0 + 0.35))
    for line in lines.values():
        for a, c in zip(line, line[1:]):
            for i in range(2):
                props.wire(b, a[i], c[i], sag=0.5)
    return b.to_object("Jalan", mat)


def build_sawah_river(g, mat, rng):
    b = MeshBuilder()
    for r, c, ch in g.cells():
        x0, y0, x1, y1 = g.bounds(r, c)
        if ch == "S":
            h = g.height(r, c)
            plot = random.Random(hash((r // 4, c // 3, SEED)))
            kind = plot.choice(("padi", "padi", "padi_yellow", "muda"))
            for i in range(3):
                for j in range(3):
                    px = x0 + (i + 0.5) * CELL / 3 + rng.uniform(-0.06, 0.06)
                    py = y0 + (j + 0.5) * CELL / 3 + rng.uniform(-0.06, 0.06)
                    tall = 0.22 if kind == "muda" else rng.uniform(0.42, 0.55)
                    color = "padi" if kind == "muda" else kind
                    b.cylinder((px, py, h + tall / 2), 0.11, tall, color, segments=4, radius_top=0.03)
            # pematang di batas petak
            if c % 3 == 1 and g.at(r, c - 1) == "S":
                b.box((x0, (y0 + y1) / 2, h + 0.08), (0.35, CELL, 0.16), "dirt")
            if r % 4 == 0 and g.at(r - 1, c) == "S":
                b.box(((x0 + x1) / 2, y1, h + 0.08), (CELL, 0.35, 0.16), "dirt")
        elif ch == "~":
            for side, (dr, dc) in DIRS.items():
                if g.at(r + dr, c + dc) not in ("~", "B") and rng.random() < 0.6:
                    x = x1 - 0.2 if side == "E" else (x0 + 0.2 if side == "W" else rng.uniform(x0, x1))
                    y = y1 - 0.2 if side == "N" else (y0 + 0.2 if side == "S" else rng.uniform(y0, y1))
                    b.sphere((x, y, g.height(r, c) + 0.05), (0.3, 0.25, 0.18), "grey", segments=10,
                             rings=6)
    # orang-orangan sawah
    sawah = [(r, c) for r, c, ch in g.cells() if ch == "S"]
    for r, c in rng.sample(sawah, min(3, len(sawah))):
        x, y = g.center(r, c)
        h = g.height(r, c)
        b.limb((x, y, h), (x, y, h + 1.5), 0.04, 0.04, "bamboo", segments=8)
        b.limb((x - 0.6, y, h + 1.15), (x + 0.6, y, h + 1.15), 0.03, 0.03, "bamboo", segments=8)
        b.box((x, y, h + 1.05), (0.45, 0.2, 0.45), rng.choice(("cloth_purple", "red", "banner_blue")))
        b.sphere((x, y, h + 1.45), 0.14, "white", segments=10, rings=8)
        b.cylinder((x, y, h + 1.6), 0.32, 0.15, "bamboo", segments=8, radius_top=0.02)
    return b.to_object("Sawah_Sungai", mat)


def build_nature(g, veg, col, rng):
    """Pohon, kelapa, pisang, semak ke VegBuilder `veg` (objek "Alam" dibuat setelah bangunan menambah
    semak & tanaman pot). Collision = batang saja."""
    z = buildings.GROUND_Z
    for r, c, ch in g.cells():
        x, y = g.center(r, c)
        jx, jy = x + rng.uniform(-0.3, 0.3), y + rng.uniform(-0.3, 0.3)
        if ch == "T":
            foliage.broadleaf_tree(veg, jx, jy, z, rng)
        elif ch == "Y":
            foliage.coconut_palm(veg, jx, jy, z, rng)
        elif ch == "b":
            foliage.banana(veg, jx, jy, z, rng)
        elif ch == "o":
            foliage.bush(veg, jx, jy, z, rng)
        elif ch == "," and rng.random() < 0.07:
            foliage.bush(veg, jx, jy, z, rng, scale=0.7)
        if ch in "TYb":
            col.box((jx, jy, z + 1.0), (0.4, 0.4, 2.0), "grey")
    frng = random.Random(SEED + 31)  # rng sendiri: undian rng peta (pohon, rumah) tidak bergeser
    for r, c, ch in g.cells():
        if ch == "," and frng.random() < 0.06:
            x, y = g.center(r, c)
            foliage.flower_patch(veg, x + frng.uniform(-0.5, 0.5), y + frng.uniform(-0.5, 0.5), z, frng)


def build_bounds_collision(g, col):
    """Dinding tak terlihat: tepi peta, sungai, sawah."""
    half = g.n * CELL / 2
    for x, y, sx, sy in ((0, half, 2 * half, 0.4), (0, -half, 2 * half, 0.4),
                         (half, 0, 0.4, 2 * half), (-half, 0, 0.4, 2 * half)):
        col.box((x, y, 1.0), (sx, sy, 3.0), "grey")
    for r, c, ch in g.cells():
        if ch in WATER:
            continue
        x0, y0, x1, y1 = g.bounds(r, c)
        for side, (dr, dc) in DIRS.items():
            if g.at(r + dr, c + dc) not in WATER:
                continue
            if side in ("E", "W"):
                col.box((x1 if side == "E" else x0, (y0 + y1) / 2, 0.6), (0.2, CELL, 1.6), "grey")
            else:
                col.box(((x0 + x1) / 2, y1 if side == "N" else y0, 0.6), (CELL, 0.2, 1.6), "grey")


# ------------------------------------------------------------------ bangunan
def build_buildings(g, mat, col):
    objs, layout = [], []
    names = iter(NAMES)
    count = {}
    for idx, (ch, r0, c0, h, w) in enumerate(g.components(BUILDING)):
        rng = random.Random(SEED * 31 + idx)
        x0, _, _, y1 = g.bounds(r0, c0)
        cx, cy = x0 + w * CELL / 2, y1 - h * CELL / 2
        if ch == "G":
            side = "S" if w >= h else "E"
        elif ch == "L":
            side = "S"
        else:
            side = door_side(g, ch, r0, c0, h, w)
        angle = ANGLE[side]
        W, D = (w * CELL, h * CELL) if side in ("S", "N") else (h * CELL, w * CELL)
        fr = props.Frame(cx, cy, angle)
        b = MeshBuilder(bevel=BEVEL, bevel_segments=3)
        fn = buildings.BUILDERS[ch]
        kind = {"H": "rumah", "h": "rumah", "R": "rumah_ketua", "K": "kantor", "W": "warung",
                "M": "masjid", "P": "pos_ronda", "G": "gapura", "L": "lapangan"}[ch]
        count[kind] = count.get(kind, 0) + 1
        obj_name = {"rumah": f"Rumah_{count[kind]:02d}", "rumah_ketua": "RumahKetua", "kantor": "Kantor",
                    "warung": "Warung", "masjid": "Masjid", "pos_ronda": "PosRonda", "gapura": "Gapura",
                    "lapangan": "Lapangan"}[kind]
        if ch == "R":
            info = fn(b, col, fr, W, D, rng, wall="wall_paint", roof="roof", roof_type="hip",
                      fence=True, ketua=True, owner=obj_name)
        elif kind == "rumah":
            info = fn(b, col, fr, W, D, rng, owner=obj_name)
        else:
            info = fn(b, col, fr, W, D, rng)
        if kind == "rumah":
            label = f"Rumah Bu {next(names)}"
        elif kind == "rumah_ketua":
            label = "Rumah Bu Haji Imas (Ketua Kelompok)"
        else:
            label = {"kantor": "Kantor Bank Emok", "warung": "Warung Bu Enok", "masjid": "Masjid Al-Ikhlas",
                     "pos_ronda": "Pos Ronda RT 03", "gapura": "Gapura Kp. Sukamaju",
                     "lapangan": "Lapangan Bola"}[kind]
        objs.append(b.to_object(obj_name, mat, origin=(cx, cy, 0)))

        dx, dy = info["door"]
        door = fr.p(dx, dy, buildings.GROUND_Z)
        inward = fr.p(dx, dy + 1.0) - fr.p(dx, dy)
        entry = {
            "id": obj_name, "type": kind, "name": label,
            "rect": [r0, c0, h, w], "door_side": side,
            "door": to_godot(door),
            "facing_yaw": round(math.atan2(inward.x, -inward.y), 4),
        }
        if kind == "rumah_ketua":
            entry["interior"] = "res://scenes/interiors/RuangTamu.tscn"
        if "wall" in info:
            entry["wall_color"] = info["wall"]
        layout.append(entry)
    return objs, layout


# ------------------------------------------------------------------ parkir mobil
LEFT_TRAFFIC = {"N": 180.0, "S": 0.0, "E": 90.0, "W": -90.0}  # sisi jalan -> arah hadap (lajur kiri)


def build_parking(g, rng):
    """Mobil di lahan parkir (sel 'p', tanah tanpa rumput). Lahan lebar (dua sisi >= 6 m): parkir tegak lurus,
    moncong ke jalan. Lahan memanjang: parkir sejajar di bahu jalan, menghadap arah lalu lintas lajur kiri."""
    from bemok import motor_spec
    count = 0
    for _, r0, c0, h, w in g.components({"p"}):
        x0, _, _, y1 = g.bounds(r0, c0)
        W, D = w * CELL, h * CELL
        cx, cy = x0 + W / 2, y1 - D / 2
        side = max(DIRS, key=lambda sd: sum(g.at(rr, cc) in ROAD for rr, cc in side_cells(r0, c0, h, w, sd)))
        along_x = side in ("N", "S")             # jalan memanjang di sumbu x
        span = W if along_x else D               # panjang lahan sepanjang jalan
        depth = D if along_x else W
        if span >= 6 and depth >= 6:             # tegak lurus: moncong menghadap jalan
            n = int(span // 2.6)
            face = {"N": 90.0, "S": -90.0, "E": 0.0, "W": 180.0}[side]
            for i in range(n):
                t = -span / 2 + (i + 0.5) * span / n
                x, y = (cx + t, cy) if along_x else (cx, cy + t)
                props.parked_car(x + rng.uniform(-0.1, 0.1), y + rng.uniform(-0.1, 0.1),
                                 face + rng.uniform(-3, 3) + (180.0 if rng.random() < 0.3 else 0.0), rng,
                                 owner=f"Parkir_{r0}_{c0}")
                count += 1
        else:                                    # sejajar jalan
            n = max(1, int(span // 5.6))
            spec_len = motor_spec.CARS["mpv"]["length"]
            for i in range(n):
                t = -span / 2 + (i + 0.5) * span / n + rng.uniform(-0.3, 0.3)
                off = (depth / 2 - 1.0)          # merapat ke tepi jalan
                if along_x:
                    x, y = cx + t, cy + (off if side == "N" else -off)
                else:
                    x, y = cx + (off if side == "E" else -off), cy + t
                if abs(t) + spec_len / 2 > span / 2 + 0.2:
                    continue
                props.parked_car(x, y, LEFT_TRAFFIC[side] + rng.uniform(-2, 2), rng, owner=f"Parkir_{r0}_{c0}")
                count += 1
    return count


# ------------------------------------------------------------------ latar
BACKDROP_R = 224     # setengah lebar latar (m); kamera orang ketiga far = 400 m
ROAD_X = (0.0, 4.0)  # jalan utama keluar peta di utara & selatan
RIVER_X = (22.0, 26.0)


def _smooth(e0, e1, x):
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3 - 2 * t)


def backdrop_height(x, y, half):
    """Bukit di luar peta: rata di tepi peta, naik bergelombang ke kejauhan. Koridor jalan & sungai tetap rendah."""
    d = math.hypot(max(abs(x) - half, 0.0), max(abs(y) - half, 0.0))
    n = (math.sin(x * 0.031 + 1.3) * math.cos(y * 0.027 + 0.4) + 0.6 * math.sin(x * 0.071 + y * 0.05 + 2.1)
         + 0.3 * math.sin(-x * 0.13 + y * 0.11))
    rise = _smooth(4.0, 80.0, d) * max(2.0, 11.0 + 6.0 * n)
    if abs(y) > half:
        rise *= min(_smooth(5.0, 22.0, abs(x - 2.0)), _smooth(4.0, 18.0, abs(x - 24.0)))
    return 0.06 + rise


def build_backdrop(g, mat, rng):
    """Latar visual (tanpa collision): bukit, jalan & sungai yang berlanjut, hutan, pegunungan jauh."""
    half = g.n * CELL / 2
    b = MeshBuilder()
    xs = sorted(set(range(-BACKDROP_R, BACKDROP_R + 1, 8)) | {ROAD_X[0], ROAD_X[1], RIVER_X[0], RIVER_X[1]})
    ys = list(range(-BACKDROP_R, BACKDROP_R + 1, 8))
    groups = {}
    for x0, x1 in zip(xs, xs[1:]):
        for y0, y1 in zip(ys, ys[1:]):
            if x0 >= -half and x1 <= half and y0 >= -half and y1 <= half:
                continue
            arm = y0 >= half or y1 <= -half
            if arm and x0 >= ROAD_X[0] and x1 <= ROAD_X[1]:
                kind, z = "asphalt", 0.0
            elif arm and x0 >= RIVER_X[0] and x1 <= RIVER_X[1]:
                kind, z = "water", -0.55
            else:
                kind, z = "grass", None
            quad = [(x, y, z if z is not None else backdrop_height(x, y, half))
                    for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
            groups.setdefault(kind, []).append(quad)
    for kind, quads in groups.items():
        verts, faces = [], []
        for q in quads:
            faces.append(tuple(range(len(verts), len(verts) + 4)))
            verts += q
        b.poly(verts, faces, kind, smooth=True)
    # tebing sungai & marka jalan yang berlanjut
    for sy in (1, -1):
        for y0 in range(int(half), BACKDROP_R, 8):
            ya, yb = sy * y0, sy * (y0 + 8)
            for x, flip in ((RIVER_X[0], False), (RIVER_X[1], True)):
                v = [(x, ya, -0.55), (x, yb, -0.55), (x, yb, 0.06), (x, ya, 0.06)]
                face = (0, 1, 2, 3) if flip == (sy < 0) else (3, 2, 1, 0)
                b.poly(v, [face], "stone")
            for k in range(2):
                yc = sy * (y0 + 1.0 + k * 4.0)
                b.box((2.0, yc, 0.006), (0.12, 2.0, 0.012), "road_line")

    def free(x, y):
        if abs(x) < half + 2 and abs(y) < half + 2:
            return False
        if abs(y) > half and (abs(x - 2.0) < 9 or abs(x - 24.0) < 7):
            return False
        return True

    trees = foliage.VegBuilder()
    placed = 0
    while placed < 320:
        x, y = rng.uniform(-200, 200), rng.uniform(-200, 200)
        d = math.hypot(max(abs(x) - half, 0.0), max(abs(y) - half, 0.0))
        if not free(x, y) or rng.random() > 1.2 - d / 140:
            continue
        z = backdrop_height(x, y, half) - 0.1
        if d < 22 and rng.random() < 0.15:
            foliage.coconut_palm(trees, x, y, z, rng, lod=1)
        else:
            foliage.broadleaf_tree(trees, x, y, z, rng, scale=rng.uniform(1.2, 1.8), lod=1)
        placed += 1
    # pegunungan jauh (kabut aerial perspective membuatnya kebiruan)
    for i in range(9):
        a = 2 * math.pi * i / 9 + rng.uniform(-0.2, 0.2)
        rad = rng.uniform(320, 370)
        r = rng.uniform(90, 150)
        props.blob(b, (math.cos(a) * rad, math.sin(a) * rad, -10), (r, r * 0.8, rng.uniform(55, 100)),
                   "plant_dark", rng, segments=20, rings=10, lumps=0.15)
    return b.to_object("Latar", mat), trees.to_object("Latar_Pohon")


# ------------------------------------------------------------------ main
def main():
    scene.reset()
    mat = scene.palette_material()
    rng = random.Random(SEED)
    g = Grid(load_map(MAP_FILE))

    col = MeshBuilder()
    props.COL = col  # props (motor, kursi, pot, ...) otomatis menambah collision
    props.MOTORS = []  # motor parkir: dipasang Godot dari layout JSON (assets/models/vehicles)
    props.CARS = []    # mobil parkir (lahan 'p')
    veg = foliage.VegBuilder()
    props.VEG = veg  # semak & tanaman pot di bangunan memakai daun foto
    terrain = build_terrain(g, mat, rng)
    roads = build_roads(g, mat, col)
    sawah = build_sawah_river(g, mat, rng)
    build_nature(g, veg, col, rng)
    bld_objs, layout = build_buildings(g, mat, col)
    build_parking(g, random.Random(SEED + 59))
    nature = veg.to_object("Alam")
    build_bounds_collision(g, col)
    collision = col.to_object("Collision-colonly", mat)
    backdrop, backdrop_trees = build_backdrop(g, mat, random.Random(SEED + 7))

    objs = [terrain, roads, sawah, nature, *bld_objs, backdrop, backdrop_trees, collision]
    total = sum(len(o.data.vertices) for o in objs)
    print(f"[kampung] {len(objs)} objek, {total} vertex, {len(layout)} bangunan, {len(props.MOTORS)} motor, "
          f"{len(props.CARS)} mobil")

    scene.export_glb(objs, MODELS / "world" / f"{MAP_NAME}.glb")
    scene.save_blend(ASSETS / "blend" / "world" / f"{MAP_NAME}.blend")

    kantor = next(e for e in layout if e["type"] == "kantor")
    data = {
        "name": "Kampung Sukamaju",
        "source": f"res://data/maps/{MAP_NAME}.txt",
        "grid": g.n, "cell_size": CELL, "size_m": g.n * CELL,
        "spawn": {"position": kantor["door"], "yaw": round(kantor["facing_yaw"] + math.pi, 4)},
        "buildings": layout,
        "motors": props.MOTORS,
        "cars": props.CARS,
    }
    out = ROOT / "data" / "maps" / f"{MAP_NAME}.json"
    out.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"[kampung] layout {out}")

    # preview
    collision.hide_render = True
    img = PREVIEWS / "models"
    scene.iso_camera((0, -2, 0), 120)
    scene.render_preview(img / "kampung_overview.png", (1800, 1100))
    cam = scene.iso_camera((-4, -3, 0), 36, name="CamPusat")
    bpy.context.scene.camera = cam
    woman = MODELS / "characters" / "woman.glb"
    if woman.exists():
        bpy.ops.import_scene.gltf(filepath=str(woman))
        arm = next(o for o in bpy.context.selected_objects if o.type == "ARMATURE")
        w = next(e for e in layout if e["type"] == "warung")
        p = w["door"]
        arm.location = (p[0], -p[2], 0)
        arm.rotation_euler = (0, 0, math.radians(90))
    scene.render_preview(img / "kampung_pusat.png", (1600, 1000))
    cam = scene.iso_camera((-13, 12, 0), 34, name="CamPermukiman")
    bpy.context.scene.camera = cam
    scene.render_preview(img / "kampung_permukiman.png", (1600, 1000))


if __name__ == "__main__":
    main()
