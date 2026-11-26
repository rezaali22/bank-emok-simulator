# Implementation — 08 Waktu & Siklus Hari

## File
- `scripts/autoload/time_manager.gd`
- `scripts/main/game_controller.gd` (orkestrasi tick)

## TimeManager
```gdscript
extends Node

const DAY_START := 6 * 60      # menit
const DAY_END := 22 * 60
@export var real_seconds_per_game_minute := 0.75

var day: int = 1
var minute: int = DAY_START
var speed: int = 1             # 0 pause, 1, 2, 3
var paused_by_ui: int = 0      # counter; >0 = pause

func _process(delta: float) -> void   # akumulasi → advance(minutes)
func advance(minutes: int) -> void    # emit phase_changed saat lewat batas fase
func spend(minutes: int) -> bool      # untuk aksi (survei, kumpulan); false jika melewati DAY_END
func skip_to(target_minute: int) -> void
func end_day() -> void                # → GameController.run_night()
func weekday() -> int                 # (day - 1) % 7, 0=Senin
func week() -> int                    # (day - 1) / 7
func phase() -> StringName            # &"pagi", &"siang", &"sore", &"malam"
func push_ui_pause() / pop_ui_pause()
```

## GameController
```gdscript
func start_day() -> void   # tick system (lihat 00-umum), show title card, autosave
func run_night() -> void   # laporan malam → tunggu konfirmasi → day++ → start_day()
```

## Lighting
`DayNightCycle.gd` di scene Village membaca `TimeManager.minute`, lalu interpolasi `Gradient` untuk warna `DirectionalLight3D` & `ProceduralSkyMaterial`, plus rotasi matahari. Lampu jalan menyala di fase malam.

## Test
- `advance` melintasi fase memancarkan `phase_changed` tepat sekali.
- `weekday`/`week` benar untuk day 1, 7, 8, 365.
