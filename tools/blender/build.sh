#!/usr/bin/env bash
# Jalankan script build aset di Blender (background).
#
#   tools/blender/build.sh                  # semua aset
#   tools/blender/build.sh character_woman  # satu aset (build_<nama>.py)
#
# BLENDER bisa di-override:  BLENDER=/path/blender tools/blender/build.sh
# Default: blender di PATH, lalu Blender Windows (WSL).
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ -z "${BLENDER:-}" ]]; then
  if command -v blender >/dev/null 2>&1; then
    BLENDER=blender
  else
    BLENDER=$(ls -d "/mnt/c/Program Files/Blender Foundation/"Blender*/blender.exe 2>/dev/null | sort -V | tail -1 || true)
  fi
fi
[[ -n "$BLENDER" ]] || { echo "Blender tidak ditemukan. Set env BLENDER=..."; exit 1; }

topath() {  # Blender Windows butuh path Windows
  if [[ "$BLENDER" == *.exe ]]; then wslpath -w "$1"; else echo "$1"; fi
}

if [[ $# -gt 0 ]]; then
  scripts=("$DIR/build_$1.py")
else
  scripts=("$DIR"/build_*.py)
fi

for s in "${scripts[@]}"; do
  [[ -f "$s" ]] || { echo "Tidak ada: $s"; exit 1; }
  echo "==> $(basename "$s")"
  set +e
  out=$("$BLENDER" -b --factory-startup --python-exit-code 1 -P "$(topath "$s")" 2>&1)
  code=$?
  set -e
  grep -vE "^(Blender quit|Read prefs|Fra:|\s*$)" <<<"$out" | grep -vE "^\s*(Time|Saved|Remaining):" || true
  [[ $code -eq 0 ]] || { echo "GAGAL ($code): $s"; exit $code; }
done

echo "==> setting import Godot"
python3 "$DIR/../godot/patch_glb_imports.py"
