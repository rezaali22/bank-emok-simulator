# Implementation — 06 Pesaing

> Pasca-MVP. Di MVP, `Borrower.other_debt_weekly` hanya diisi sekali oleh `RecruitmentSystem`.

## File
- `scripts/models/competitor.gd`
- `scripts/systems/competitor_system.gd`

## Model
```gdscript
class_name Competitor extends RefCounted
var id: String
var kind: StringName        # &"rentenir", &"bank_emok", &"pinjol"
var village_ids: Array[String]
var aggressiveness: float   # 0..1
var offered_rate: float
```

## Village
```gdscript
var competition: float = 0.2   # 0..1
```

## CompetitorSystem
```gdscript
func tick_day() -> void
    # per kampung: peluang pesaing menarik nasabah
    # p = competition * (1 - reputation/100) * (gali_lubang ? 2 : 1)
    # sukses → borrower.other_debt_weekly += x
func tick_week() -> void      # update competition: naik jika demand tak terlayani / reputasi rendah
func maybe_spawn_competitor() -> void
```

## UI
- Info persaingan di panel kampung.
- Notifikasi "Bu X ambil pinjaman di tempat lain".
