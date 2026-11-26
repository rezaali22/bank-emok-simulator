# Implementation — 10 UI & HUD

## File
- `assets/ui/theme.tres`, `assets/fonts/`
- `scenes/ui/HUD.tscn`
- `scenes/ui/DayTitleCard.tscn`
- `scenes/ui/LoanBook.tscn` (Buku Angsuran)
- `scenes/ui/SurveyPanel.tscn`, `LoanApplication.tscn`
- `scenes/ui/NightReport.tscn`
- `scenes/ui/Calendar.tscn`
- `scenes/ui/MainMenu.tscn`, `PauseMenu.tscn`, `Settings.tscn`
- `scenes/ui/Dialog.tscn` + `scripts/resources/dialog_def.gd`
- `scenes/ui/Tutorial.tscn`

## Struktur Scene Main
```
Main (Node)
├── World (SubViewport/Node3D → Village)
├── UI (CanvasLayer, layer 10)
│   ├── HUD
│   ├── Panels (Control)       # satu panel modal aktif
│   └── Notifications
└── Overlay (CanvasLayer, layer 20)  # title card, fade, tutorial
```

## Pola
- UI hanya **mendengar** `EventBus` dan memanggil method system; tidak mengubah `GameState` langsung.
- `UIRouter.open(panel_name, args)` mengelola stack panel + `TimeManager.push_ui_pause()`.
- Format rupiah: `Format.rupiah(12500) → "Rp12.500"` (util di `scripts/util/format.gd`).

## Title Card
`AnimationPlayer`: slide-in + scale bounce, tahan 2 detik, fade out. Teks `"DAY %d: %s"`, font tebal dengan outline.

## Dialog
`DialogDef` (Resource): daftar baris `{speaker, text, choices[]}`; cukup untuk tutorial & event. Pertimbangkan Dialogic 2 jika kebutuhan bertambah.

## Lokalisasi
Semua string lewat `tr()` + file CSV `locale/strings.csv` (id, en) sejak awal.
