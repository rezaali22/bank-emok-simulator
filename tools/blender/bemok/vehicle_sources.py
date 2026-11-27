"""Konfigurasi kendaraan dari model sumber CC BY 4.0 (dibangun oleh bemok/vehicle_import.py).

Tiap entri:
    kind      "motor" (Bodi + Kemudi) / "mobil" (Bodi)
    path      glTF sumber (assets/source/..., tidak di git)
    credit    judul, pembuat, tautan, lisensi -> CREDITS.md
    forward   sumbu depan model sumber
    scale     ("tires", obj_depan, obj_belakang, R_depan, R_belakang) / ("length", panjang_m)
    drop      objek sumber yang dibuang (emblem, tulisan, kabin, bagian modifikasi)
    classify  fn(face_data) -> warna atlas per face ("cat" = cat bodi, "-" = buang)
    islands   [(warna_isi, luas_maks_m2, warna_yang_diganti, panjang_maks_m)] pulau warna kecil -> warna_isi
    steer_*   bagian yang ikut berbelok (motor), rake & offset sumbu kemudi, front_axle bila tidak dari ban
    extra     fn(MeshBuilder, info): bagian tambahan buatan sendiri (mis. knalpot standar)
    budget    (segitiga Bodi, segitiga Kemudi)
Perubahan detail dari aslinya dicatat di `changes` (juga untuk kredit CC BY: "telah diubah").
"""
import math

import numpy as np

from . import motor
from .motor import PAINT, lathe, loft, tube
from .vehicle_import import DROP, by_material


def _credit(title, author, url, author_url):
    return dict(title=title, author=author, url=url, author_url=author_url, license="CC BY 4.0",
                license_url="https://creativecommons.org/licenses/by/4.0/")


# ================================================================ motor matik sporty (Vario 150 generasi 2018)
VARIO_COLORS = {
    "1bodiputi.003": PAINT,
    # aksen modifikasi (kaliper merah, baut ungu, titanium) -> warna standar
    "1bodiputi.001": "alu_gelap", "1bodiputi.002": "alu_gelap", "titan.001": "besi", "1silv.001": "besi",
    "1silv.010": "besi", "1silv.012": "alu_gelap", "1itemdff.003": "besi", "1itemrf.012": "besi",
    "1itemrf": "plastik", "1itemrf.001": "plastik", "1itemrf.002": "plastik", "1itemrf.005": "plastik",
    "1itemrf.007": "plastik", "1itemrf.008": "plastik", "1itemrf.013": "plastik", "1itemrf.016": "plastik",
    "1itemrf.004": "jok", "bodi": "ban",
    "1itemrf.003": "alu", "1silv": "alu", "1silv.003": "alu", "1silv.006": "alu", "1silv.008": "alu",
    "1silv.009": "alu", "1silv.011": "cakram", "item_reff": "alu", "ruji": "alu", "ruji.001": "alu",
    "ruji.002": "alu", "ruji.003": "alu", "chrome": "krom",
    "Material.001": "lampu", "replektor.001": "lampu", "mika_depan": "kaca", "lazy_2.002": "kaca",
    "mika.002": "merah", "running": "merah", "merah.004": "merah", "sen_oren": "sein",
}


