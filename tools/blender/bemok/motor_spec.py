"""Jenis motor kampung: ukuran & cara parkir (dipakai build_motor.py dan build_map_kampung.py).

length/width: ukuran keseluruhan model (m, dicocokkan dengan data pabrikan motor acuannya),
lean: kemiringan saat bertumpu standar samping (derajat, 0 = standar tengah, tegak),
weight: peluang relatif muncul di rumah warga (matik paling banyak, seperti kampung sungguhan).
Model 3D-nya: assets/models/vehicles/motor_<jenis>.glb (tools/blender/bemok/motor.py).
"""
TYPES = {
    "matic_kecil": dict(length=1.90, width=0.73, lean=7.0, stand="samping", weight=3.0),
    "matic_sporty": dict(length=1.92, width=0.74, lean=7.0, stand="samping", weight=3.0),
    "skuter_modern": dict(length=1.87, width=0.73, lean=0.0, stand="tengah", weight=1.2),
    "skuter_klasik": dict(length=1.77, width=0.70, lean=0.0, stand="tengah", weight=1.0),
    "sport_naked": dict(length=2.02, width=0.76, lean=10.0, stand="samping", weight=1.4),
    "sport_fairing": dict(length=2.01, width=0.73, lean=10.0, stand="samping", weight=1.4),
}
# setiap jenis tersedia dalam kelima warna cat ini (assets/materials/vehicles/cat_<warna>.tres)
COLORS = ("hitam", "putih", "abu", "silver", "cokelat")

# Mobil (assets/models/vehicles/mobil_<jenis>.glb, dari model sumber CC BY 4.0: bemok/vehicle_sources.py):
# ukuran bodi tanpa spion (m) untuk collision & penempatan parkir.
CARS = {
    "mpv": dict(length=4.58, width=1.77, height=1.76, weight=1.0),
}


def pick_car(rng):
    kinds = list(CARS.items())
    total = sum(v["weight"] for _, v in kinds)
    r = rng.uniform(0, total)
    for k, v in kinds:
        r -= v["weight"]
        if r <= 0:
            return k
    return kinds[-1][0]


def pick_type(rng, max_length=None):
    """Undi jenis motor berbobot; max_length membatasi panjang (teras sempit)."""
    kinds = [(k, v["weight"]) for k, v in TYPES.items() if max_length is None or v["length"] <= max_length]
    if not kinds:
        kinds = [(min(TYPES, key=lambda k: TYPES[k]["length"]), 1.0)]
    total = sum(w for _, w in kinds)
    r = rng.uniform(0, total)
    for k, w in kinds:
        r -= w
        if r <= 0:
            return k
    return kinds[-1][0]
