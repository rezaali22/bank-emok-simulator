"""Library pembuat aset 3D Bank Emok Simulator (dijalankan di dalam Blender).

Modul:
    palette  - palet warna global + generator palette.png (satu tekstur untuk semua aset)
    mesh     - MeshBuilder: primitif low-poly (box, sphere, loft, limb) dengan UV ke palet
    rig      - armature, pose dengan arah tulang, aksi animasi
    scene    - reset scene, material, export .glb, simpan .blend, render preview

Satuan: 1 unit Blender = 1 meter. Karakter menghadap -Y (di Godot menjadi +Z / MODEL_FRONT).
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ASSETS = ROOT / "assets"
MODELS = ASSETS / "models"
PREVIEWS = ROOT / "docs" / "images"
