# Implementation — 01 Nasabah & Kelompok

## File
- `scripts/models/borrower.gd`
- `scripts/models/loan_group.gd`
- `scripts/models/village.gd`
- `scripts/resources/business_def.gd` + `data/businesses/*.tres`
- `scripts/systems/recruitment_system.gd`
- `scenes/characters/Villager.tscn`

## Model
```gdscript
class_name Borrower extends RefCounted
var id: String
var name: String
var village_id: String
var house_id: String            # node di Village.tscn
var business_id: StringName     # -> BusinessDef
var base_weekly_income: int
var traits: Array[StringName]   # &"jujur", &"pelupa", &"gali_lubang", &"rajin", &"boros"
var hidden_traits: Array[StringName]
var other_debt_weekly: int
var trust: float = 0.5          # 0..1
var group_id: String = ""
var surveyed_level: int = 0     # 0 belum, 1 ringan, 2 dalam

func to_dict() -> Dictionary: ...
static func from_dict(d: Dictionary) -> Borrower: ...
```

```gdscript
class_name LoanGroup extends RefCounted
var id: String
var village_id: String
var leader_id: String
var member_ids: Array[String]
var meeting_weekday: int        # 0=Senin..4=Jumat
var meeting_location_id: String
var discipline: float = 0.6
var status: StringName = &"forming"   # forming, active, closed
```

```gdscript
class_name BusinessDef extends Resource
@export var id: StringName
@export var display_name: String
@export var income_range: Vector2i       # rupiah/minggu
@export var event_sensitivity: Dictionary # event_id -> multiplier
```

## RecruitmentSystem
```gdscript
func generate_villagers(village: Village, count: int, rng: RandomNumberGenerator) -> Array[Borrower]
func survey(b: Borrower, depth: int) -> Dictionary   # return info yang terbuka; makan waktu via TimeManager
func propose_leader(village: Village) -> Borrower    # kandidat trust tertinggi
func form_group(leader: Borrower, members: Array[Borrower], weekday: int) -> LoanGroup
func remove_member(group: LoanGroup, borrower_id: String) -> void
```
- Nama diambil dari `data/names/*.txt` (daftar nama Sunda/Jawa/Betawi).
- Trait tersembunyi terungkap jika `surveyed_level == 2`.

## Visual
- `Villager.tscn`: `CharacterBody3D` + `NavigationAgent3D` + mesh varian warna (`borrower.id` hash → palet).
- `Villager` cukup menyimpan `borrower_id`; data selalu dibaca dari `GameState`.

## Test
- Generate dengan seed sama → hasil identik.
- `form_group` menolak jika anggota < 5 atau > 20, atau anggota sudah punya grup.
