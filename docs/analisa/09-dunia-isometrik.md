# Analisa — 09 Dunia Isometrik

## Tujuan
Meniru nuansa referensi: kampung Indonesia sebagai diorama 3D low-poly yang hangat dan hidup, bisa dijelajahi bebas (open world).

## Peta Open World: Kampung Sukamaju

![Overview](../images/models/kampung_overview.png)

### Skala
| | Nilai | Alasan |
|---|---|---|
| Grid | **40 × 40 sel** | Permintaan desain; mudah diedit sebagai teks |
| Ukuran sel | **2 m** → peta 80 × 80 m | Rumah 6×6 m = 3×3 sel, jalan desa 4 m = 2 sel, gang 2 m = 1 sel |
| Waktu jalan kaki menyeberang | ±55 detik (1.5 m/s) | Cukup luas untuk eksplorasi, tidak melelahkan |

Ukuran sel cukup diubah di satu konstanta (`CELL`) jika skala perlu disesuaikan.

### Zona
| Zona | Isi | Fungsi gameplay |
|---|---|---|
| Permukiman barat | ±30 rumah warga rapat, gang paving, jalan setapak tanah | Sumber nasabah, lokasi survei |
| Pusat (perempatan) | Kantor Bank Emok, warung, masjid, pos ronda | Hub pemain: spawn, interaksi sosial |
| Timur jalan | Rumah tepi jalan, kebun pisang & kelapa, lapangan bola | Ruang terbuka, event warga |
| Sungai + sawah timur | Kali, jembatan, petak sawah (padi hijau / menguning), orang-orangan sawah | Nuansa agraris; dipakai event panen/paceklik ([04](04-ekonomi-event.md)) |
| Gerbang selatan | Gapura merah-putih "SELAMAT DATANG / KP. SUKAMAJU" | Pintu masuk peta (sisi kamera) |

### Ciri Kampung yang Dimasukkan
- Rumah genteng limasan/pelana, teras bertiang, pagar besi + tembok rendah, jemuran di pagar, motor di teras, kursi plastik, pot bunga.
- Jalan aspal dengan **kanstin hitam-putih** (seperti referensi) dan marka putus-putus.
- Tiang listrik beton dengan kabel menjuntai di sepanjang jalan.
- Warung kelontong: rak barang, toples kerupuk, **renteng sachet**, kulkas minuman, bale-bale.
- Masjid beratap tumpang hijau + menara; pintu menghadap timur (kiblat di barat).

### Bangunan & Interaksi
| Bangunan | Jumlah | Interaksi saat ini |
|---|---|---|
| Rumah warga | 34 | Nama pemilik ("Rumah Bu Euis", …), siap dipetakan ke `Borrower.house_id` |
| Rumah ketua | 1 | **Bisa dimasuki** → ruang tamu (lokasi kumpulan) |
| Kantor Bank Emok | 1 | Titik spawn pemain |
| Warung, masjid, pos ronda | 1 masing-masing | Nama + "segera hadir" |

## Arah Visual
Dua referensi dipadukan:
1. **Warung Life Simulator**: diorama isometrik, low-poly hangat (bentuk & kamera default).
2. **Simulator modern orang ketiga** (gambar "10 Game Simulator Terbaik"): cahaya siang natural, bayangan tajam, langit biru berawan, rumput lebat, pantulan (tone & grafik).

Hasil: model tetap low-poly (pipeline procedural), tetapi pencahayaan & material PBR membuatnya terasa "nyata":
- Matahari dari barat-barat daya 52° → bayangan jatuh ke kanan-bawah layar isometrik (selalu terlihat, menyambung dari kaki).
- Tonemapping AgX, SSAO, SSR (kaca, air, logam memantul), glow halus, kabut atmosfer (mode orang ketiga).
- Rumput 3D bergoyang, air beriak, variasi noise pada permukaan agar tidak flat.

![TPS](../images/godot_kampung_tps_kantor.png)

## Kamera
- **Isometrik** (default): ortografis, mengikuti player, zoom 4–45, putar 90° (Q/E).
- **Orang ketiga** (toggle V): perspektif di belakang pemain, putar dengan klik kanan + geser, kamera maju jika terhalang dinding.

## Collision
Aturan: **semua yang terlihat padat harus padat** (sama dengan visual), dan permukaan yang bisa dipijak (teras, lantai kantor/warung, pelataran masjid, kanstin) punya collision setinggi visualnya. Pemain bisa menaiki undakan ≤ 0.35 m otomatis.

## Karakter
- Player: **petugas perempuan** (hijab + khimar, tunik hijau toska, celana panjang, tas selempang). Model patokan: `assets/models/characters/woman.glb`.
- Warga: ibu-ibu (kerudung beragam warna), bapak-bapak, anak-anak; variasi warna dari rig & proporsi yang sama.
- Animasi: idle, jalan, duduk emok (sudah ada); ngobrol, hitung uang (belum).

## Interior
- Interior ditampilkan sebagai diorama potong (dinding belakang dan kiri saja), di scene terpisah.
- Interior pertama: ruang tamu rumah ketua (`room_ruang_tamu.glb`). Lihat [12-pipeline-aset-3d](12-pipeline-aset-3d.md).

## Masalah yang Diketahui
- Atap rumah bisa menutupi pemain saat berada di belakang bangunan → perlu atap/dinding memudar di dekat pemain.
- Belum ada NPC; kampung masih sepi.
- Performa di GPU terintegrasi (Intel UHD): isometrik ±55 FPS (preset Sedang). Perlu LOD/culling bayangan jika peta membesar.
