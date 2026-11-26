# Progres — 12 Pipeline Aset 3D

Ref: [analisa](../analisa/12-pipeline-aset-3d.md) · [implementation](../implementation/12-pipeline-aset-3d.md) · [todo](../todo/12-pipeline-aset-3d.md)

**Status**: 🟡 Berjalan (fondasi selesai, aset patokan selesai)

## Log

### 2026-11-26 (2)
- Tooling: `./dev.sh` (run, editor, build, import, test, capture, all, doctor) + `README.md` root.
- Godot 4.7.2 dipasang permanen di `C:\Users\Reza Ali\Tools\Godot\`, proyek didaftarkan sebagai favorit di Project Manager, dan 3 shortcut Start Menu dibuat.
- Verifikasi: `./dev.sh all` → SMOKE OK; `./dev.sh run` jalan tanpa error; `./dev.sh capture` memperbarui screenshot di `docs/images/`.

### 2026-11-26
- Pipeline Blender Python dibuat (`tools/blender/`), dijalankan dengan Blender 5.3 (Windows, dari WSL).
- **Karakter utama** `woman.glb`: sekitar 2.7k vertex, 18 tulang, 3 animasi (Idle 60f, Walk 32f, Sit_Emok 80f @30fps), 216 KB.
  - Iterasi 1: bukaan wajah dibuat dengan menghapus face hijab, hasilnya bergerigi.
  - Iterasi 2: wajah dibuat sebagai ellipsoid yang menonjol dari hijab, batasnya jadi oval rapi; khimar diperlebar agar bahu tidak tembus.
- **Ruangan patokan** `room_ruang_tamu.glb`: lantai keramik 12×10 tile, dinding diorama + jendela bergorden + pintu terbuka, bangku kayu, dispenser galon, bufet + TV tabung, kipas angin, tanaman, tikar, meja lesehan + buku angsuran/teh/gorengan, jam, kalender, lukisan, keset.
- Godot 4.7.2: import headless sukses, 9 StaticBody3D terbentuk dari suffix `-col`/`-convcol`.
- `tests/smoke_assets.gd`: semua cek OK (animasi, skeleton, material bersama, looping, collision, scene).
- Screenshot Godot: `docs/images/godot_room_test_idle.png`, `godot_room_test_sit.png`.

| Preview | |
|---|---|
| ![rest](../images/models/woman_rest.png) | ![walk](../images/models/woman_walk.png) |
| ![sit](../images/models/woman_sit_emok.png) | ![face](../images/models/woman_face.png) |
