# TODO — 12 Pipeline Aset 3D

Ref: [analisa](../analisa/12-pipeline-aset-3d.md) · [implementation](../implementation/12-pipeline-aset-3d.md) · [progres](../progres/12-pipeline-aset-3d.md)

## Selesai
- [x] [M0] Library `bemok` (palette, MeshBuilder, rig, scene)
- [x] [M0] `build.sh` (Blender Windows dari WSL / Blender di PATH)
- [x] [M0] Palet global `palette.png` + material bersama `m_palette.tres`
- [x] [M0] Karakter utama perempuan (`woman.glb`): rig 18 tulang, Idle / Walk / Sit_Emok
- [x] [M0] Ruangan patokan ruang tamu (`room_ruang_tamu.glb`) + collision
- [x] [M0] `patch_glb_imports.py` (material external, loop animasi)
- [x] [M0] Smoke test `tests/smoke_assets.gd` + screenshot `tests/capture_room.gd`
- [x] [M0] `./dev.sh` + Godot terpasang, terdaftar, dan punya shortcut Start Menu

## Berikutnya
- [ ] [M2] Toon shader + outline di `m_palette.tres` (ganti StandardMaterial3D → ShaderMaterial)
- [ ] [M2] Animasi tambahan: `Talk`, `Count_Money` (hitung uang), `Write_Book`, `Sit_Idle_Once` → `Stand_Up_Once`
- [ ] [M2] NPC ibu-ibu: varian warna hijab/baju dari rig yang sama (parameter di build script)
- [ ] [M2] NPC bapak-bapak & anak (proporsi beda, nama tulang sama)
- [ ] [M2] Kit modular dinding/lantai eksterior (rumah warga, gang, jalan) dengan grid 0.5 m
- [ ] [M2] Props: motor, warung, pos ronda, tiang listrik, pohon
- [ ] [M2] Ekspresi wajah sederhana (ganti mesh mata/mulut atau blend shape)
- [ ] [M3] Variasi ruangan: kantor kecil (ruko) dari generator ruangan yang sama
- [ ] [Pasca] Pertimbangkan Git LFS jika ukuran aset biner membesar
- [ ] [Pasca] CI: build aset + smoke test headless
