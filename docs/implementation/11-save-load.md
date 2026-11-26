# Implementation — 11 Save / Load

## File
- `scripts/autoload/save_manager.gd`
- `scripts/save/migrations.gd`

## Format
`user://saves/slot_<n>.json` (n = 1..3, `auto`)
```json
{
  "save_version": 1,
  "game_version": "0.1.0",
  "saved_at": "2026-11-26T20:00:00",
  "day": 14,
  "rng_seed": 12345,
  "rng_state": 678,
  "state": { "cash": 0, "villages": [], "borrowers": [], "groups": [], "loans": [], "...": "..." }
}
```

## SaveManager
```gdscript
const SAVE_VERSION := 1
func save(slot: String) -> Error      # GameState.to_dict() → JSON → tulis .tmp → rename; backup .bak
func load(slot: String) -> Error      # baca → migrate → GameState.from_dict()
func list_slots() -> Array[Dictionary]   # meta untuk UI
func autosave() -> void
func delete(slot: String) -> void
```

## Migrasi
```gdscript
# migrations.gd
static func migrate(data: Dictionary) -> Dictionary:
    var v: int = data.get("save_version", 1)
    while v < SaveManager.SAVE_VERSION:
        data = call("_v%d_to_v%d" % [v, v + 1], data)
        v += 1
    data.save_version = v
    return data
```

## Catatan
- `RandomNumberGenerator.state` disimpan agar hasil tetap deterministik setelah load.
- Referensi antar objek memakai `id` string, bukan object reference.

## Test
- Round-trip: `from_dict(to_dict(state))` sama dengan state awal.
- Load save v1 setelah versi naik → migrasi berjalan.
