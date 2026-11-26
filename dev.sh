#!/usr/bin/env bash
# Perintah pengembangan Bank Emok Simulator.
#
#   ./dev.sh run            jalankan game (main scene: Kampung)
#   ./dev.sh editor         buka proyek di editor Godot
#   ./dev.sh build [aset]   build model 3D dari Blender (semua / satu, mis. character_woman)
#   ./dev.sh import         import ulang aset di Godot (headless)
#   ./dev.sh test           smoke test aset + uji alur masuk/keluar rumah (headless)
#   ./dev.sh capture [dir]  screenshot RoomTest + Kampung ke folder (default: docs/images)
#   ./dev.sh perf           ukur FPS tiap preset grafis (Rendah/Sedang/Tinggi) x mode kamera
#   ./dev.sh all            build + import + test
#   ./dev.sh doctor         cek Godot & Blender terdeteksi
#
# Override lokasi:  GODOT=/path/godot  BLENDER=/path/blender  ./dev.sh ...
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

find_godot() {
  # $1 = "console" (log ke terminal) atau "gui" (editor tanpa jendela konsol)
  if [[ -n "${GODOT:-}" ]]; then echo "$GODOT"; return; fi
  for name in godot4 godot; do
    if command -v "$name" >/dev/null 2>&1; then command -v "$name"; return; fi
  done
  local pattern="Godot_v4*_win64_console.exe"
  [[ "$1" == "gui" ]] && pattern="Godot_v4*_win64.exe"
  ls /mnt/c/Users/*/Tools/Godot/$pattern 2>/dev/null | sort -V | tail -1
}

is_windows_exe() { [[ "$1" == *.exe ]]; }

project_path() {  # Godot Windows butuh path Windows (\\wsl.localhost\...)
  if is_windows_exe "$1"; then wslpath -w "$ROOT"; else echo "$ROOT"; fi
}

need_godot() {
  local g
  g="$(find_godot "${1:-console}")"
  if [[ -z "$g" ]]; then
    echo "Godot tidak ditemukan. Pasang di C:\\Users\\<user>\\Tools\\Godot\\ atau set GODOT=..." >&2
    exit 1
  fi
  echo "$g"
}

ensure_imported() {
  [[ -d "$ROOT/.godot/imported" ]] || cmd_import
}

cmd_run() {
  local g; g="$(need_godot console)"
  ensure_imported
  "$g" --path "$(project_path "$g")" "$@"
}

cmd_editor() {
  local g; g="$(need_godot gui)"
  echo "Membuka editor: $g"
  if is_windows_exe "$g"; then
    setsid "$g" --editor --path "$(project_path "$g")" >/dev/null 2>&1 &
  else
    "$g" --editor --path "$ROOT" &
  fi
}

cmd_import() {
  local g; g="$(need_godot console)"
  echo "==> import aset (headless)"
  "$g" --headless --path "$(project_path "$g")" --import 2>&1 | grep -E "ERROR|WARNING" -A1 || true
}

cmd_test() {
  local g; g="$(need_godot console)"
  ensure_imported
  local rc=0
  for t in smoke_assets flow_interior; do
    echo "==> test: $t"
    "$g" --headless --path "$(project_path "$g")" -s "res://tests/$t.gd" > "${TMPDIR:-/tmp}/bemok_test.log" 2>&1 || rc=1
    grep -vE "^\s*$|^Godot Engine" "${TMPDIR:-/tmp}/bemok_test.log"
  done
  return $rc
}

cmd_capture() {
  local g; g="$(need_godot console)"
  local out="${1:-$ROOT/docs/images}"
  mkdir -p "$out"
  ensure_imported
  local out_arg="$out"
  is_windows_exe "$g" && out_arg="$(wslpath -w "$out")"
  for t in capture_room capture_kampung; do
    "$g" --path "$(project_path "$g")" --resolution 1280x720 -s "res://tests/$t.gd" -- "$out_arg" \
      2>&1 | grep -E "saved|prompt|ERROR|SCRIPT" -A1 || true
  done
}

cmd_perf() {
  local g; g="$(need_godot console)"
  ensure_imported
  "$g" --path "$(project_path "$g")" --resolution 1280x720 -s res://tests/perf_presets.gd 2>&1 | grep -E "fps|ERROR|SCRIPT" || true
}

cmd_build() {
  "$ROOT/tools/blender/build.sh" "$@"
}

cmd_doctor() {
  local g b
  g="$(find_godot console)"; b="${BLENDER:-$(command -v blender || ls -d "/mnt/c/Program Files/Blender Foundation/"Blender*/blender.exe 2>/dev/null | sort -V | tail -1 || true)}"
  echo "Godot  : ${g:-TIDAK DITEMUKAN}"
  [[ -n "$g" ]] && "$g" --version 2>/dev/null | head -1
  echo "Blender: ${b:-TIDAK DITEMUKAN}"
  [[ -n "$b" ]] && "$b" --version 2>/dev/null | head -1
  echo "Python : $(python3 --version 2>&1)"
}

case "${1:-help}" in
  run)     shift; cmd_run "$@" ;;
  editor)  cmd_editor ;;
  build)   shift; cmd_build "$@" ;;
  import)  cmd_import ;;
  test)    cmd_test ;;
  capture) shift; cmd_capture "$@" ;;
  perf)    cmd_perf ;;
  all)     shift; cmd_build "$@"; rm -rf "$ROOT/.godot/imported"; cmd_import; cmd_test ;;
  doctor)  cmd_doctor ;;
  *)       sed -n '2,14p' "$0" | sed 's/^# \{0,1\}//' ;;
esac
