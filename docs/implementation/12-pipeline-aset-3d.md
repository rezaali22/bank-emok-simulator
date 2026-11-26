# Implementation — 12 Pipeline Aset 3D

## Alur

```
tools/blender/build_<aset>.py  ──(Blender -b)──▶  assets/models/**/<aset>.glb
        │                                          assets/blend/**/<aset>.blend   (untuk dilihat, bukan sumber)
        │                                          docs/images/models/<aset>*.png (preview)
        ▼
tools/godot/patch_glb_imports.py ──▶ <aset>.glb.import (material bersama, loop animasi)
        ▼
Godot import ──▶ dipakai di scene (.tscn)
```

**Sumber kebenaran adalah script Python.** File `.blend` hanya hasil build; perubahan manual di `.blend` akan tertimpa.

## Perintah

Semua lewat `./dev.sh` di root repo:

```bash
./dev.sh build                    # build semua aset + patch import
./dev.sh build character_woman    # satu aset
./dev.sh import                   # import ulang di Godot (headless)
./dev.sh test                     # smoke test aset
./dev.sh all                      # build + import + test
./dev.sh capture                  # screenshot RoomTest → docs/images
./dev.sh run | editor             # main game / buka editor
```

Deteksi tool otomatis (bisa di-override dengan env `GODOT=` / `BLENDER=`):
- Godot: `godot4`/`godot` di PATH, lalu `C:\Users\*\Tools\Godot\Godot_v4*_win64[_console].exe`
- Blender: `blender` di PATH, lalu `C:\Program Files\Blender Foundation\Blender*\blender.exe`
- Untuk `.exe` Windows, path dikonversi dengan `wslpath -w`.

Setup lokal yang sudah dilakukan (2026-11-26): Godot di `C:\Users\Reza Ali\Tools\Godot\`, proyek terdaftar di Project Manager (`%APPDATA%\Godot\projects.cfg`), shortcut Start Menu: *Godot 4.7.2*, *Bank Emok Simulator (Editor)*, *Bank Emok Simulator (Play)*.

Versi yang dipakai: **Blender 5.3**, **Godot 4.7.2**.

## Struktur

```
tools/
├── .gdignore
├── blender/
│   ├── build.sh
│   ├── build_character_woman.py
│   ├── build_room_ruang_tamu.py
│   ├── build_map_kampung.py   # peta open world dari data/maps/*.txt
│   └── bemok/                 # library bersama
│       ├── __init__.py        # path ROOT / ASSETS / MODELS / PREVIEWS
│       ├── palette.py         # GRID warna, uv(name), write_png()
│       ├── mesh.py            # MeshBuilder (+ poly, text)
│       ├── rig.py             # armature, aim(), swing(), build_action()
│       ├── props.py           # Frame (koordinat lokal), atap, pohon, motor, tiang listrik, ...
│       ├── buildings.py       # rumah, kantor, warung, masjid, pos ronda, gapura, lapangan
│       └── scene.py           # reset, palette_material, export_glb, render_preview
└── godot/
    └── patch_glb_imports.py

