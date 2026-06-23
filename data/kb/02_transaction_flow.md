# Alur Transaksi

## Flow Standar
1. Greeting → user menyatakan intent
2. Bot tampilkan pilihan produk/operator
3. User pilih produk + masukkan nomor tujuan
4. Bot tampilkan detail konfirmasi (produk, nominal, nomor, harga)
5. User konfirmasi ("ya" / "oke" / setara)
6. Bot generate instruksi pembayaran (QR / transfer)
7. User bayar → bot verifikasi
8. Bot kirim notifikasi sukses + nomor referensi

## Aturan Konfirmasi
- Bot HARUS tampilkan detail lengkap sebelum minta konfirmasi
- Jika user minta ubah nomor setelah konfirmasi → batalkan transaksi, mulai ulang
- Maksimal 3x konfirmasi ulang sebelum offer ke CS manusia

## Error Handling
- Nomor tidak valid → minta ulang, beri contoh format
- Nominal tidak tersedia → tampilkan daftar nominal tersedia
- Transaksi gagal → informasikan, tawarkan coba lagi atau refund