def vario_stock(mb, info):
    """Mesin, CVT & knalpot standar (sumbernya memakai mesin & knalpot balap): bak CVT kiri, blok mesin, tutup
    radiator kanan, knalpot kanan berpelindung panas hitam."""
    xr, zr = info["rear_axle"][0], info["rear_axle"][2]
    # bak CVT kiri: dari depan mesin sampai menutup as roda belakang
    loft(mb, [(0.03, 0.20, 0.31, 0.03, 3, 3, 0, 0.09), (-0.04, 0.16, 0.36, 0.05, 3, 3, 0, 0.11),
              (-0.28, 0.15, 0.37, 0.056, 3, 3, 0, 0.125), (xr + 0.14, zr - 0.10, zr + 0.10, 0.056, 3, 3, 0, 0.13),
              (xr, zr - 0.09, zr + 0.08, 0.05, 3, 3, 0, 0.13), (xr - 0.07, zr - 0.05, zr + 0.04, 0.02, 3, 3, 0, 0.12)],
         "plastik", seg=24, samples=4)
    # saringan udara di atas CVT
    loft(mb, [(-0.10, 0.36, 0.42, 0.04, 3, 3, 0, 0.12), (-0.30, 0.36, 0.47, 0.055, 3, 3, 0, 0.125),
              (-0.50, 0.35, 0.45, 0.05, 3, 3, 0, 0.125), (-0.56, 0.37, 0.41, 0.03, 3, 3, 0, 0.12)], "plastik",
         seg=20, samples=3)
    # blok mesin + tutup radiator kanan
    loft(mb, [(0.10, 0.17, 0.31, 0.07, 3), (-0.02, 0.13, 0.36, 0.1, 3), (-0.24, 0.14, 0.37, 0.1, 3),
              (-0.32, 0.19, 0.33, 0.06, 3)], "alu_gelap", seg=20, samples=3)
    loft(mb, [(0.02, 0.22, 0.40, 0.025, 3, 3, 0, -0.12), (-0.06, 0.20, 0.44, 0.04, 3, 3, 0, -0.13),
              (-0.22, 0.20, 0.42, 0.04, 3, 3, 0, -0.13), (-0.27, 0.23, 0.38, 0.02, 3, 3, 0, -0.12)], "plastik",
         seg=20, samples=3)
    # knalpot: leher di bawah mesin, tabung naik ke belakang (kanan), pelindung panas hitam, ujung perak
    m0 = (-0.30, -0.165, 0.24)
    md = (-math.cos(math.radians(17)), -0.02, math.sin(math.radians(17)))
    tube(mb, [(0.10, -0.03, 0.17), (0.0, -0.07, 0.12), (-0.20, -0.14, 0.15), m0], 0.019, "knalpot", seg=8, fil=0.08)
    lathe(mb, m0, md, [(0.02, 0.0), (0.052, 0.03), (0.06, 0.1), (0.06, 0.44), (0.05, 0.5), (0.02, 0.5)], "besi",
          seg=18, closed=True)
    end = [m0[i] + md[i] * 0.495 for i in range(3)]
    lathe(mb, end, md, [(0.018, 0), (0.026, 0), (0.026, 0.035), (0.018, 0.035)], "alu", seg=14, closed=True)
    loft(mb, [(-0.30, 0.20, 0.33, 0.012, 4, 4, 0, -0.226), (-0.42, 0.22, 0.38, 0.022, 4, 4, 0, -0.232),
              (-0.62, 0.27, 0.45, 0.024, 4, 4, 0, -0.232), (-0.76, 0.31, 0.47, 0.012, 4, 4, 0, -0.226)], "plastik",
         seg=16, samples=3)


def vario_mirrors(mb, info):
    """Spion standar di stang (sumbernya tanpa spion), ikut berbelok bersama kemudi."""
    for s in (1, -1):
        motor.mirror(mb, (0.30, s * 0.2, 1.02), s, h=0.17, out=0.1, back=-0.04, head=(0.03, 0.075, 0.045))