assets/
├── materials/m_palette.tres   # material bersama (ganti ke toon shader di sini)
├── models/
│   ├── palette.png            # dihasilkan palette.py
│   ├── characters/woman.glb
│   └── environment/room_ruang_tamu.glb
└── blend/                     # .gdignore: Godot tidak mengimpor .blend
```

## Library `bemok`

### palette
- `GRID`: 8×8 slot `(nama, hex)`. **Jangan memindah warna yang sudah ada**; tambahkan di slot kosong (magenta).
- `uv(nama)` → UV tengah sel. Dipakai otomatis oleh `MeshBuilder`.

### PBR palet
`palette.PBR = {nama: (roughness, metallic)}` (default 0.85, 0) dan `palette.WATER`. `scene.palette_material()` menulis `palette.png` + `palette_pbr.png`. Godot: `m_palette.tres` = ShaderMaterial (`assets/shaders/palette.gdshader`). Kedua tekstur palet di-import lossless + mipmap oleh `patch_glb_imports.py`.

### Pola permukaan (shader)
Kanal R `palette_pbr.png` = **id pola × 16** (`palette.MATERIAL`). Shader membuat pola procedural di ruang dunia, tanpa tekstur tambahan:

| id | Warna palet | Pola |
|---|---|---|
| 1 | `roof`, `roof_dark` | Genteng: baris bertumpuk, profil gelombang, bayangan bibir, warna per genteng |
| 2 | `wall_*` | Plester: noda tanah di kaki dinding (0–0.9 m), bekas aliran hujan |
| 3 | `wood*`, `bamboo`, `trunk` | Serat kayu (searah tegak di bidang vertikal) |
| 4 | `stone` | Pasangan batu (pondasi) dengan nat |
| 5 | `zinc` | Seng gelombang searah lereng |
| 6 | `paving` | Paving block |
| 7 | `dome_green` | Genteng metal (masjid) |
| 8 | `asphalt` | Aspal: agregat, tambalan, retak (noise seluler `cell_noise`) |
| 9 | `road_line` | Marka jalan: cat mengelupas |
| 10 | `grass`, `grass_dark` | Tanah berumput: warna dari noise dunia (bukan per sel), petak kering, bercak tanah |
| 11 | `dirt` | Tanah: kerikil, bercak basah |
| 15 | `water`, `sawah_water` | Air beriak |

- Pola memudar otomatis jika periodenya < ±2 piksel (tidak berkedip saat zoom out).
- Benda yang **tidak boleh** berpola (tiang beton, batu kali) memakai warna lain (mis. `grey`). Vegetasi tidak memakai `grass*` (id 10 = pola tanah).

### Vegetasi (`props`)
- `blob(b, center, r, color, rng)`: gumpalan daun smooth dengan tonjolan frekuensi rendah (tajuk pohon, semak, tanaman pot). Bukan noise per vertex, yang membuat shading belang.
- `leaf(b, base, arah, panjang, lebar, rise, droop, color)`: daun/pelepah melengkung meruncing dengan lipatan tengah, dua sisi (material `cull_back`). Untuk kelapa & pisang.

### Collision props
`props.COL` = MeshBuilder collision global; jika diisi (peta), `props.collide(fr, center, size)` dipakai otomatis oleh motor, kursi, pot, dll.

### MeshBuilder
```python
b = MeshBuilder()
b.box(center, size, "wood", group=None, rot=(0, 0, 0))
b.box_minmax(mn, mx, "wall_paint")
b.sphere(center, radius_or_xyz, "skin", group="head", segments=12, rings=8)
b.cylinder(center, radius, depth, "metal", radius_top=None, rot=(90, 0, 0))
b.loft([(z, rx, ry, y_off), ...], "tunic", group_fn=lambda z: "chest" if z > 1.18 else "hips")
b.limb(p0, p1, r0, r1, "trousers", group="thigh.L")
obj = b.to_object("Meja-convcol", material, origin=(x, y, 0))
```
- `group` = nama vertex group (sama dengan nama tulang) untuk rigid skinning.
- **Bevel**: `MeshBuilder(bevel=0.045)` → tepi box, silinder (≥ 8 segmen) dan slab atap dibulatkan.
  - Diterapkan sebagai modifier Bevel (limit *weight*, 2 segmen, *harden normals*) saat export: face datar tetap datar, tepinya menangkap cahaya.
  - Lebar per primitif dibatasi 30% sisi terpendek; benda < 4 cm (jeruji, kabel) tidak di-bevel.
  - `bevel=False` per primitif untuk kaca, gorden, dll. `poly(..., bevel=True)` untuk mesh bebas.
  - Dipakai: bangunan peta maks. 9 cm (3 segmen), jalan/kanstin 2 cm, furnitur interior 1.5 cm, karakter 1.2 cm (sepatu, tas). **Tidak** untuk terrain, lantai & dinding interior (`-col`), dan mesh collision.
- `origin` = pivot objek; furnitur selalu diberi pivot di lantai.

### rig
- `create_armature(name, [(bone, head, tail, parent, connected), ...])`
- Pose didefinisikan dengan **arah tulang** (`aim(arm, bone, dir)`), bukan sudut euler.
- `swing(rest_dir, forward_deg)`: putar arah ke depan (-Y). Untuk tulang yang menghadap ke atas (spine, head), condong ke depan = sudut negatif.
- `build_action(arm, name, [(frame, kwargs), ...], pose_fn, fps)`: tiap key = reset pose → `pose_fn(**kwargs)` → keyframe semua tulang. Aksi disimpan di NLA track agar ikut ekspor glTF sebagai animasi terpisah.

### scene
- `export_glb(objs, path, animations)`: glTF binary, Y-up, modifier diterapkan.
- `iso_camera()` + `render_preview()`: render Workbench dengan sudut yang sama dengan kamera game.

### props.Frame
Semua bangunan & props dibangun dalam koordinat lokal (depan = −Y) lalu diputar/digeser:
```python
fr = props.Frame(cx, cy, angle)          # angle: 0=S, 90=E, 180=N, -90=W
fr.box(b, (x, y, z), size, "wood")       # box lokal → dunia
fr.sub(x, y, 90)                         # frame anak (mis. motor di teras)
props.hip_roof(b, fr, x0, y0, x1, y1, z0, h, "roof", edge="wood_dark")  # slab + plafon + lisplang + nok
fr.text(b, "WARUNG", (0, y, z), 0.4, "white")   # teks 3D, UV otomatis ke palet
```

### Catatan teks 3D
`MeshBuilder.text()` mengubah objek font Blender menjadi mesh lalu menggabungkannya. UV bawaan font **harus dibuang** (sudah ditangani), kalau tidak, muncul UV layer kedua dan seluruh objek berwarna sel palet (0,0).

## Setting Import Godot (`patch_glb_imports.py`)
| Param | Nilai | Alasan |
|---|---|---|
| `_subresources.materials.M_Palette` | external → `res://assets/materials/m_palette.tres` | Satu material untuk semua |
| `gltf/embedded_image_handling` | `0` (discard) | Tidak ada salinan palette per model |
| `_subresources.animations.<nama>.settings/loop_mode` | `1` (linear), kecuali nama `*_Once` | Idle/Walk/Sit looping |

