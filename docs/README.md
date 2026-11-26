# Dokumentasi — Bank Emok Simulator

Dokumentasi dipisah per **jenis** (folder) dan per **fitur** (file). Nama file sama di tiap folder, jadi satu fitur bisa dilacak dari analisa → implementasi → todo → progres.

```
docs/
├── analisa/          # desain & alasan (apa dan kenapa)
├── implementation/   # rancangan teknis Godot (bagaimana)
├── todo/             # daftar tugas per fitur
├── progres/          # log progres per fitur
└── images/           # preview model & screenshot
```

## Tech Stack Singkat
- **Engine**: Godot 4.7.2 (GDScript, Forward+)
- **Model 3D**: dibuat dengan Python di Blender 5.3 (`tools/blender/`), diekspor ke `.glb`. Lihat [12-pipeline-aset-3d](implementation/12-pipeline-aset-3d.md).

## Daftar Fitur

| # | Fitur | Analisa | Implementation | Todo | Progres |
|---|---|---|---|---|---|
| 00 | Umum (konsep, arsitektur, setup) | [📄](analisa/00-umum.md) | [📄](implementation/00-umum.md) | [📄](todo/00-umum.md) | [📄](progres/00-umum.md) |
| 01 | Nasabah & Kelompok | [📄](analisa/01-nasabah-kelompok.md) | [📄](implementation/01-nasabah-kelompok.md) | [📄](todo/01-nasabah-kelompok.md) | [📄](progres/01-nasabah-kelompok.md) |
| 02 | Pinjaman | [📄](analisa/02-pinjaman.md) | [📄](implementation/02-pinjaman.md) | [📄](todo/02-pinjaman.md) | [📄](progres/02-pinjaman.md) |
| 03 | Penagihan (Kumpulan) | [📄](analisa/03-penagihan.md) | [📄](implementation/03-penagihan.md) | [📄](todo/03-penagihan.md) | [📄](progres/03-penagihan.md) |
| 04 | Ekonomi Warga & Event | [📄](analisa/04-ekonomi-event.md) | [📄](implementation/04-ekonomi-event.md) | [📄](todo/04-ekonomi-event.md) | [📄](progres/04-ekonomi-event.md) |
| 05 | Reputasi & Regulasi | [📄](analisa/05-reputasi-regulasi.md) | [📄](implementation/05-reputasi-regulasi.md) | [📄](todo/05-reputasi-regulasi.md) | [📄](progres/05-reputasi-regulasi.md) |
| 06 | Pesaing | [📄](analisa/06-pesaing.md) | [📄](implementation/06-pesaing.md) | [📄](todo/06-pesaing.md) | [📄](progres/06-pesaing.md) |
| 07 | Manajemen Usaha & Progression | [📄](analisa/07-manajemen-usaha.md) | [📄](implementation/07-manajemen-usaha.md) | [📄](todo/07-manajemen-usaha.md) | [📄](progres/07-manajemen-usaha.md) |
| 08 | Waktu & Siklus Hari | [📄](analisa/08-waktu.md) | [📄](implementation/08-waktu.md) | [📄](todo/08-waktu.md) | [📄](progres/08-waktu.md) |
| 09 | Dunia Isometrik | [📄](analisa/09-dunia-isometrik.md) | [📄](implementation/09-dunia-isometrik.md) | [📄](todo/09-dunia-isometrik.md) | [📄](progres/09-dunia-isometrik.md) |
| 10 | UI & HUD | [📄](analisa/10-ui-hud.md) | [📄](implementation/10-ui-hud.md) | [📄](todo/10-ui-hud.md) | [📄](progres/10-ui-hud.md) |
| 11 | Save / Load | [📄](analisa/11-save-load.md) | [📄](implementation/11-save-load.md) | [📄](todo/11-save-load.md) | [📄](progres/11-save-load.md) |
| 12 | Pipeline Aset 3D (patokan gaya) | [📄](analisa/12-pipeline-aset-3d.md) | [📄](implementation/12-pipeline-aset-3d.md) | [📄](todo/12-pipeline-aset-3d.md) | [📄](progres/12-pipeline-aset-3d.md) |

## Milestone

| Milestone | Isi | Fitur terkait |
|---|---|---|
| M0 — Setup | Proyek Godot, struktur, pipeline aset, autoload, GUT | 00, 12 |
| M1 — Core Logic | Model & system tanpa visual + test | 01, 02, 03, 04, 05, 08 |
| M2 — Dunia | Kampung isometrik, player, NPC, siang-malam | 08, 09, 12 |
| M3 — UI & Loop | HUD, kumpulan, laporan, tutorial | 03, 10 |
| M4 — MVP | Save/load, menu, audio, export | 00, 11 |
| Pasca-MVP | Pesaing, staf, ekspansi, legalisasi | 05, 06, 07 |

Tiap item todo diberi tag milestone, misal `[M1]`.

## Konvensi
- Selesai satu tugas → centang di `todo/<fitur>.md` → tambah entri di `progres/<fitur>.md`.
- Status ringkas semua fitur ada di [progres/00-umum.md](progres/00-umum.md).
