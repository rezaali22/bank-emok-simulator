# Analisa — 11 Save / Load

## Kebutuhan
- 3 slot manual + 1 slot autosave.
- Autosave tiap awal hari (setelah tidur).
- Save hanya di malam hari / saat rekap, supaya state simulasi konsisten (tidak di tengah kumpulan).
- Save harus kompatibel antarversi game (migrasi).

## Isi Save
- Meta: versi, tanggal real, hari in-game, seed RNG.
- State: kas, modal, kampung, nasabah, kelompok, pinjaman, staf, upgrade, reputasi, heat, event aktif.
- Posisi player tidak disimpan detail (mulai pagi di rumah/kantor).

## Risiko
| Risiko | Mitigasi |
|---|---|
| Save korup | Tulis ke file sementara lalu rename (atomic); simpan 1 backup |
| Struktur data berubah | `save_version` + fungsi migrasi berurutan |
