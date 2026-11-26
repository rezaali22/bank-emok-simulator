# Analisa — 00 Umum

## Konsep

**Bank Emok Simulator** adalah game simulasi manajemen bertema Indonesia. Pemain berperan sebagai pendiri lembaga pinjaman kelompok skala kampung ("bank emok"), yaitu pinjaman tanpa agunan untuk kelompok ibu-ibu yang berkumpul duduk *emok* (bersila, bahasa Sunda) saat pencairan dan setoran mingguan.

Pemain mulai dari modal kecil, satu motor, dan satu kampung. Tujuannya membangun usaha pinjaman yang **sehat dan berkelanjutan**: menyalurkan pinjaman, menagih cicilan mingguan, menjaga kepercayaan warga, lalu berkembang ke kampung lain. Risikonya: kredit macet, pesaing (rentenir, pinjol), dan regulasi.

Tagline kerja: *"Day 1: Buka Kantor"*.

## Referensi: Warung Life Simulator

| Aspek | Di referensi | Adaptasi |
|---|---|---|
| Kamera | Isometrik / 3/4 top-down, diorama | Sama, kampung sebagai diorama |
| Gaya visual | Low-poly stylized, warna hangat | Sama (genteng merah, hijau tanaman, tembok krem) |
| Setting | Jalan kampung, warung, masjid | Gang kampung, rumah warga, pos ronda, kantor kecil |
| Struktur waktu | Per hari ("Day 1: Buka Warung") | Per hari, dengan siklus kumpulan mingguan |
| Loop | Stok → jual → untung → upgrade | Salurkan → tagih → untung → upgrade |
| Karakter | Avatar pemilik yang bisa jalan | Avatar petugas lapangan (jalan / motor) |

## Target Pemain & Platform

- **Target**: pemain casual sampai midcore di Indonesia, penyuka simulator lokal, konten kreator.
- **Platform**: PC (Windows/Linux) via Steam / itch.io. Android setelah MVP.
- **Bahasa**: Indonesia (utama), Inggris (sekunder).

## Core Loop Harian

```
Pagi   : cek kas & laporan → rencanakan rute
Siang  : datangi kumpulan (pencairan / setoran)
Sore   : survei calon nasabah, bentuk kelompok baru
Malam  : rekap kas, upgrade → tidur
```

Detail per sistem ada di file analisa fitur 01–11.

## Tech Stack

- **Engine**: Godot 4.7.2 stable, renderer Forward+ (Mobile untuk port Android).
- **Bahasa**: GDScript (tanpa C#, supaya export web/Android mudah).
- **Aset 3D**: dibuat **procedural dengan Python di Blender 5.3**, lalu diekspor ke glTF (`.glb`). Satu palet warna dan satu material untuk semua aset. Detail: [12-pipeline-aset-3d](12-pipeline-aset-3d.md).
- **Data**: `Resource` (`.tres`) untuk definisi statis; save game JSON.
- **VCS**: Git (aset biner masih kecil; Git LFS jika nanti membesar).

## Risiko Desain Umum

| Risiko | Mitigasi |
|---|---|
| Tema sensitif (pinjaman predatoris, jerat utang) | Insentif mendorong praktik sehat; praktik buruk ada konsekuensinya; disclaimer edukatif |
| Ekonomi terlalu rumit untuk casual | Tutorial bertahap, angka disederhanakan, ringkasan harian |
| Loop monoton | Event acak, cerita nasabah, ekspansi kampung |
| Scope 3D besar untuk solo dev | MVP 1 kampung, aset modular CC0 |
| Nama "Bank Emok" | Istilah umum; hindari nama lembaga nyata |

## Definisi MVP

Pemain bisa:
1. Memulai hari 1 di satu kampung isometrik dengan avatar yang bisa jalan.
2. Membentuk minimal 1 kelompok dan mencairkan pinjaman.
3. Menjalani siklus harian/mingguan dengan kumpulan & setoran.
4. Melihat kas, NPL, dan reputasi di HUD dan laporan harian.
5. Menghadapi nasabah telat bayar dan memilih respons.
6. Save/load.
