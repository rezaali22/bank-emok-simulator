# Implementation — 04 Ekonomi Warga & Event

## File
- `scripts/systems/economy_system.gd`
- `scripts/resources/event_def.gd` + `data/events/*.tres`
- `scripts/models/village.gd` (field ekonomi)

## Resource
```gdscript
class_name EventDef extends Resource
@export var id: StringName
@export var title: String
@export var description: String
@export var kind: StringName           # &"calendar", &"seasonal", &"random_village", &"random_borrower"
@export var trigger_week: int = -1     # untuk calendar (0..51)
@export var chance_per_week: float     # untuk random
@export var duration_weeks: int
@export var income_mult: float = 1.0
@export var need_mult: float = 1.0     # kebutuhan pokok
@export var loan_demand_mult: float = 1.0
@export var village_profiles: Array[StringName]   # kosong = semua
```

## Village
```gdscript
var economy_index: float = 1.0
var profile: StringName            # &"agraris", &"pinggir_kota", &"pesisir"
var active_events: Array[Dictionary]  # {event_id, ends_week, target_borrower_id?}
```

## EconomySystem
```gdscript
func tick_week(week: int) -> void      # cek trigger event, kedaluwarsa event
func tick_day(day: int) -> void        # drift kecil economy_index
func income_mult(b: Borrower) -> float # village.economy_index * Π event.income_mult * business sensitivity
func need_mult(b: Borrower) -> float
func upcoming_events(weeks_ahead: int) -> Array[Dictionary]   # untuk kalender UI
```

## Test
- Event kalender aktif tepat di `trigger_week` dan berakhir setelah `duration_weeks`.
- `income_mult` mengalikan semua event aktif dengan benar.
