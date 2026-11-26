# Implementation — 05 Reputasi & Regulasi

## File
- `scripts/systems/reputation_system.gd`
- `data/balance/reputation_config.tres`

## State
- `Village.reputation: float` (0–100)
- `GameState.regulator_heat: float` (0–100)
- `GameState.license: StringName` (`&"none"`, `&"koperasi"`, `&"lkm"`)

## ReputationSystem
```gdscript
func on_loan_disbursed(loan: Loan) -> void          # + kecil; − jika rate > config.predatory_rate
func on_meeting_finalized(result: MeetingResult, actions: Dictionary) -> void
func on_member_removed(village_id: String) -> void
func on_staff_incident(village_id: String, kind: StringName) -> void
func on_borrower_level_up(b: Borrower) -> void
func tick_day() -> void                             # heat decay, reputasi menuju baseline
func heat_tier() -> int                             # 0 aman, 1 teguran, 2 razia, 3 tutup
func can_apply_license(kind: StringName) -> Dictionary   # {ok, missing: [...]}
func apply_license(kind: StringName) -> void
```

## Heat
```
heat += Σ_loan max(rate - predatory_rate, 0) * k_rate        (saat cair)
heat += incident_weight                                       (laporan warga)
heat += scale_factor * active_groups  (jika license == none)
heat -= decay_per_day
```
Ambang 50/75/100 memicu event via `EventBus.regulator_heat_changed` → `GameController` menjalankan konsekuensi (dialog teguran, denda, freeze group, game over).

## Efek Reputasi ke Recruitment
`RecruitmentSystem` memakai `reputation / 100` sebagai pengali jumlah dan kualitas calon (trait jujur/rajin lebih sering).

## Test
- Heat tidak melewati batas 0..100.
- Tier berubah tepat di ambang.
