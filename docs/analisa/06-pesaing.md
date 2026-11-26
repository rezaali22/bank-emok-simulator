# Analisa — 06 Pesaing

## Tujuan
Menambah tekanan pasar dan menjelaskan kenapa nasabah bisa terjerat "gali lubang tutup lubang".

## Jenis Pesaing
| Pesaing | Perilaku | Dampak |
|---|---|---|
| Rentenir lokal | Bunga sangat tinggi, cair cepat | Menaikkan `other_debt` nasabah dan risiko macet |
| Bank emok lain | Masuk kampung yang reputasimu rendah | Berebut nasabah, menawarkan plafon lebih besar |
| Pinjol | Event acak | Nasabah tiba-tiba punya cicilan lain |

## Mekanik
- Tiap kampung punya **tingkat persaingan** (0–1).
- Persaingan naik jika reputasimu rendah atau permintaan pinjaman tidak terlayani.
- Nasabah dengan trait `gali_lubang` lebih mudah mengambil pinjaman pesaing.

## Respons Pemain
- Perbaiki reputasi / turunkan bunga.
- Pinjaman lanjutan dengan plafon lebih tinggi untuk nasabah setia.
- Edukasi keuangan (event/aksi pasca-MVP) yang menurunkan `other_debt` jangka panjang.

## Prioritas
Pasca-MVP. Di MVP cukup `other_debt` statis yang dihasilkan saat recruitment.
