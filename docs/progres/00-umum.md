# Progres — 00 Umum

Ref: [analisa](../analisa/00-umum.md) · [implementation](../implementation/00-umum.md) · [todo](../todo/00-umum.md)

## Status Semua Fitur

| # | Fitur | Analisa | Implementasi | Status |
|---|---|---|---|---|
| 00 | Umum (setup & arsitektur) | ✅ | 🟡 | 🟡 |
| 01 | Nasabah & Kelompok | ✅ | ⬜ | ⬜ |
| 02 | Pinjaman | ✅ | ⬜ | ⬜ |
| 03 | Penagihan (Kumpulan) | ✅ | ⬜ | ⬜ |
| 04 | Ekonomi Warga & Event | ✅ | ⬜ | ⬜ |
| 05 | Reputasi & Regulasi | ✅ | ⬜ | ⬜ |
| 06 | Pesaing | ✅ | ⬜ | ⬜ |
| 07 | Manajemen Usaha | ✅ | ⬜ | ⬜ |
| 08 | Waktu & Siklus Hari | ✅ | ⬜ | ⬜ |
| 09 | Dunia Isometrik | ✅ | 🟡 | 🟡 |
| 10 | UI & HUD | ✅ | ⬜ | ⬜ |
| 11 | Save / Load | ✅ | ⬜ | ⬜ |
| 12 | Pipeline Aset 3D | ✅ | ✅ | 🟡 |

Legenda: ✅ selesai · 🟡 berjalan · ⬜ belum

**Milestone aktif**: M0 — Setup

## Log

### 2026-11-26 (5)
- Bangunan dibuat halus & lebih realistis (bevel, atap bertebal, kusen, pola genteng/batu/kayu di shader). Detail: [progres/09](09-dunia-isometrik.md).

### 2026-11-26 (4)
- Bayangan & collision diperbaiki; grafis ke arah realistis (PBR, langit, rumput 3D), kamera orang ketiga (V), preset grafis (F9). Detail: [progres/09](09-dunia-isometrik.md).
- `./dev.sh perf` untuk ukur FPS.

### 2026-11-26 (3)
- Peta open world 40×40 **Kampung Sukamaju** jadi main scene (lihat [progres/09](09-dunia-isometrik.md)).
- `./dev.sh test` kini menjalankan smoke test + uji alur masuk/keluar rumah.

### 2026-11-26 (2)
- Tech stack ditetapkan: Godot 4.7.2 + model 3D procedural dari Python di Blender 5.3.
- Proyek Godot dibuat: `project.godot`, input map, physics layers, `.gitignore`, `.gitattributes`, `.gdignore`.
- Fitur baru **12 Pipeline Aset 3D**: karakter utama perempuan + ruangan patokan (lihat [progres/12](12-pipeline-aset-3d.md)).
- Scene uji `scenes/dev/RoomTest.tscn` bisa dimainkan (jalan, duduk emok, zoom, putar kamera).
- Berikutnya: sisa M0 (autoload, EventBus, GUT), lalu toon shader.

### 2026-11-26
- Draft dokumentasi awal dibuat, lalu dipecah per fitur: `analisa/`, `implementation/`, `todo/`, `progres/`.