`m_palette.tres`: `texture_filter = NEAREST_WITH_MIPMAPS` agar batas sel palet tetap tajam.

## Menambah Aset Baru
1. Buat `tools/blender/build_<kategori>_<nama>.py` (contoh: `build_prop_motor.py`).
2. Pakai `scene.reset()`, `scene.palette_material()`, `MeshBuilder`, lalu `scene.export_glb()`.
3. Beri nama objek dengan suffix collision bila perlu (`-col`, `-convcol`).
4. Render preview ke `docs/images/models/` dan periksa skala terhadap `woman.glb`.
5. Jalankan `tools/blender/build.sh <nama>` lalu smoke test Godot.
6. Tambahkan pengecekan aset ke `tests/smoke_assets.gd` bila aset penting.

## Scene Uji Godot
- `scenes/dev/RoomTest.tscn` (main scene sementara): ruangan + Player + IsoCamera + cahaya.
- `scenes/characters/Player.tscn` + `scripts/characters/player.gd`: WASD relatif kamera, animasi Idle/Walk/Sit_Emok (tombol C), kecepatan animasi jalan disesuaikan dengan kecepatan gerak.
- `scenes/world/IsoCamera.tscn` + `scripts/world/iso_camera.gd`: ortografis, follow, zoom (scroll), putar 90° (Q/E).

![Godot RoomTest](../images/godot_room_test_idle.png)
