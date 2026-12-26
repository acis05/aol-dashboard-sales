# AOL Insight — Sales Analytics Only v0.7.0

Versi ini menghapus dashboard akuntansi lama (Omzet Bulanan berbasis jurnal, Biaya, dan Laba Rugi) dan memfokuskan aplikasi hanya pada data penjualan Accurate Online.

## OAuth Scope Railway

```env
ACCURATE_SCOPE=sales_invoice_view customer_view customer_category_view item_view employee_view
```

Setelah mengubah scope di Railway, WAJIB putuskan koneksi Accurate lalu Connect ulang dan beri izin kembali. Token lama tidak otomatis memperoleh scope baru.

## Diagnostic

- `/api/diagnostics/sales-invoices`
- `/api/diagnostics/sales-invoice-detail?id=ID_FAKTUR`

Jika mendapat `403 insufficient_scope`, cek nilai `ACCURATE_SCOPE` di Railway lalu disconnect/connect ulang.


## v0.7.1 Clean build
Project sales-only ini sengaja tidak menyertakan route lama berikut:
- app/api/accounts
- app/api/dashboard
- app/api/diagnostics/accounts
- app/api/diagnostics/journals
- app/api/diagnostics/journal-detail
- app/api/diagnostics/journal-mapped
- lib/analytics.ts

PENTING: jika mengganti source di repository lama, hapus isi repository lama terlebih dahulu (kecuali .git), lalu copy seluruh isi versi ini. Jangan hanya menimpa file, karena file lama yang seharusnya dihapus akan tetap ada dan menyebabkan build error.

## v2.2 Railway Fix
Build command sekarang otomatis membersihkan file dashboard jurnal/account lama sebelum `next build`. Ini membuat deployment tetap aman walaupun file lama masih tertinggal di repository GitHub karena proses copy/replace.


## v3 Sales Analytics
Dashboard langsung menampilkan Top 10 Barang, Pelanggan, Salesman, Tipe Pelanggan, Barang Paling Laku, dan Laba Kotor Barang dari Faktur Penjualan. Tambahkan `MAX_SALES_INVOICES_PER_LOAD=1000` di Railway.


## v3.1 Mixed Charts
- Top 10 Barang: horizontal bar.
- Top 10 Pelanggan: vertical bar.
- Top 10 Salesman: vertical bar.
- Tipe Pelanggan: donut/pie chart.
- Barang Paling Laku: vertical bar berdasarkan qty.
- Laba Kotor Barang: grouped bar Omzet vs HPP vs Laba Kotor.
