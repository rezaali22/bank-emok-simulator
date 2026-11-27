"""Unduh tekstur PBR (CC0) dari Poly Haven ke tools/cache/textures/<id>/.

Pakai: python3 tools/textures/fetch_polyhaven.py
File yang sudah ada tidak diunduh ulang. Dimensi dunia (mm) disimpan di meta.json.
"""
import json
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "tools" / "cache" / "textures"
MAPS = {"diff": "Diffuse", "nor_gl": "nor_gl", "rough": "Rough", "ao": "AO"}
UA = {"User-Agent": "bemok-asset-pipeline/1.0"}


def get_json(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)


def fetch(aid, res="1k"):
    """Unduh peta PBR satu aset Poly Haven ke cache (dilewati bila sudah ada). Kembalikan foldernya."""
    out = CACHE / aid
    out.mkdir(parents=True, exist_ok=True)
    meta = out / "meta.json"
    if not meta.exists():
        info = get_json(f"https://api.polyhaven.com/info/{aid}")
        meta.write_text(json.dumps({"dimensions_mm": info.get("dimensions"), "name": info.get("name")}))
    missing = [s for s in MAPS if not (out / f"{s}.jpg").exists()]
    if missing:
        files = get_json(f"https://api.polyhaven.com/files/{aid}")
        for short in missing:
            key = MAPS[short]
            if key not in files:
                print(f"  {aid}: tidak ada peta {key} (dilewati)")
                continue
            urllib.request.urlretrieve(files[key][res]["jpg"]["url"], out / f"{short}.jpg")
    return out


def fetch_model_map(aid, name, res="1k"):
    """Satu tekstur dari aset MODEL Poly Haven (mis. daun island_tree_02: name="leaves_diff").
    Disimpan ke cache <aid>/<name>.jpg (dilewati bila sudah ada). Kembalikan path-nya."""
    out = CACHE / aid
    out.mkdir(parents=True, exist_ok=True)
    dst = out / f"{name}.jpg"
    if not dst.exists():
        include = get_json(f"https://api.polyhaven.com/files/{aid}")["gltf"][res]["gltf"]["include"]
        key = next(k for k in include if k.endswith(f"_{name}_{res}.jpg"))
        urllib.request.urlretrieve(include[key]["url"], dst)
    return dst


def main():
    cfg = json.loads((ROOT / "tools" / "textures" / "surfaces.json").read_text())
    res = f'{cfg["resolution"] // 1024}k'
    for layer in cfg["layers"]:
        fetch(layer["polyhaven"], res)
        print(f"ok {layer['name']:8s} {layer['polyhaven']}")


if __name__ == "__main__":
    sys.exit(main())