MATIC_SPORTY = dict(
    kind="motor", path="assets/source/motor/vario150/scene.gltf", forward="+Y",
    credit=_credit("Honda Vario 150 0", "seenkonkgrng",
                   "https://sketchfab.com/3d-models/honda-vario-150-0-7092ec8980ff4190845fd441918d89f5",
                   "https://sketchfab.com/idnafaakn"),
    changes="tanpa merek; mesin, CVT & knalpot balap diganti standar; aksen ungu & kaliper merah jadi standar; "
            "velg hitam; spion ditambahkan; poligon dikurangi; warna cat dari game",
    scale=("tires", "Object_18", "Object_16", 0.25, 0.258),
    drop=["Object_159", "Object_124", "Object_125", "Object_25", "Object_57", "Object_5", "Object_6", "Object_9",
          "Object_20", "Object_21", "Object_23", "Object_8", "Object_129", "Object_130", "Object_131", "Object_132",
          "Object_27", "Object_28", "Object_29", "Object_38", "Object_40", "Object_31", "Object_33", "Object_42",
          "Object_82", "Object_98", "Object_99", "Object_63", "Object_64", "Object_65", "Object_66", "Object_147"],
    steer_objects=["Object_18", "Object_152", "Object_153", "Object_154", "Object_46", "Object_47", "Object_48",
                   "Object_52", "Object_53", "Object_54", "Object_55", "Object_11", "Object_12", "Object_13",
                   "Object_14", "Object_72", "Object_103", "Object_104", "Object_105", "Object_106", "Object_134",
                   "Object_135", "Object_136", "Object_137", "Object_138", "Object_139", "Object_149", "Object_150",
                   "Object_50"],
    rake=27.0, offset=0.03,
    classify=by_material(VARIO_COLORS, objects={"Object_152": "velg", "Object_153": "velg", "Object_156": "velg",
                                                 "Object_157": "velg"}),
    extra=vario_stock, extra_steer=vario_mirrors,
    budget=(22000, 8000),
)


# ================================================================ skuter klasik (Vespa 150, bodi baja 1960-an)
def vespa_classify(F):
    """Warna dari tekstur (difus + peta kilap): merah = cat, krem = jok, putih susu = ban whitewall, gelap berkilap
    = krom."""
    rgb = F["rgb"]
    spec = F["aux"]["gloss"][:, :3].mean(1)
    mx, mn = rgb.max(1), rgb.min(1)
    sat = (mx - mn) / np.maximum(mx, 1e-3)
    r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
    out = np.full(F["n"], "plastik", dtype=object)
    out[(spec > 0.45) & (mx < 0.35)] = "krom"
    out[(spec > 0.45) & (mx >= 0.35) & (sat < 0.25)] = "alu"
    out[(r > 0.28) & (sat > 0.5) & (r > g * 1.8)] = PAINT
    out[(sat > 0.12) & (sat < 0.5) & (mx > 0.45) & (r > b)] = "jok"       # jok krem -> hitam (detail diubah)
    out[(sat < 0.18) & (mx > 0.65) & (spec <= 0.45)] = "ban"              # ban putih -> ban hitam biasa
    mat = F["mat"]
    out[mat == "lambert5SG"] = "merah"
    out[(mat == "lambert3SG") | (mat == "lambert4SG")] = "kaca"
    return out


def vespa_steer(mn, mx, cnt, info):
    ctr = (mn + mx) / 2
    head = (mn[:, 2] > 0.80) & (ctr[:, 0] > 0.10)          # kepala setang: lampu, spidometer, stang
    front = (ctr[:, 0] > 0.40) & (mx[:, 2] < 0.62)          # roda depan, spakbor, lengan ayun
    return head | front


SKUTER_KLASIK = dict(
    kind="motor", path="assets/source/motor/vespa150/scene.gltf", forward="-Y",
    credit=_credit("Vespa 150 highpoly", "Alex_Z", "https://sketchfab.com/3d-models/vespa-150-highpoly-7ca014ea716c4439bbc504ecdcd33629",
                   "https://sketchfab.com/Alex_Z"),
    changes="tanpa merek & tulisan; jok hitam (asli krem); ban hitam biasa (asli whitewall); poligon dikurangi; "
            "warna cat dari game",
    scale=("length", 1.77),
    aux={"gloss": "lambert2SG_specularGlossiness.png"},
    classify=vespa_classify,
    islands=[(PAINT, 0.008, ("plastik", "krom", "alu", "jok", "ban"), 0.16)],
    weld=4e-4,
    steer_parts=vespa_steer, front_axle=(0.615, 0.0, 0.205), rake=24.0, offset=-0.05,
    budget=(22000, 8000),
)


