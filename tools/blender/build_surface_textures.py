"""Atlas tekstur permukaan PBR (Texture2DArray) untuk palette.gdshader.

Sumber: tools/textures/surfaces.json -> tekstur Poly Haven (CC0) di tools/cache/textures/
(diunduh otomatis lewat tools/textures/fetch_polyhaven.py bila belum ada).

Output:
  assets/textures/surface_albedo_rough.png  RGB albedo (sRGB), A roughness   } layer ditumpuk vertikal,
  assets/textures/surface_normal_ao.png     RG normal (OpenGL), B AO          } urutan = surfaces.json
  assets/shaders/surface_layers.gdshaderinc ukuran dunia (m) & luminansi rata-rata per layer
  + file .import Godot (2d_array_texture) agar langsung diimpor sebagai Texture2DArray.

Jalankan: tools/blender/build.sh surface_textures
"""
import json
import re
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bemok import ROOT  # noqa: E402

sys.path.insert(0, str(ROOT / "tools" / "textures"))
import fetch_polyhaven  # noqa: E402

CACHE = ROOT / "tools" / "cache" / "textures"
OUT = ROOT / "assets" / "textures"
INC = ROOT / "assets" / "shaders" / "surface_layers.gdshaderinc"


def load(path, res, fallback=None, crop=(0.0, 0.0)):
    """Gambar -> array float (res, res, 4), baris atas dulu. Nilai mentah tanpa konversi warna."""
    if not path.exists():
        return fallback
    img = bpy.data.images.load(str(path))
    img.colorspace_settings.name = "Non-Color"
    w, h = img.size
    px = np.empty(w * h * 4, np.float32)
    img.pixels.foreach_get(px)
    bpy.data.images.remove(img)
    arr = px.reshape(h, w, 4)[::-1]
    arr = arr[int(round(h * crop[0])):h - int(round(h * crop[1]))]
    # sumber 1:2 dsb.: rata-rata kotak per faktor bulat dulu (tanpa aliasing), lalu tetangga terdekat
    fy, fx = max(1, arr.shape[0] // res), max(1, arr.shape[1] // res)
    if fy > 1 or fx > 1:
        hh, ww = arr.shape[0] // fy * fy, arr.shape[1] // fx * fx
        arr = arr[:hh, :ww].reshape(hh // fy, fy, ww // fx, fx, 4).mean(axis=(1, 3))
    ys = (np.arange(res) * arr.shape[0] / res).astype(int)
    xs = (np.arange(res) * arr.shape[1] / res).astype(int)
    return arr[ys][:, xs]


def save_png(arr, path):
    h, w, _ = arr.shape
    img = bpy.data.images.new(path.stem, w, h, alpha=True)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.ascontiguousarray(arr[::-1]).ravel())
    img.filepath_raw = str(path)
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def import_file(png, layers):
    return f"""[remap]

importer="2d_array_texture"
type="CompressedTexture2DArray"

[deps]

source_file="res://assets/textures/{png.name}"

[params]

compress/mode=2
compress/high_quality=false
compress/lossy_quality=0.7
compress/hdr_compression=1
compress/channel_pack=0
mipmaps/generate=true
mipmaps/limit=-1
slices/horizontal=1
slices/vertical={layers}
"""


def write_import(png, layers, **params):
    """Tulis .import Texture2DArray; bila sudah ada (uid dari Godot) cukup samakan jumlah slice & params."""
    imp = png.with_name(png.name + ".import")
    if not imp.exists():  # Godot melengkapi uid/path sendiri saat impor
        text = import_file(png, layers)
    else:
        text = re.sub(r"^slices/vertical=.*$", f"slices/vertical={layers}", imp.read_text(), flags=re.M)
    for key, value in params.items():
        text = re.sub(rf"^{re.escape(key)}=.*$", f"{key}={value}", text, flags=re.M)
    imp.write_text(text)


def srgb_to_linear(c):
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def main():
    cfg = json.loads((ROOT / "tools" / "textures" / "surfaces.json").read_text())
    fetch_polyhaven.main()
    res = cfg["resolution"]
    albedo, normal, sizes, lumas, names = [], [], [], [], []
    for layer in cfg["layers"]:
        d = CACHE / layer["polyhaven"]
        ct = tuple(layer.get("crop", (0.0, 0.0)))
        diff = load(d / "diff.jpg", res, crop=ct)
        rough = load(d / "rough.jpg", res, np.full((res, res, 4), 0.8, np.float32), ct)
        nor = load(d / "nor_gl.jpg", res, crop=ct)
        ao = load(d / "ao.jpg", res, np.ones((res, res, 4), np.float32), ct)
        a = diff.copy()
        a[..., 3] = rough[..., 0]
        n = np.ones_like(diff)
        n[..., 0], n[..., 1], n[..., 2] = nor[..., 0], nor[..., 1], ao[..., 0]
        albedo.append(a)
        normal.append(n)
        mm = json.loads((d / "meta.json").read_text())["dimensions_mm"] or [2000, 2000]
        sizes.append(layer["size_m"][0] if "size_m" in layer else mm[0] / 1000.0)
        lin = srgb_to_linear(diff[..., :3])
        lumas.append(float((lin @ np.array([0.2126, 0.7152, 0.0722], np.float32)).mean()))
        names.append(layer["name"])
        print(f"[tekstur] {layer['name']:8s} {layer['polyhaven']:24s} {sizes[-1]:.2f} m  luma {lumas[-1]:.3f}")

    OUT.mkdir(parents=True, exist_ok=True)
    for arr, name in ((albedo, "surface_albedo_rough.png"), (normal, "surface_normal_ao.png")):
        png = OUT / name
        save_png(np.concatenate(arr, axis=0), png)
        write_import(png, len(arr))
        print(f"[tekstur] {png}")

    n = len(names)
    fl = lambda xs: ", ".join(f"{x:.4f}" for x in xs)  # noqa: E731
    lines = [
        "// Dibuat oleh tools/blender/build_surface_textures.py dari tools/textures/surfaces.json. Jangan diedit.",
        f"const float SURF_SIZE[{n}] = {{{fl(sizes)}}};  // meter dunia per ulangan tekstur",
        f"const float SURF_LUMA[{n}] = {{{fl(lumas)}}};  // luminansi linear rata-rata (untuk pewarnaan palet)",
    ]
    lines += [f"const int SURF_{nm.upper()} = {i};" for i, nm in enumerate(names)]
    INC.write_text("\n".join(lines) + "\n")
    print(f"[tekstur] {INC}")


if __name__ == "__main__":
    main()
