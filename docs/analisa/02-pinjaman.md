# Analisa — 02 Pinjaman

## Tujuan
Memberi pemain kontrol atas produk pinjaman dengan trade-off jelas antara untung dan risiko.

## Parameter Produk
| Parameter | Rentang awal | Efek |
|---|---|---|
| Plafon | Rp500rb – Rp5jt per anggota | Plafon besar = untung besar, beban cicilan besar |
| Bunga (flat per tenor) | 10% – 40% | Bunga tinggi = untung, tapi p_bayar turun, reputasi turun, regulator heat naik |
| Tenor | 25 / 35 / 50 minggu | Tenor panjang = cicilan ringan, modal lama kembali |
| Biaya admin | 0% – 5% | Dipotong saat pencairan |

## Siklus Pinjaman
```
Pengajuan → Survei → Disetujui → Pencairan (di kumpulan)
  → Cicilan mingguan → Lunas → Pinjaman lanjutan (plafon naik)
                   ↘ Tunggakan → Restrukturisasi / Macet (write-off)
```

## Status
`active`, `paid`, `arrears` (tunggakan), `restructured`, `default` (macet).

## Aturan
- Pinjaman lanjutan hanya jika pinjaman sebelumnya lunas, atau sisa ≤ 20% (top-up).
- Restrukturisasi: perpanjang tenor, cicilan turun, bunga tambahan kecil, trust nasabah naik.
- Macet: setelah tunggakan N minggu berturut-turut (default 8), sisa pokok dihapus dari aset dan NPL naik.

## Metrik
- **Outstanding**: total sisa pokok aktif.
- **NPL** = outstanding status arrears+default / total outstanding.
- **Yield**: pendapatan bunga per periode.

## Catatan Etika
Bunga di atas ambang (mis. 30%) dianggap "mencekik": reputasi turun dan regulator heat naik. Dengan begitu, bunga tinggi tidak otomatis menjadi strategi terbaik.
