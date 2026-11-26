# Analisa — 12 Pipeline Aset 3D (Patokan Gaya)

## Tujuan
Semua model 3D dibuat **dari kode Python di Blender** (procedural), supaya:
- bisa direproduksi dan di-review lewat git diff
- gaya, skala, dan warna konsisten di semua aset
- mudah membuat variasi (warna hijab, ukuran ruangan, dll) dengan mengubah parameter

Dua aset pertama menjadi **patokan**:

| Aset | Fungsi patokan | Preview |
|---|---|---|
| `woman.glb`: karakter utama (petugas perempuan) | Proporsi karakter, rig, animasi, wajah | `docs/images/models/woman_*.png` |
| `room_ruang_tamu.glb`: ruang tamu ketua kelompok | Skala ruangan, dinding, furnitur, collision | `docs/images/models/room_ruang_tamu*.png` |

![Ruang tamu + karakter](../images/models/room_ruang_tamu_scale.png)

## Gaya Visual
- Low-poly, warna hangat, diarahkan ke **semi-realistis** (PBR, pencahayaan siang).
- Bentuk dari primitif sederhana (box, sphere, loft); tanpa tekstur gambar. Detail permukaan (genteng, batu, serat kayu, noda dinding) dibuat **procedural di shader**.
- **Tidak ada tepi tajam 90°** pada bangunan, furnitur & karakter: semua tepi di-bevel (bangunan s.d. 9 cm, furnitur 1–2 cm).
- Vegetasi organik: tajuk = gumpalan smooth, daun = permukaan melengkung; tidak ada bola faceted / balok daun.
- Referensi nada visual: game simulator semi-realistis (cahaya hangat, bayangan kebiruan, kabut jarak jauh, latar bukit).
- Shading: organik (kepala, kain, badan) memakai smooth; benda keras ber-bevel dengan *harden normals*.
- Atap selalu punya tebal (lisplang), plafon di bawahnya, dan bubungan; jendela & pintu punya kusen, kaca/daun pintu menjorok ke dalam.

## Aturan Umum
| Aturan | Nilai |
|---|---|
| Satuan | 1 unit = 1 meter |
| Arah depan model | -Y di Blender = +Z di Godot (`Vector3.MODEL_FRONT`) |
| Pivot | Di lantai (z = 0), tengah alas objek |
| Warna | Hanya dari palet global (`palette.png`, 8×8 sel), satu material `M_Palette` |
| PBR | Per warna palet di `palette.PBR` → `palette_pbr.png` (roughness, metallic, penanda air) |
| Collision | Semua yang terlihat padat harus padat; permukaan pijak ≤ 0.35 m per undakan |
| Kamera acuan | Ortografis, pitch 35°, yaw 45° |
| Budget poly | Karakter ≤ 3k vertex; furnitur ≤ 500 vertex; ruangan ≤ 10k vertex |

## Patokan Karakter
| Ukuran | Nilai |
|---|---|
| Tinggi total (dengan hijab) | ±1.70 m (badan 1.62 m) |
| Pinggul / lutut / pergelangan kaki | 0.88 / 0.47 / 0.08 m |
| Bahu (lebar) | 0.38 m |
| Kepala | ellipsoid ±0.21 × 0.25 m (sedikit besar, stylized) |
| Rig | 18 tulang (root, hips, spine, chest, neck, head, lengan & kaki L/R) |
| Skinning | Rigid (tiap bagian 100% ke satu tulang) |
| Animasi wajib | `Idle`, `Walk` (±1.22 m/s), `Sit_Emok` (duduk bersila) |

Penampilan karakter utama: hijab + khimar merah muda, tunik hijau toska (warna "seragam" Bank Emok), celana panjang navy, sepatu flat, tas selempang kulit, wajah kartun dengan pipi merona.

NPC warga nanti memakai **rig dan proporsi yang sama** (cukup ganti warna/aksesori), supaya semua animasi bisa dipakai bersama.

## Patokan Lingkungan
| Elemen | Nilai |
|---|---|
| Grid lantai | 0.5 m (keramik 2 warna, nat 2 cm) |
| Tinggi dinding | 2.8 m, tebal 0.15 m |
| Lambri (cat bawah) | 0–1.0 m, warna lebih gelap |
| Pintu | lubang 0.9 × 2.1 m |
| Jendela | ambang 0.9 m, tinggi 1.2 m |
| Diorama | Hanya dinding belakang (+Y) dan kiri (-X); tepi atas dinding diberi warna gelap |
| Tinggi duduk kursi / meja lesehan | 0.45 m / 0.34 m |

## Patokan Eksterior (dari peta kampung)
| Elemen | Nilai |
|---|---|
| Sel peta | 2 m |
| Rumah warga | kavling 3×3 / 3×4 / 4×3 sel; dinding 3.0 m; teras 1.5 m; pagar 1.1 m |
| Atap | limasan atau pelana, tinggi bubungan ±1.5 m, overhang 0.5 m |
| Jalan desa | 4 m (2 sel) aspal + kanstin 0.12 m hitam-putih |
| Gang / setapak | 2 m paving / tanah |
| Tiang listrik | 7 m, jarak ±8 m |
| Pohon | rindang 3–4 m, kelapa 5–6.5 m |

## Collision (hint nama Godot)
| Suffix nama objek | Hasil di Godot |
|---|---|
| `-col` | StaticBody3D + trimesh (lantai, dinding) |
| `-convcol` | StaticBody3D + convex hull (furnitur) |
| `-colonly` | Collision saja tanpa visual (peta: satu mesh gabungan kotak collision) |
| tanpa suffix | Visual saja (tikar, dekorasi, barang di meja) |

## Keputusan
- **Bukan aset CC0**: semua aset procedural sejak awal, agar gaya konsisten. Aset CC0 hanya untuk referensi.
- **Satu palet tekstur**: satu material untuk seluruh game sehingga toon shader cukup dipasang di satu file.
- **Rigid skinning**: cocok untuk gaya low-poly, tanpa perlu weight painting manual. Jika nanti butuh deformasi halus (mis. ekspresi wajah), pertimbangkan blend shape.
