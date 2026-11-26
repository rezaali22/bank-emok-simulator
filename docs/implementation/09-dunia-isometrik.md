# Implementation — 09 Dunia Isometrik

## Alur Peta

```
data/maps/kampung_sukamaju.txt      (ASCII 40x40, diedit manual)
        │  tools/blender/build_map_kampung.py   (./dev.sh build map_kampung)
        ▼
assets/models/world/kampung_sukamaju.glb   (terrain, jalan, sawah, alam, 42 bangunan, collision)
data/maps/kampung_sukamaju.json            (bangunan, pintu, spawn — koordinat Godot)
        │
        ▼
scenes/world/Kampung.tscn + scripts/world/kampung.gd
```

## Format Peta ASCII
- Baris diawali `#` = komentar (legenda ada di header file).
- 40 baris × 40 karakter. Baris pertama = utara (jauh dari kamera), kolom pertama = barat.
- Koordinat Blender sel (r, c): `x = (c - 20 + 0.5) * 2`, `y = (20 - r - 0.5) * 2`. Di Godot: `(x, z) = (x, -y)`.

| Karakter | Tile | Tinggi (m) |
|---|---|---|
| `=` `G` `B` | jalan aspal / gapura / jembatan | 0.00 |
| `-` | gang paving | 0.03 |
| `_` | jalan setapak tanah | 0.05 |
| `,` `.` `L` `T` `Y` `b` `o` | rumput / tanah / lapangan / pohon / kelapa / pisang / semak | 0.06 |
| `S` | sawah | −0.12 |
| `~` | sungai | −0.55 |
| `H` `h` `R` `K` `W` `M` `P` | bangunan (blok persegi panjang) | 0.06 |

### Aturan bangunan
- Blok huruf sama yang bersambung = satu bangunan; harus persegi panjang (dicek saat build).
- `H` dan `h` sama-sama rumah; pakai bergantian agar rumah bersebelahan tidak menyatu.
- **Arah pintu** otomatis: skor tiap sisi = jalan aspal 4, gang 3, setapak 2, terbuka 1, bangunan −4, air −2, ditambah bias S/E (menghadap kamera). Masjid selalu menghadap timur.
- Ukuran lokal: `W` = lebar fasad, `D` = kedalaman; builder di `bemok/buildings.py` dengan depan = −Y.

## Isi glb
| Objek | Isi | Collision |
|---|---|---|
| `Ground-col` | Semua tile + sisi tebing (sungai, sawah, tepi peta) | trimesh |
| `Jalan` | Marka, kanstin hitam-putih, pagar jembatan, tiang listrik + kabel | — |
| `Sawah_Sungai` | Padi (3×3 rumpun per sel), pematang, batu kali, orang-orangan sawah | — |
| `Alam` | Pohon, kelapa, pisang, semak | — |
| `Rumah_01..34`, `RumahKetua`, `Kantor`, `Warung`, `Masjid`, `PosRonda`, `Gapura`, `Lapangan` | Bangunan, pivot di tengah kavling | — |
| `Latar` | Di luar peta (±224 m): bukit bergelombang, jalan & sungai yang berlanjut, ±320 pohon, pegunungan jauh. Visual saja | — |
| `Collision-colonly` | Kotak collision gabungan: badan bangunan, pagar, tiang, batang pohon, dinding tak terlihat di tepi sungai/sawah/peta | trimesh, tanpa visual |

Collision dibuat terpisah (satu mesh `-colonly`) agar bentuk visual bebas detail tanpa membebani fisika.
Statistik build: 48 objek, ±216k vertex sebelum bevel (±507k vertex hasil export, ±88k di antaranya latar), glb ±21 MB.