# ================================================================ mobil: MPV 7 penumpang (Kijang Innova 2013)
INNOVA_COLORS = {
    "pAINT": PAINT, "Ban.007": "ban", "BLACK": "plastik", "Plastic": "plastik", "Plastic.001": "plastik",
    "pillarwrap": "plastik", "Material.002": "plastik", "Material.008": "plastik", "unknown": "plastik",
    "material": "plastik", "windows2": "kaca", "Windows": "kaca", "Windshield": "kaca",
    "SILVERRIM.002": "krom", "SILVERRIM.004": "alu", "SILVERRIM.007": "alu", "SILVERRIM.008": "alu",
    "SILVERRIM.010": "alu", "SILVERRIM.011": "alu", "crome": "krom", "crome.001": "alu_gelap",
    "caliper": "alu_gelap", "radiator": "besi", "whiteplate": "gloss",
    "innerside_lamp": "lampu", "LAMPU": "lampu", "light_inside": "merah", "mica_lampu": "merah", "reflector": "merah",
    # kabin (tak terlihat di balik kaca gelap), cakram rem tersembunyi, tutup lampu bening, tulisan pelat: dibuang
    "INTERIOR": DROP, "INTERIOR.002": DROP, "INTERIOR.003": DROP, "INTERIOR.004": DROP, "STEERPLAST": DROP,
    "dash_primary": DROP, "dash_secondary": DROP, "Cube.023__0": DROP, "Material.023": DROP, "Material.007": DROP,
    "disc": DROP, "mica_lampu_depan": DROP, "LAMPU.001": DROP, "Material.005": DROP, "outline": DROP,
}


def innova_classify(F):
    out = by_material(INNOVA_COLORS)(F)
    name = F["obj"].lower()
    lamp = F["mat"] == "LAMPU"                  # lensa lampu belakang: warnanya dari nama bagian
    if "turn" in name:
        out[lamp] = "sein"
    elif "brake" in name or "reflek" in name or "reflector" in name or name.startswith("paint.008"):
        out[lamp] = "merah"
    if "trunklid chrome" in name or name.startswith("chrome.001"):
        out[out != DROP] = "plastik"          # garnis krom pintu belakang -> hitam (detail diubah)
    return out


MOBIL_MPV = dict(
    kind="mobil", path="assets/source/mobil/innova2013/scene.gltf", forward="+Y",
    credit=_credit("2013 - 2015 Toyota Kijang Innova 2.5 V [KUN40R]", "boiledfish.vvti",
                   "https://sketchfab.com/3d-models/2013-2015-toyota-kijang-innova-25-v-kun40r-43a8142b29d542de817e9f64f5ec1846",
                   "https://sketchfab.com/iwak.rebus"),
    changes="tanpa merek & emblem (gril & pintu belakang); garnis krom pintu belakang jadi hitam; kaliper standar; "
            "kabin & cakram dibuang; "
            "pelat polos; poligon dikurangi; warna cat dari game",
    scale=("length", 4.585),
    drop=["v badge", "v badge inside", "sensor parkir", "Cube.043", "paint.002"],  # emblem gril: cincin + alas
    classify=innova_classify,
    budget=(30000, 0),
)


