# Implementation — 07 Manajemen Usaha & Progression

## File
- `scripts/systems/finance_system.gd`
- `scripts/models/staff.gd`, `scripts/systems/staff_system.gd` (pasca-MVP)
- `scripts/resources/upgrade_def.gd` + `data/upgrades/*.tres`
- `scripts/systems/progression_system.gd`

## Finance
```gdscript
# GameState
var cash: int
var capital_loan: Dictionary   # {principal, weekly, remaining_weeks}
var ledger: Array[Dictionary]  # {day, kind, amount, ref}

# FinanceSystem
func add(kind: StringName, amount: int, ref: String = "") -> void   # semua mutasi kas lewat sini
func daily_summary(day: int) -> Dictionary
func pay_operational_costs() -> void   # bensin, gaji, sewa (tiap minggu)
func is_bankrupt() -> bool
```
`ledger` memudahkan laporan malam dan debugging. Perlu dipangkas (mis. simpan 8 minggu terakhir + ringkasan).

## Staff (pasca-MVP)
```gdscript
class_name Staff extends RefCounted
var id: String
var name: String
var honesty: float
var friendliness: float
var accuracy: float
var speed: int              # kelompok per hari
var weekly_salary: int
var assigned_group_ids: Array[String]
var level: int
```
`StaffSystem.run_assigned_meetings()` memanggil `CollectionSystem.simulate_meeting` dengan modifier stat staf dan resolusi otomatis (policy dipilih pemain: lunak/standar).

## Upgrade
```gdscript
class_name UpgradeDef extends Resource
@export var id: StringName
@export var category: StringName   # &"vehicle", &"office", &"bookkeeping", &"security"
@export var tier: int
@export var cost: int
@export var effects: Dictionary    # mis. {"move_speed": 1.5, "count_error": -0.5}
@export var requires: Array[StringName]
```
Efek dibaca lewat `GameState.get_modifier(key)` yang menjumlahkan semua upgrade aktif.

## Progression
`ProgressionSystem` mengecek syarat fase (jumlah kampung, kas, reputasi) setiap minggu → unlock fitur dan emit `phase_unlocked`.