## Layout JSON
```json
{
 "name": "Kampung Sukamaju", "grid": 40, "cell_size": 2.0, "size_m": 80.0,
 "spawn": {"position": [x, y, z], "yaw": rad},
 "buildings": [
  {"id": "RumahKetua", "type": "rumah_ketua", "name": "Rumah Bu Haji Imas (Ketua Kelompok)",
   "rect": [r, c, h, w], "door_side": "S", "door": [x, y, z], "facing_yaw": rad,
   "interior": "res://scenes/interiors/RuangTamu.tscn", "wall_color": "wall_paint"}
 ]
}
```
- `door`: titik di depan pintu (koordinat Godot). `facing_yaw`: yaw pemain menghadap pintu (depan model = +Z).
- Saat export game, tambahkan `*.json` ke *include filter* export preset agar file ini ikut terbawa.

## Godot
| File | Peran |
|---|---|
| `scenes/world/Kampung.tscn` | **Main scene**: peta, Player, IsoCamera (zoom 12, maks 45), cahaya, HUD |
| `scripts/world/kampung.gd` | Baca layout → pasang `Interactable` di tiap pintu, spawn pemain, prompt & aksi `interact` (F) |
| `scripts/world/interactable.gd` | `Area3D` (layer 4, mask player) dengan sinyal `player_entered/exited` |
| `scripts/core/scene_router.gd` | `SceneRouter.goto(tree, path, spawn_id)` (static, tanpa autoload) |
| `scenes/interiors/RuangTamu.tscn` + `scripts/world/interior.gd` | Interior rumah ketua; `ExitArea` di pintu → kembali ke kampung di depan pintu rumah ketua |
| `scenes/dev/RoomTest.tscn` | Scene uji aset ruangan |

### Spawn
- Tanpa `spawn_id` → `layout.spawn` (depan kantor, membelakangi kantor).
- `spawn_id` = id bangunan → di depan pintunya, membelakangi bangunan.
- `Player.respawn_position` diperbarui saat spawn (dipakai jika jatuh dari peta).

## Grafis & Pencahayaan

| File | Isi |
|---|---|
| `scenes/world/DayLighting.tscn` + `scripts/world/day_lighting.gd` | WorldEnvironment + matahari, dipakai **semua** scene (kampung, interior, dev). Preset grafis F9 |
| `assets/env/day_environment.tres` | Sky shader, ambient & refleksi dari langit, AgX, SSAO, SSR, (SSIL di Tinggi), glow, kabut, contrast/saturation |
| `assets/shaders/sky_day.gdshader` | Langit gradasi + awan noise + cakram matahari (hanya latar, tidak masuk radiance) |
| `assets/shaders/palette.gdshader` (`m_palette.tres`) | Albedo `palette.png` + PBR `palette_pbr.png` (R id pola, G roughness, B metallic), noise triplanar, pola genteng/seng/batu/kayu/plester, air beriak (lihat implementation/12) |
| `assets/shaders/grass.gdshader` + `scripts/world/grass_field.gd` | Rumput MultiMesh dari peta ASCII (±13k rumpun, chunk 8×8 sel), angin, translusen, tanpa bayangan |

### Matahari
- Arah diatur lewat `DayLighting.sun_rotation_deg` (default `(-52, -72, 0)`), **bukan** `Transform3D` di `.tscn`.
  > Pelajaran: `Transform3D(...)` di `.tscn` ditulis **per baris** (row-major). Menulis per kolom menghasilkan rotasi terbalik → matahari menyinari dari bawah horizon → tidak ada cahaya langsung & bayangan (bug "bayangan tidak sesuai").
- Energi 1.7, ambient langit 0.45, exposure 0.85. Bias 0.06 / normal bias 0.9 (tanpa acne di PSSM).

### Bayangan per mode kamera (`IsoCamera._configure_shadows`)
| Mode | Shadow mode | Max distance | Catatan |
|---|---|---|---|
| Isometrik | PSSM 2 split | `distance + zoom × 1.6` | split 1 = ruang kosong antara kamera & objek (`(distance − 0.9·zoom)/max`), split 2 = area terlihat |
| Orang ketiga | PSSM 4 split | 60 m | standar |

> Pelajaran: `SHADOW_ORTHOGONAL` **tidak menghasilkan bayangan sama sekali** dengan kamera ortografis di Godot 4.7.