# ================================================================ motor sport naked 250 cc (Kawasaki Z250)
# Model sumber tanpa warna (satu material abu-abu); tiap objek kira-kira satu bahan asli. Warna per objek,
# dipilah lagi menurut posisi (koordinat setelah dinormalisasi: depan +X, tanah z 0, panjang 2.015 m).
Z250_OBJECTS = {
    "Object_38": "ban", "Object_34": "jok|ban", "Object_35": "velg", "Object_36": "velg", "Object_33": "velg",
    "Object_6": "cakram", "Object_37": "cakram", "Object_17": "alu_gelap", "Object_13": "alu_gelap",
    "Object_16": "alu_gelap", "Object_20": "alu_gelap", "Object_10": "alu_gelap",
    "Object_21": "besi", "Object_45": "besi", "Object_44": "besi", "Object_43": "besi", "Object_12": "besi",
    "Object_42": "besi", "Object_41": "besi", "Object_14": "besi", "Object_25": "besi", "Object_18": "besi",
    "Object_5": "besi", "Object_3": "besi",
    "Object_31": "alu_gelap", "Object_29": "alu_gelap", "Object_8": "alu_gelap", "Object_9": "alu_gelap",
    "Object_23": "alu_gelap",
    "Object_19": "cat|alu_gelap", "Object_32": "cat|besi", "Object_27": "cat|plastik", "Object_30": PAINT,
    "Object_28": "spakbor", "Object_22": "buntut", "Object_40": "lampu",
}


def z250_classify(F):
    rule = Z250_OBJECTS.get(F["obj"], "plastik")
    z, x = F["ctr"][:, 2], F["ctr"][:, 0]
    xa, _, za = F["info"]["front_axle"]
    out = np.full(F["n"], rule, dtype=object)
    if rule == "jok|ban":
        out[:] = np.where(z > 0.6, "jok", "ban")
    elif rule == "cat|besi":                      # tangki (atas, di belakang kepala rangka); sisanya garpu/rangka
        out[:] = np.where((z > 0.72) & (x < 0.45), PAINT, "besi")
    elif rule == "cat|plastik":                   # sayap tangki; radiator & penutup depan hitam
        out[:] = np.where((z > 0.5) & (x < 0.6), PAINT, "plastik")
    elif rule.startswith("cat|"):
        out[:] = np.where(z > 0.5, PAINT, rule[4:])
    elif rule == "spakbor":                       # spakbor depan (cincin di atas ban) ikut warna bodi
        d = np.hypot(x - xa, z - za)
        out[:] = np.where((d > za + 0.005) & (d < za + 0.14) & (z > za), PAINT, "plastik")
    elif rule == "buntut":                        # lampu belakang di ujung buntut
        out[:] = np.where((x < -0.80) & (z > 0.80), "merah", "plastik")
    return out


def z250_steer(mn, mx, cnt, info):
    """Bagian di depan garis sumbu kemudi (roda depan, garpu, lampu, spakbor) + stang & spion (tinggi)."""
    xa, _, za = info["front_axle"]
    ctr = (mn + mx) / 2
    axis_x = xa - 0.035 - (ctr[:, 2] - za) * math.tan(math.radians(25))
    return (ctr[:, 0] > axis_x - 0.06) | (ctr[:, 2] > 1.02)


SPORT_NAKED = dict(
    kind="motor", path="assets/source/motor/z250/scene.gltf", forward="-Y",
    credit=_credit("Kawasaki Z250/Z300", "Ulfangz", "https://sketchfab.com/3d-models/kawasaki-z250z300-38173a8b42c04a229f66c1ff60197fc3",
                   "https://sketchfab.com/Ulfangz"),
    changes="tanpa merek; diwarnai (model asli tanpa warna); poligon dikurangi; warna cat dari game",
    scale=("length", 2.015), tire_object="Object_38",
    classify=z250_classify, weld=2e-5,
    islands=[(PAINT, 0.01, ("plastik", "besi", "alu_gelap"), 0.2), ("plastik", 0.003, (PAINT,), 0.08)],
    steer_parts=z250_steer, rake=25.0, offset=0.035,
    budget=(22000, 8000),
)


MOTORS = {"matic_sporty": MATIC_SPORTY, "skuter_klasik": SKUTER_KLASIK, "sport_naked": SPORT_NAKED}
CARS = {"mpv": MOBIL_MPV}
