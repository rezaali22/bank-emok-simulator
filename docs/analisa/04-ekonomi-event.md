# Analisa — 04 Ekonomi Warga & Event

## Tujuan
Kemampuan bayar nasabah berubah mengikuti kondisi nyata kampung, supaya pemain perlu membaca situasi, bukan hanya angka.

## Ekonomi Kampung
- Tiap kampung punya **indeks ekonomi** (0.5–1.5) yang mengalikan penghasilan warga.
- Profil kampung: agraris (sensitif panen), pinggir kota (sensitif harga sembako), pesisir (sensitif cuaca).

## Event
| Event | Waktu | Efek |
|---|---|---|
| Panen | Musiman | Penghasilan kampung agraris naik |
| Paceklik | Musiman | Penghasilan turun |
| Menjelang Lebaran | Kalender | Kebutuhan naik, permintaan pinjaman naik, kemampuan bayar turun |
| Tahun ajaran baru | Kalender | Kebutuhan naik |
| Hajatan warga | Acak | Satu nasabah butuh dana mendadak |
| Sakit / musibah | Acak | Satu nasabah tidak bisa bayar beberapa minggu |
| Harga sembako naik | Acak | Indeks ekonomi turun sementara |
| Usaha nasabah laris | Acak | Penghasilan naik permanen |

## Kalender
1 tahun in-game = 52 minggu × 7 hari. Event kalender ditandai di kalender UI supaya pemain bisa bersiap.

## Keputusan Desain
- Event diumumkan lewat obrolan warga / notifikasi, tidak muncul diam-diam.
- Event acak memakai RNG ber-seed per save supaya bisa direproduksi saat testing.
