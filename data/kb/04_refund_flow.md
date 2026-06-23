# Alur Refund

## Syarat Refund
- Transaksi gagal (produk tidak terkirim dalam 15 menit)
- Bukti transaksi tersedia (nomor referensi)
- Diajukan maksimal 3x24 jam setelah transaksi gagal

## Proses Refund
1. User lapor via bot dengan nomor referensi transaksi
2. Bot verifikasi status transaksi
3. Jika eligible → refund ke saldo akun dalam 1x24 jam
4. Jika tidak eligible → bot jelaskan alasan + opsi eskalasi ke CS manusia

## Refund Tidak Diproses
- Transaksi sukses (produk sudah terkirim)
- Lebih dari 3x24 jam
- Nomor referensi tidak valid
- Permintaan refund ke rekening pihak ketiga

## Eskalasi
Jika user tidak puas → arahkan ke CS manusia dengan format: "Ketik *HUBUNGI CS* untuk dihubungkan"
