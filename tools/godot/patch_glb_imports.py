#!/usr/bin/env python3
"""Set import setting standar untuk semua .glb di assets/models.

- material M_Palette -> res://assets/materials/m_palette.tres (satu material bersama)
- tekstur tertanam di glb dibuang (gltf/embedded_image_handling=0) -> tidak ada salinan palette,
  KECUALI glb bertekstur sendiri (material selain M_Palette, mis. karakter realistis): tekstur diekstrak (1)
- semua animasi looping, kecuali nama berakhiran "_Once"

Aman dijalankan berulang. Jika .import belum ada, dibuat minimal; Godot melengkapinya saat import.

    python3 tools/godot/patch_glb_imports.py
"""
import json
import re
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODELS = ROOT / "assets" / "models"
MATERIAL = {
    "M_Palette": "res://assets/materials/m_palette.tres",
    "M_Glass": "res://assets/materials/m_glass.tres",        # kaca jendela (MeshBuilder.glass)
    "M_Bark": "res://assets/materials/m_bark.tres",          # vegetasi (tools/blender/bemok/foliage.py)
    "M_Foliage": "res://assets/materials/m_foliage.tres",
    "M_Kulit": "res://assets/materials/characters/m_kulit.tres",  # kulit karakter realistis: subsurface scattering
    # motor (tools/blender/bemok/motor.py): atlas trim + cat bodi (warna dipilih per motor di scripts/world/motor.gd)
    "M_Motor": "res://assets/materials/vehicles/m_motor.tres",
    "M_Cat_Motor": "res://assets/materials/vehicles/cat_hitam.tres",
}
LOOP_LINEAR = 1


def glb_json(path: Path) -> dict:
    data = path.read_bytes()
    length = struct.unpack("<I", data[12:16])[0]
    return json.loads(data[20:20 + length])


def subresources(gltf: dict) -> dict:
    sub = {"materials": {}}
    for m in gltf.get("materials", []):
        if m.get("name") in MATERIAL:
            sub["materials"][m["name"]] = {
                "use_external/enabled": True,
                "use_external/path": MATERIAL[m["name"]],
            }
    anims = [a["name"] for a in gltf.get("animations", [])]
    if anims:
        sub["animations"] = {
            n: {"settings/loop_mode": 0 if n.endswith("_Once") else LOOP_LINEAR} for n in anims
        }
        # optimizer impor (opsi node AnimationPlayer) membuang kunci yang "hampir linear", termasuk kunci di
        # puncak ayunan lengan/panggul: kecepatan jadi nol sesaat, gerak tersendat di tiap puncak.
        # Animasi kita 1 kunci per frame & pendek: simpan semua kunci.
        sub["nodes"] = {"PATH:AnimationPlayer": {"optimizer/enabled": False}}
    return sub


def set_param(text: str, key: str, value: str) -> str:
    # nilai _subresources bisa multi-baris; ganti sampai key berikutnya / akhir file
    pattern = re.compile(rf"^{re.escape(key)}=.*?(?=^\S+=|\Z)", re.M | re.S)
    line = f"{key}={value}\n"
    if pattern.search(text):
        return pattern.sub(lambda _: line, text, count=1)
    if "[params]" not in text:
        text = text.rstrip("\n") + "\n\n[params]\n\n"
    return text.rstrip("\n") + "\n" + line


def patch(glb: Path) -> None:
    imp = glb.with_name(glb.name + ".import")
    res_path = "res://" + glb.relative_to(ROOT).as_posix()
    if imp.exists():
        text = imp.read_text()
    else:
        text = ('[remap]\n\nimporter="scene"\nimporter_version=1\ntype="PackedScene"\n\n'
                f'[deps]\n\nsource_file="{res_path}"\n\n[params]\n\n')
    gltf = glb_json(glb)
    textured = any(m.get("name") not in MATERIAL for m in gltf.get("materials", []))
    text = set_param(text, "gltf/embedded_image_handling", "1" if textured else "0")
    text = set_param(text, "_subresources", json.dumps(subresources(gltf), indent=1))
    imp.write_text(text)
    print(f"patched {imp.relative_to(ROOT)}" + (" (tekstur diekstrak)" if textured else ""))
    if textured:  # buang hasil ekstraksi lama yang gambarnya tidak ada lagi di glb
        keep = {f"{glb.stem}_{img.get('name')}" for img in gltf.get("images", [])}
        others = [g.stem for g in glb.parent.glob(f"{glb.stem}_*.glb")]
        for f in glb.parent.glob(f"{glb.stem}_*"):
            if f.suffix == ".glb" or any(f.name.startswith(o + "_") for o in others):
                continue
            if f.name.split(".")[0] not in keep:
                f.unlink()
                print(f"  removed {f.relative_to(ROOT)}")
        return

    # buang tekstur hasil ekstraksi lama (mis. woman_palette.png), tapi bukan milik glb lain yang namanya
    # diawali nama ini (woman_realistic_*.png bukan milik woman.glb)
    others = [g.stem for g in glb.parent.glob(f"{glb.stem}_*.glb")]
    for extracted in glb.parent.glob(f"{glb.stem}_*.png*"):
        if any(extracted.name.startswith(o + "_") for o in others):
            continue
        extracted.unlink()
        print(f"  removed {extracted.relative_to(ROOT)}")


PALETTE_TEXTURES = ("palette.png", "palette_pbr.png", "vehicles/motor_atlas.png", "vehicles/motor_atlas_orm.png")


def patch_palette_textures() -> None:
    """Tekstur palet: lossless (data PBR tidak boleh rusak kompresi) + mipmap, tanpa kompresi otomatis 3D."""
    for name in PALETTE_TEXTURES:
        png = MODELS / name
        if not png.exists():
            continue
        imp = png.with_name(png.name + ".import")
        res_path = "res://" + png.relative_to(ROOT).as_posix()
        text = imp.read_text() if imp.exists() else (
            '[remap]\n\nimporter="texture"\ntype="CompressedTexture2D"\n\n'
            f'[deps]\n\nsource_file="{res_path}"\n\n[params]\n\n')
        for key, value in (("compress/mode", "0"), ("mipmaps/generate", "true"),
                           ("detect_3d/compress_to", "0")):
            text = set_param(text, key, value)
        imp.write_text(text)
        print(f"patched {imp.relative_to(ROOT)}")


def main() -> int:
    glbs = sorted(MODELS.rglob("*.glb"))
    for g in glbs:
        patch(g)
    patch_palette_textures()
    return 0 if glbs else 1


if __name__ == "__main__":
    sys.exit(main())
