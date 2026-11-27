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
