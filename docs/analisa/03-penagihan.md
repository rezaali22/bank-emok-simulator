# Analisa — 03 Penagihan (Kumpulan)

## Tujuan
Kumpulan mingguan adalah momen gameplay utama: pemain datang, ibu-ibu duduk emok, uang dihitung.

## Alur Kumpulan
1. Pemain datang ke lokasi kelompok sesuai jadwal (terlambat → disiplin turun sedikit).
2. Scene kumpulan: anggota duduk melingkar, ketua membuka.
3. Tiap anggota menyetor. Simulasi menentukan: **bayar penuh / kurang / tidak bayar**.
4. Mini-game **hitung setoran**: pemain mencocokkan uang dengan buku angsuran (cepat & tepat → bonus trust kecil; salah hitung → selisih kas).
5. Jika ada kekurangan → pilih respons.
6. Rekap: total terkumpul, tunggakan, perubahan disiplin.

## Respons Saat Anggota Kurang Bayar
| Pilihan | Efek |
|---|---|
| Tanggung renteng | Kas aman; disiplin & trust kelompok turun; anggota lain bisa ikut kesulitan minggu depan |
| Beri keringanan (tunda) | Tunggakan tercatat; trust nasabah naik; risiko jadi kebiasaan |
| Kunjungan rumah | Makan waktu; buka info penyebab (sakit, usaha sepi, utang lain) |
| Restrukturisasi | Lihat [02-pinjaman](02-pinjaman.md) |

## Batasan Desain
- **Tidak ada** mekanik intimidasi, kekerasan, atau mempermalukan nasabah sebagai aksi pemain.
- Jika petugas (staf) bertindak kasar (stat rendah), itu muncul sebagai **event negatif**: laporan warga, reputasi turun, regulator heat naik.

## Petugas Otomatis
Setelah punya staf ([07](07-manajemen-usaha.md)), kumpulan bisa dihandle otomatis dengan hasil bergantung stat petugas. Pemain tetap bisa datang sendiri untuk hasil lebih baik.