Mode isometrik memakai salinan environment dengan latar warna polos (langit tidak cocok untuk kamera ortografis) dan tanpa kabut (jarak kamera ortografis selalu ±20 m → kabut hanya menutup layar rata).

### Kamera isometrik & latar
- `IsoCamera.distance` = 45 m (dulu 20). Kamera ortografis yang terlalu dekat memotong bukit latar di sisi kamera (near plane).
  > Pelajaran: jarak terlalu jauh (100 m) menurunkan presisi bayangan; bayangan jadi berbintik. 45 m = aman untuk zoom maks. 45.
- Mode isometrik mematikan fade bayangan (`directional_shadow_fade_start = 1.0`) karena area terlihat ada di ujung `max_distance`; mode orang ketiga 0.8.
- Kabut aerial perspective 0.7 (orang ketiga) membuat bukit & gunung memudar kebiruan.

### Rumput
- 11 helai per rumpun, tipis (1.6–2.8 cm), tinggi 10–34 cm, ±18% helai berujung kering.
- Warna berpetak dari noise ruang-dunia (`patch_scale`), angin dengan hembusan (gust).
- Sel `.` (tanah) kini berumput jarang + bercak tanah dari shader, bukan kotak tanah 2 m.

### Preset grafis (F9)
| Preset | Bayangan | SSAO | SSIL | SSR | PCSS | Rumput |
|---|---|---|---|---|---|---|
| Rendah | 2048, filter sangat rendah | – | – | – | – | – |
| **Sedang** (default) | 4096, filter rendah | medium | – | ✓ | – | ✓ |
| Tinggi | 8192, filter medium | high | ✓ | ✓ | ✓ | ✓ |

FPS (Intel UHD, 1280×720, setelah bangunan ber-bevel & berpola): isometrik ±60–90 / ±55–62 / ±32, orang ketiga ±100 / ±63 / ±35. Ukur ulang: `./dev.sh perf`.
> Angka di laptop ini berfluktuasi lebar antar-run (preset Rendah 52–109). Uji A/B: bevel 1 vs 2 segmen dan pola shader on/off **tidak** mengubah FPS secara berarti.
SDFGI dicoba dan **ditolak**: dengan kamera ortografis hasilnya terlalu terang/putih dan FPS turun ±35%.

## Collision & Undakan
- Semua props padat punya collision (`props.collide()` otomatis saat `props.COL` aktif): motor, kursi, pot, bangku, bale-bale, gawang.
- Permukaan pijak: teras + undakan rumah, lantai kantor & warung, pelataran + tangga masjid, kanstin, pagar jembatan.
- `Player._try_step_up()`: uji gerak naik → maju → turun (`PhysicsServer3D.body_test_motion`), naik otomatis ≤ `step_height` 0.35 m; `floor_snap_length` agar menempel saat turun.

## Test
- `tests/smoke_assets.gd`: glb peta, material, JSON (grid 40, pintu di dalam peta, tepat satu interior, semua tipe bangunan ada), semua scene bisa di-load.
- `tests/flow_interior.gd`: kampung → prompt di pintu rumah ketua → F → RuangTamu → keluar → kembali di depan pintu → **jalan naik ke teras (y = 0.26 m)**.
- `tests/capture_kampung.gd`: screenshot spawn, peta lebar, rumah ketua, **bayangan di dinding & tempat terbuka**, 2× orang ketiga.
- `tests/perf_presets.gd` (`./dev.sh perf`): FPS tiap preset × mode kamera.

## Rencana Lanjut
- Atap memudar (shader dither / `transparency`) untuk bangunan di antara kamera dan pemain.
- Siklus siang-malam: animasi `DayLighting.sun_rotation_deg` + warna/energi matahari + lampu jalan.
- `NavigationRegion3D` dari `Ground-col` + collision untuk NPC.
- Spawn NPC warga dari `buildings[type=rumah]` → `Borrower.house_id = id`.
