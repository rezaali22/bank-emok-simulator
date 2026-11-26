"""Muat MPFB (generator manusia MakeHuman, GPL) dari tools/cache tanpa memasangnya ke Blender pengguna.

- Kode MPFB diunduh dari extensions.blender.org ke tools/cache/mpfb/ (checksum diverifikasi).
- Aset MakeHuman (CC0: kulit, mata, alis, pakaian) diekstrak ke tools/cache/mpfb/home/data/.
- MPFB didaftarkan sebagai ekstensi dari repo lokal sementara (hanya untuk sesi Blender ini,
  preferensi tidak disimpan karena build memakai --factory-startup).

Hanya hasil generate (mesh, tekstur CC0) yang masuk ke assets/; kode MPFB tidak ikut di game.
"""
import hashlib
import shutil
import sys
import urllib.request
import zipfile
from pathlib import Path

import addon_utils
import bpy

from . import ROOT

CACHE = ROOT / "tools" / "cache" / "mpfb"
MPFB_URL = ("https://extensions.blender.org/download/sha256:c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad/"
            "add-on-mpfb-v2.0.18.zip")
MPFB_SHA256 = "c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad"
ASSETS_URL = "http://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip"
REPO_MODULE = "bemok_local"
HOME = CACHE / "home"


def _download(url, dst):
    if not dst.exists():
        print(f"[mpfb] unduh {url}")
        urllib.request.urlretrieve(url, dst)
    return dst


def _ensure_files():
    CACHE.mkdir(parents=True, exist_ok=True)
    z = _download(MPFB_URL, CACHE / "mpfb-2.0.18.zip")
    if hashlib.sha256(z.read_bytes()).hexdigest() != MPFB_SHA256:
        raise RuntimeError(f"checksum MPFB tidak cocok: {z}")
    pkg = CACHE / "repo" / "mpfb"
    if not (pkg / "__init__.py").exists():
        pkg.mkdir(parents=True, exist_ok=True)
        zipfile.ZipFile(z).extractall(pkg)
    data = HOME / "data"
    if not (data / "skins").exists():
        a = _download(ASSETS_URL, CACHE / "makehuman_system_assets_cc0.zip")
        data.mkdir(parents=True, exist_ok=True)
        zipfile.ZipFile(a).extractall(data)
    return pkg.parent


def load():
    """Daftarkan MPFB dan kembalikan modul paketnya (akses: mod.services.HumanService, dst.)."""
    repo_dir = _ensure_files()
    HOME.mkdir(parents=True, exist_ok=True)
    repos = bpy.context.preferences.extensions.repos
    if not any(r.module == REPO_MODULE for r in repos):
        repos.new(name=REPO_MODULE, module=REPO_MODULE, custom_directory=str(repo_dir), source="USER")
    # MPFB menaruh data pengguna di extension_path_user(); arahkan ke cache proyek.
    real = bpy.utils.extension_path_user
    pkg_name = f"bl_ext.{REPO_MODULE}.mpfb"
    bpy.utils.extension_path_user = (
        lambda package, path="", create=False: str(HOME) if package == pkg_name else real(package, path=path, create=create))
    addon_utils.enable(pkg_name, default_set=True, persistent=False)
    mod = sys.modules.get(pkg_name)
    if mod is None:
        raise RuntimeError("MPFB gagal dimuat")
    return mod


def data_dir(*parts):
    return HOME.joinpath("data", *parts)
