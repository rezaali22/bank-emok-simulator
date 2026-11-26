# Implementation — 02 Pinjaman

## File
- `scripts/models/loan.gd`
- `scripts/systems/loan_system.gd`
- `data/balance/loan_config.tres` (ambang bunga, tenor valid, batas macet)

## Model
```gdscript
class_name Loan extends RefCounted
var id: String
var borrower_id: String
var group_id: String
var principal: int
var interest_rate: float        # flat per tenor, mis. 0.2
var admin_fee_rate: float
var tenor_weeks: int
var weekly_installment: int
var paid_weeks: int = 0
var paid_amount: int = 0
var arrears_weeks: int = 0
var arrears_amount: int = 0
var start_week: int
var status: StringName = &"active"  # active, arrears, restructured, paid, default
```

Pinjaman dicatat **per anggota** (bukan per kelompok) agar tanggung renteng dan NPL bisa dihitung per orang.

## Rumus
```
total_due          = principal + round(principal * interest_rate)
weekly_installment = ceili(total_due / tenor_weeks)
admin_fee          = round(principal * admin_fee_rate)   # dipotong saat cair
outstanding        = total_due - paid_amount
```

## LoanSystem
```gdscript
func preview(principal: int, rate: float, tenor: int) -> Dictionary   # cicilan, total, estimasi risiko
func create(borrower: Borrower, group: LoanGroup, principal: int, rate: float, tenor: int) -> Loan
func disburse(loan: Loan) -> void          # kas -= principal - admin_fee; emit loan_disbursed
func apply_payment(loan: Loan, amount: int) -> void
func mark_missed(loan: Loan) -> void       # arrears++, status -> arrears
func restructure(loan: Loan, extra_weeks: int, extra_rate: float) -> void
func check_default(loan: Loan) -> bool     # arrears_weeks >= config.default_after_weeks
func can_topup(borrower: Borrower) -> bool
func npl_ratio(loans: Array[Loan]) -> float
```

## Validasi
- `principal` dalam rentang config, `tenor` ∈ {25, 35, 50}.
- Kas cukup sebelum `disburse`.
- Satu borrower hanya 1 pinjaman aktif (kecuali top-up).

## Test
- Cicilan × tenor ≥ total_due dan selisih < tenor.
- Status berpindah benar: active → arrears → default; arrears → active setelah bayar tunggakan.
- `npl_ratio` dengan kombinasi status.
