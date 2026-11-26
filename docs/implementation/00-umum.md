# Implementation — 00 Umum (Arsitektur & Setup)

## Setup Proyek
- Godot 4.7.2 stable, renderer Forward+. `project.godot` sudah ada di root repo.
- Main scene sementara: `res://scenes/dev/RoomTest.tscn`.
- Input map: `move_forward/back/left/right` (WASD + panah), `sit_toggle` (C), `camera_rotate_left/right` (Q/E).
- `.gdignore` di `docs/`, `tools/`, `assets/blend/` agar Godot tidak mengimpor file di sana (terutama `.blend`, yang akan memicu importer Blender).
- Project settings:
  - `display/window/size`: 1920×1080, stretch `canvas_items`, aspect `expand`.
  - `rendering/anti_aliasing/quality/msaa_3d`: 4x.
  - Physics layers: `1 world`, `2 player`, `3 npc`, `4 interactable`.
  - `debug/gdscript/warnings/untyped_declaration`: warn.
- `.gitattributes`: aset biner ditandai `binary` (Git LFS belum dipakai).
- `.gitignore`: `.godot/`, `export/`, `*.blend1`, `__pycache__/`.

## Struktur Folder
```
bank-emok-simulator/
├── project.godot
├── docs/
├── tools/{blender,godot}/    # pipeline aset (lihat 12-pipeline-aset-3d)
├── assets/{models,materials,blend,textures,audio/{bgm,sfx},fonts,ui}/
├── data/{businesses,events,upgrades,villages}/   # Resource .tres
├── scenes/{main,world,characters,ui,minigames}/
├── scripts/
│   ├── autoload/
│   ├── models/      # data murni
│   ├── systems/     # logic murni (bisa di-test)
│   ├── resources/   # class_name untuk Resource def
│   └── ui/
└── tests/                    # GUT + smoke_assets.gd, capture_room.gd
```

## Arsitektur
Data dan logic (GDScript murni) dipisah dari presentasi (scene/node).

```
Input → Scene/UI ──signal──▶ Systems ──▶ GameState (model)
                                 │
                                 └──▶ EventBus ──▶ UI update
```

## Autoload
| Autoload | Tanggung jawab | Detail |
|---|---|---|
| `GameState` | Seluruh state run | Fitur 01–07 |
| `TimeManager` | Jam, fase, tick hari/minggu | [08-waktu](08-waktu.md) |
| `EventBus` | Signal global | Di bawah |
| `SaveManager` | Save/load JSON | [11-save-load](11-save-load.md) |
| `AudioManager` | BGM & SFX | — |
| `SceneRouter` | Transisi scene (fade) | — |

### EventBus (signal awal)
```gdscript
signal day_started(day: int)
signal phase_changed(phase: StringName)
signal week_started(week: int)
signal loan_disbursed(loan_id: String)
signal payment_received(loan_id: String, amount: int)
signal payment_missed(borrower_id: String, loan_id: String)
signal loan_defaulted(loan_id: String)
signal cash_changed(new_cash: int)
signal reputation_changed(village_id: String, value: float)
signal regulator_heat_changed(value: float)
signal economy_event_triggered(event_id: StringName)
```

### Urutan Tick Harian
`TimeManager.day_started` →
1. `EconomySystem.tick_day()`
2. `CompetitorSystem.tick_day()` (pasca-MVP)
3. `StaffSystem.run_assigned_meetings()` (pasca-MVP)
4. `ReputationSystem.decay_day()`
5. `SaveManager.autosave()`

Urutan dipanggil eksplisit oleh `GameController` (bukan lewat banyak listener) supaya deterministik.

## Testing
- **GUT** untuk `scripts/models` & `scripts/systems`.
- Sim headless: `godot --headless -s tests/sim_runner.gd -- --weeks=52 --seed=1` untuk balancing.

## Build
- Export preset: Linux/X11, Windows Desktop.
- Versi di `application/config/version`.

## Konvensi Kode
- Static typing wajib.
- `snake_case` file/fungsi, `PascalCase` `class_name` & scene.
- Signal bentuk lampau (`loan_disbursed`).
- Uang disimpan sebagai `int` rupiah, tidak pakai float.
- RNG lewat `GameState.rng` (`RandomNumberGenerator` ber-seed), jangan `randi()` global.
