# TODO — 09 Dunia Isometrik

Ref: [analisa](../analisa/09-dunia-isometrik.md) · [implementation](../implementation/09-dunia-isometrik.md) · [progres](../progres/09-dunia-isometrik.md)

## Selesai
- [x] [M2] `IsoCamera` (ortho, follow, zoom, putar Q/E, `snap()`)
- [x] [M2] Player: WASD relatif kamera + animasi Idle/Walk/Sit_Emok
- [x] [M2] Interior patokan (ruang tamu) + collision dari hint nama
- [x] [M2] Peta open world 40×40 (Kampung Sukamaju) dari file ASCII
- [x] [M2] Bangunan procedural: rumah (variasi), rumah ketua, kantor, warung, masjid, pos ronda, gapura, lapangan
- [x] [M2] Jalan (marka, kanstin), tiang listrik + kabel, sungai + jembatan, sawah, pohon/kelapa/pisang
- [x] [M2] Layout JSON (pintu, spawn) + `Interactable` di tiap pintu + prompt
- [x] [M2] Masuk/keluar interior rumah ketua (`SceneRouter`)
- [x] [M2] Test alur `flow_interior.gd`
- [x] [M2] Collision = visual (teras, lantai, props) + step-up undakan
- [x] [M2] Perbaiki bayangan (arah matahari, mode bayangan per kamera)
- [x] [M2] Grafis realistis: PBR palet, langit berawan, rumput 3D, air beriak, AgX/SSAO/SSR
- [x] [M2] Kamera orang ketiga (V) + preset grafis (F9)
- [x] [M2] Bangunan halus & realistis: bevel semua tepi, atap bertebal + plafon + nok, kusen/ambang jendela, gorden, parabola, pola genteng/batu/kayu/plester

## Berikutnya
- [ ] [M2] Atap/dinding memudar saat menutupi pemain
- [x] [M2] Pohon, semak, kelapa, pisang halus (blob + daun melengkung); latar bukit/hutan/gunung di luar peta
- [ ] [M2] `NavigationRegion3D` bake untuk NPC
- [ ] [M2] NPC warga berjalan sesuai fase hari (spawn dari rumah di layout)
- [ ] [M2] ~~Toon shader + outline~~ → diganti arah visual realistis (PBR); pertimbangkan outline tipis saja jika perlu
- [ ] [M2] Siang-malam: putar `sun_rotation_deg`, warna langit, lampu jalan & teras menyala
- [ ] [M2] Optimasi isometrik di GPU terintegrasi (LOD bangunan jauh, batasi caster bayangan)
- [ ] [M2] Player: klik-untuk-jalan (raycast + NavigationAgent3D)
- [ ] [M3] Interior kantor Bank Emok & warung
- [ ] [M3] Minimap dari file ASCII
- [ ] [M3] Transisi fade saat pindah scene
- [ ] [Pasca] Peta kampung kedua (tinggal buat file ASCII baru)
- [ ] [Pasca] Motor sebagai kendaraan pemain
