"""Palet warna global.

Semua aset memakai SATU material dengan SATU tekstur `assets/models/palette.png`.
Tiap face diberi UV ke tengah sel warnanya. Keuntungan:
- semua model konsisten secara warna (patokan gaya)
- satu material di Godot -> mudah diganti toon shader, draw call hemat

Menambah warna: isi slot kosong di GRID (jangan geser warna yang sudah dipakai,
karena UV aset lama menunjuk ke posisi sel).
"""
import struct
import zlib
from pathlib import Path

COLS = 8
ROWS = 8
CELL = 32  # px per sel -> tekstur 256x256 (aman untuk mipmap)

# (baris, kolom) -> nama, hex sRGB
GRID = [
    # baris 0 - karakter
    [("skin", "E3A983"), ("skin_shade", "C98C68"), ("hijab", "D96C7E"), ("hijab_dark", "B04F63"),
     ("tunic", "2F8F83"), ("tunic_dark", "21695F"), ("trousers", "2E3550"), ("shoes", "4A3426")],
    # baris 1 - karakter / umum
    [("bag", "8A5A3B"), ("eye", "2A1C17"), ("lip", "B8565A"), ("blush", "E58C8A"),
     ("brow", "3B2A22"), ("white", "F4F1EA"), ("black", "1E1E22"), ("grey", "8C8C8C")],
    # baris 2 - lingkungan: lantai, dinding, kayu
    [("floor_a", "EDE3CF"), ("floor_b", "D8C7A8"), ("wall_paint", "B9DCC9"), ("wall_lower", "6FA79A"),
     ("wall_top", "4B4F54"), ("wood", "9C6B43"), ("wood_dark", "6E4A2F"), ("wood_light", "C79A6B")],
    # baris 3 - lingkungan: kaca, kain, tanaman, logam
    [("glass", "6F93A6"), ("curtain", "C8603E"), ("tikar", "D9BD7A"), ("tikar_stripe", "B5473A"),
     ("plant", "4E9A4A"), ("plant_dark", "356E34"), ("pot", "B8613E"), ("metal", "B7BEC4")],
    # baris 4 - props
    [("galon", "5DA9DD"), ("plastic_white", "E6E8EA"), ("screen", "26323A"), ("red", "D0433A"),
     ("yellow", "E9C24A"), ("gold", "C9A13B"), ("roof", "B5482F"), ("sky", "8FC6E8")],
    # baris 5 - eksterior: jalan, tanah, air
    [("asphalt", "4A4D53"), ("road_line", "EEEDE6"), ("paving", "B5AEA2"), ("dirt", "B58F64"),
     ("grass", "8CBD5C"), ("grass_dark", "6E9F48"), ("water", "4F90A2"), ("sawah_water", "93B38D")],
    # baris 6 - eksterior: dinding rumah, atap, masjid
    [("wall_cream", "F1E3C5"), ("wall_yellow", "F0D07C"), ("wall_blue", "A6CBE0"), ("wall_pink", "EDBAB3"),
     ("wall_white", "F5F3ED"), ("roof_dark", "8A4530"), ("dome_green", "2F8A5A"), ("trunk", "71503A")],
    # baris 7 - eksterior: tanaman, material
    [("padi", "98C653"), ("padi_yellow", "D9C45C"), ("stone", "938F87"), ("bamboo", "CFB570"),
     ("zinc", "A2ABB0"), ("fridge_red", "CC3630"), ("banner_blue", "3563AB"), ("cloth_purple", "8F5CAA")],
]

