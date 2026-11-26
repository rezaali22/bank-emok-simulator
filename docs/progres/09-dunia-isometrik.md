# Progres — 09 Dunia Isometrik

Ref: [analisa](../analisa/09-dunia-isometrik.md) · [implementation](../implementation/09-dunia-isometrik.md) · [todo](../todo/09-dunia-isometrik.md)

**Status**: 🟡 Open world kampung bisa dijelajahi; NPC & navigasi belum

## Log

### 2026-11-26 (5) — Bangunan halus & realistis
Permintaan: bangunan jangan terlalu tajam, lebih halus, lebih realistis.
- **Bevel** semua tepi (modifier Bevel + *harden normals*, 2 segmen): bangunan 4.5 cm, kanstin 2 cm, furnitur interior 1.5 cm.
- **Atap** jadi slab bertebal: plafon di bawah (terlihat dari teras), lisplang keliling, nok di punggung & jurai. Atap seng kantor juga slab.
- **Jendela/pintu**: kusen bingkai, kaca & daun pintu mundur 5 cm, ambang jendela, ventilasi berkisi, gorden warna acak; parabola di ±30% rumah.
- **Pola permukaan di shader** (id di kanal R `palette_pbr`): genteng, seng gelombang, pasangan batu pondasi, paving, serat kayu/bambu, noda tanah di kaki dinding.
- Warna kaca digelapkan (kaca sungguhan tampak gelap + memantulkan langit). Tiang listrik & batu kali pindah ke warna `grey` (tanpa pola bata).
- Test: `SMOKE OK`, `FLOW OK`. FPS: lihat implementation/09 (tidak ada penurunan yang bisa dikaitkan ke bevel/pola).

| Isometrik | Dekat |
|---|---|
| ![iso](../images/godot_kampung_rumah_ketua.png) | ![wall](../images/godot_shadow_wall.png) |

### 2026-11-26 (4) — Bayangan, collision, grafis realistis
Laporan: (1) bayangan tidak sesuai & collision tidak sama dengan visual, (2) tone/grafik ingin seperti game simulator modern.

Akar masalah bayangan (berlapis):
1. **Rotasi matahari terbalik**: `Transform3D` di `.tscn` ditulis per kolom padahal formatnya per baris → matahari menyinari dari bawah horizon. Tidak ada cahaya langsung, hanya ambient biru → bayangan "melayang" di dinding, warna pucat. Sekarang diatur lewat `sun_rotation_deg`.
2. **`SHADOW_ORTHOGONAL` tidak berfungsi** dengan kamera ortografis (Godot 4.7) → isometrik memakai PSSM 2 split yang dihitung dari jarak & zoom kamera.
3. Arah matahari dipilih agar bayangan jatuh ke kanan-bawah layar (sebelumnya searah pandangan kamera → bayangan tertutup objek).
4. Bias dinaikkan (acne di mode orang ketiga hilang).

Collision: teras, lantai kantor/warung, pelataran masjid, kanstin, pagar jembatan, motor, kursi, pot, bangku, gawang kini padat; pemain naik undakan otomatis (test: naik teras ke y = 0.26 m).

Grafis: palet PBR, shader noise + air beriak, langit berawan, rumput 3D (±13k rumpun), AgX + SSAO + SSR + glow + kabut; kamera orang ketiga (V); preset grafis F9. SDFGI dicoba lalu ditolak (terlalu terang dengan kamera ortografis, FPS −35%).

| Bayangan menyambung dari kaki | Orang ketiga |
|---|---|
| ![open](../images/godot_shadow_open.png) | ![tps](../images/godot_kampung_tps_masjid.png) |
| ![wide](../images/godot_kampung_wide.png) | ![room](../images/godot_room_test_idle.png) |

### 2026-11-26 (3) — Peta open world 40×40
- Peta **Kampung Sukamaju** (`data/maps/kampung_sukamaju.txt`): 40×40 sel × 2 m = 80×80 m.
- Builder Blender `build_map_kampung.py` + modul baru `bemok/props.py` & `bemok/buildings.py`.
- Hasil: 42 bangunan (34 rumah, rumah ketua, kantor, warung, masjid, pos ronda, gapura, lapangan), ±84k vertex, glb ±8 MB.
- Perbaikan saat iterasi:
  - Rumah baris utara awalnya menempel tetangga → disisipkan jalan setapak (`_`) di antara baris rumah.
  - Teks 3D membawa UV layer kedua → bangunan bertulisan tampil hijau polos → UV teks dibuang sebelum digabung.
  - Kantor awalnya menghadap gang (utara) → bobot skor jalan aspal dinaikkan + blok kantor digeser ke perempatan.
- Godot: `Kampung.tscn` jadi main scene; interaksi pintu (F), masuk/keluar rumah ketua → ruang tamu.
- Test: `SMOKE OK`, `FLOW OK`.

| | |
|---|---|
| ![spawn](../images/godot_kampung_spawn.png) | ![wide](../images/godot_kampung_wide.png) |
| ![pusat](../images/models/kampung_pusat.png) | ![ketua](../images/godot_kampung_rumah_ketua.png) |

### 2026-11-26 (2)
- `IsoCamera` (ortho 35°/45°, follow, zoom scroll, putar Q/E) dan `Player` (WASD relatif kamera, Idle/Walk/Sit_Emok, toggle duduk C).
- Scene uji `scenes/dev/RoomTest.tscn` di ruang tamu patokan; collision lantai, dinding, dan furnitur berfungsi.

### 2026-11-26
- Analisa & rancangan implementasi selesai (draft).
