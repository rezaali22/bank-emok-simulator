# Implementation — 03 Penagihan (Kumpulan)

## File
- `scripts/systems/collection_system.gd`
- `scenes/minigames/Kumpulan.tscn` + `scripts/ui/kumpulan.gd`
- `scenes/ui/CountMoney.tscn` (mini-game hitung uang)

## CollectionSystem
Logic murni, scene hanya menampilkan hasil dan menerima pilihan pemain.

```gdscript
class_name MeetingResult extends RefCounted
var group_id: String
var entries: Array[Dictionary]   # {borrower_id, due, paid, shortfall, reason}
var total_due: int
var total_paid: int

func simulate_meeting(group: LoanGroup, week: int) -> MeetingResult
func resolve_shortfall(result: MeetingResult, borrower_id: String, action: StringName) -> void
    # action: &"tanggung_renteng", &"tunda", &"kunjungan", &"restrukturisasi"
func finalize(result: MeetingResult) -> void   # tulis ke Loan, kas, discipline, trust; emit signal
```

### Peluang bayar
```
capacity(b) = b.base_weekly_income * EconomySystem.income_mult(b) - b.other_debt_weekly - kebutuhan_pokok
burden      = loan.weekly_installment / max(capacity, 1)
p_pay       = clamp(trait_base(b) + 0.4*b.trust + 0.2*group.discipline - 0.5*max(burden-0.5, 0), 0.02, 0.99)

roll < p_pay            → bayar penuh
roll < p_pay + 0.15     → bayar sebagian (50–90%)
else                    → tidak bayar
```
Angka masih awal dan akan di-tuning lewat sim runner.

### Efek respons
| Action | Efek |
|---|---|
| `tanggung_renteng` | shortfall dibagi ke anggota yang bayar penuh; discipline −0.03; trust anggota penanggung −0.02 |
| `tunda` | `LoanSystem.mark_missed`; trust peminjam +0.03 |
| `kunjungan` | konsumsi waktu 60 menit; buka `reason` & hidden trait |
| `restrukturisasi` | panggil `LoanSystem.restructure` |

## Scene Kumpulan
- Kamera close-up ke lokasi, anggota `Villager` dalam formasi lingkaran (posisi dihitung `Vector3(cos, 0, sin) * r`).
- Animasi duduk emok.
- Per anggota: bubble jumlah setoran → mini-game hitung → panel pilihan jika kurang.

## Mini-game Hitung Uang
- Uang muncul acak (pecahan 2rb–100rb), pemain klik pecahan sampai total sama dengan yang tertulis di buku.
- Skor waktu & akurasi → bonus/penalti kecil trust; salah hitung → selisih kas tercatat.
- Bisa di-skip (auto-hitung, tanpa bonus).

## Test
- Seed tetap → hasil meeting deterministik.
- Tanggung renteng: total_paid akhir == total_due jika ada cukup penanggung.