# PBR per warna: (roughness, metallic). Default (0.85, 0). Diekspor ke palette_pbr.png:
#   R = penanda air (255 = air: riak animasi di shader), G = roughness, B = metallic
PBR = {
    "glass": (0.04, 0.0), "screen": (0.08, 0.0), "water": (0.03, 0.0), "sawah_water": (0.12, 0.0),
    "metal": (0.32, 0.85), "gold": (0.3, 1.0), "zinc": (0.45, 0.6), "black": (0.5, 0.0),
    "galon": (0.2, 0.0), "plastic_white": (0.35, 0.0), "fridge_red": (0.3, 0.0), "red": (0.55, 0.0),
    "dome_green": (0.4, 0.0), "roof": (0.72, 0.0), "roof_dark": (0.72, 0.0),
    "floor_a": (0.6, 0.0), "floor_b": (0.62, 0.0), "road_line": (0.7, 0.0), "asphalt": (0.88, 0.0),
    "skin": (0.6, 0.0), "eye": (0.15, 0.0), "lip": (0.45, 0.0), "shoes": (0.5, 0.0), "bag": (0.55, 0.0),
    "wood": (0.65, 0.0), "wood_dark": (0.6, 0.0), "wood_light": (0.65, 0.0), "pot": (0.8, 0.0),
    "plant": (0.7, 0.0), "plant_dark": (0.7, 0.0), "padi": (0.7, 0.0), "padi_yellow": (0.7, 0.0),
}
WATER = {"water", "sawah_water"}

# Jenis permukaan untuk shader (palette.gdshader): tekstur PBR / pola procedural, di kanal R palette_pbr:
#   R = id * 16. id 15 = air.
MATERIAL = {
    1: ("roof", "roof_dark"),                                               # genteng
    2: ("wall_cream", "wall_yellow", "wall_blue", "wall_pink", "wall_white", "wall_paint",
        "wall_lower"),                                                      # plester + noda
    3: ("wood", "wood_dark", "wood_light"),                                  # papan kayu (tekstur)
    4: ("stone",),                                                          # pasangan batu
    5: ("zinc",),                                                           # seng gelombang
    6: ("paving",),                                                         # paving block
    7: ("dome_green",),                                                     # genteng metal (masjid)
    8: ("asphalt",),                                                        # aspal: agregat, tambalan, retak
    9: ("road_line",),                                                      # marka: cat mengelupas
    10: ("grass", "grass_dark"),                                            # tanah berumput: variasi alami
    11: ("dirt",),                                                          # tanah: kerikil, bercak basah
    12: ("plant", "plant_dark"),                                            # dedaunan: gugus daun, tembus cahaya
    13: ("bamboo",),                                                        # anyaman bambu (gedek)
}
_MAT_ID = {n: i for i, names_ in MATERIAL.items() for n in names_}

_INDEX = {}
for r, row in enumerate(GRID):
    for c, item in enumerate(row):
        if item:
            _INDEX[item[0]] = (r, c, item[1])


def names():
    return list(_INDEX.keys())


def uv(name):
    """UV (u, v) tengah sel. Origin UV Blender di kiri-bawah, baris 0 = atas gambar."""
    if name not in _INDEX:
        raise KeyError(f"warna palet tidak dikenal: {name}")
    r, c, _ = _INDEX[name]
    return ((c + 0.5) / COLS, 1.0 - (r + 0.5) / ROWS)


def rgb(name):
    h = _INDEX[name][2]
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def pbr(name):
    rough, metal = PBR.get(name, (0.85, 0.0))
    mid = 15 if name in WATER else _MAT_ID.get(name, 0)
    return (mid * 16 + (15 if mid == 15 else 0), int(rough * 255), int(metal * 255))


def write_png(path: Path, pixel=None):
    """Tulis palette.png (pure python). pixel(nama) -> (r, g, b); default warna albedo."""
    return write_grid_png(path, GRID, CELL, pixel or rgb)


def write_grid_png(path: Path, grid, cell, pixel):
    """PNG RGB dari grid sel warna (baris 0 = atas). grid[r][c] = (nama, ...) atau None; pixel(nama) -> rgb."""
    w, h = len(grid[0]) * cell, len(grid) * cell
    empty = (255, 0, 255)  # magenta = slot kosong (mudah terlihat jika salah UV)
    rows = []
    for y in range(h):
        r = y // cell
        line = bytearray([0])  # filter type None
        for x in range(w):
            item = grid[r][x // cell]
            line += bytes(pixel(item[0]) if item else empty)
        rows.append(bytes(line))
    raw = b"".join(rows)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(raw, 9))
    png += chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)
    return path
