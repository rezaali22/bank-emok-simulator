# Analisa — 01 Nasabah & Kelompok

## Tujuan
Membuat warga terasa hidup dan beragam, sehingga keputusan "siapa yang diberi pinjaman" menjadi inti strategi.

## Nasabah (NPC)
Atribut:
- **Nama & wajah**: nama lokal (Sunda/Jawa/Betawi).
- **Usaha**: warung, jahit, gorengan, kue, jualan sayur, ojek (suami), dll. Menentukan penghasilan dasar dan sensitivitas terhadap event.
- **Penghasilan mingguan**: bervariasi dan dipengaruhi ekonomi kampung.
- **Sifat (traits)**: `jujur`, `pelupa`, `gali_lubang` (punya utang di banyak tempat), `rajin`, `boros`.
- **Utang lain**: ke rentenir/pinjol (diketahui sebagian lewat survei).
- **Kepercayaan (trust)**: hubungan nasabah dengan pemain.

## Survei Calon Nasabah
- Pemain mendatangi rumah calon nasabah dan melihat sebagian info. Info lain (utang lain, sifat tersembunyi) terbuka jika survei lebih dalam (butuh waktu) atau lewat ketua kelompok.
- Trade-off: survei teliti makan waktu harian, survei asal-asalan menaikkan risiko macet.

## Kelompok
- Ukuran 5–20 orang, satu **ketua**.
- **Tanggung renteng**: jika satu anggota kurang bayar, anggota lain menutup (lihat [03-penagihan](03-penagihan.md)).
- **Disiplin kelompok** (0–1): naik jika setoran lancar, turun jika sering ditalangi.
- **Hari kumpulan** tetap (Senin–Jumat) dan **lokasi** (rumah ketua / teras / mushola).
- Ketua yang baik menaikkan disiplin dan bisa merekomendasikan anggota baru.

## Pembentukan Kelompok
1. Temukan calon ketua (warga dengan trust/reputasi tinggi).
2. Ketua mengumpulkan calon anggota → pemain survei.
3. Pemain menyetujui atau menolak tiap anggota.
4. Kelompok resmi → jadwal kumpulan pertama (pencairan).

## Keputusan Desain
- Anggota bisa keluar setelah lunas; anggota bermasalah bisa dikeluarkan (disiplin naik, reputasi kampung turun sedikit).
- Kelompok yang lunas tanpa masalah membuka **pinjaman lanjutan** dengan plafon lebih besar.
