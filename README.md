# Bank Emok Simulator

Game simulasi manajemen pinjaman kelompok skala kampung, bergaya diorama isometrik low-poly.

![Kampung Sukamaju](docs/images/godot_kampung_wide.png)

## Tech Stack
- **Godot 4.7.2** (GDScript, Forward+)
- **Blender 5.3 + Python**: semua model 3D dibuat dari script di `tools/blender/`

## Menjalankan

### Dari Windows
Start Menu → **Bank Emok Simulator (Play)** untuk main, atau **Bank Emok Simulator (Editor)** untuk membuka editor.
Proyek juga sudah terdaftar (favorit) di Godot Project Manager.

### Dari terminal (WSL)
```bash
./dev.sh run          # main game
./dev.sh editor       # buka editor Godot
./dev.sh test         # smoke test aset (headless)
./dev.sh build        # build ulang model 3D dari Blender
./dev.sh all          # build + import + test
./dev.sh perf         # ukur FPS tiap preset grafis
./dev.sh capture      # screenshot ke docs/images
./dev.sh doctor       # cek Godot & Blender terdeteksi
```

### Kontrol
| Tombol | Aksi |
|---|---|
| W A S D / panah | Jalan |
| Shift (tahan) | Lari kecil |
| F / Enter | Interaksi (masuk rumah ketua, lihat nama bangunan) |
| C | Duduk emok / berdiri |
| V | Ganti kamera: isometrik ↔ orang ketiga |
| Q / E | Putar kamera 90° |
| Klik kanan + geser | Putar kamera (mode orang ketiga) |
| Scroll | Zoom halus; terus mendekat di zoom terdekat = masuk kamera belakang, terus menjauh = kembali isometrik |
| F9 | Preset grafis: Rendah → Sedang → Tinggi |

Game dimulai di depan **Kantor Bank Emok**, Kampung Sukamaju (peta open world 40×40 sel, 80×80 m).
Rumah ketua kelompok (rumah hijau mint di utara-barat) bisa dimasuki; keluar lewat pintu untuk kembali.

### Mengedit peta
Peta adalah file teks `data/maps/kampung_sukamaju.txt` (legenda di header file). Ubah karakternya lalu:
```bash
./dev.sh build map_kampung && ./dev.sh test
```

## Setup di Mesin Baru
1. Pasang Godot 4.7.2 (Windows) di `C:\Users\<user>\Tools\Godot\` (dua file: `Godot_v4.7.2-stable_win64.exe` dan `..._console.exe`), atau pasang `godot` di PATH.
2. Pasang Blender 5.x (installer default di `C:\Program Files\Blender Foundation\`), atau `blender` di PATH.
3. `./dev.sh doctor` → `./dev.sh all`.

Lokasi lain bisa di-override: `GODOT=/path/godot BLENDER=/path/blender ./dev.sh ...`

## Struktur
```
assets/      model .glb, material bersama, palette (hasil build)
data/maps/   peta ASCII + layout JSON hasil build
docs/        analisa, implementation, todo, progres per fitur → docs/README.md
scenes/      scene Godot (world/Kampung.tscn = main scene, interiors/, dev/)
scripts/     GDScript
tests/       smoke test & capture
tools/       pipeline aset (Blender Python, patch import Godot)
```
