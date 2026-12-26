# Sales BI Analytics V2.0
MVP SaaS satu service FastAPI + PostgreSQL. Tidak ada trial. Registrasi pending, admin mengaktifkan setelah pembayaran manual. Data terpisah per akun; satu dataset terakhir per akun. Tidak ada data pelanggan contoh di repository.

## Update V2.0
Jika V1 sudah deploy, backup database PostgreSQL dahulu. Extract ZIP V2, salin/replace **isi** folder sales-bi ke root repo GitHub yang sama (jangan hapus database, jangan commit .env atau report Accurate), commit dan redeploy Railway. Pertahankan DATABASE_URL dan semua variable yang lama. Dockerfile menyalin modul baru analytics.py dan exports.py. Tidak ada perubahan skema tabel: dataset lama tetap bisa dibaca (11 kolom). Dataset baru memiliki nilai HPP total pada kolom ke-12; impor ulang diperlukan untuk menghitung laba kotor.

### Definisi fitur baru
- Customer unik (periode): nama pelanggan unik yang memiliki nomor faktur penjualan dalam rentang tanggal inklusif. Kapital/spasi dinormalisasi; jika kode pelanggan tidak ada, nama yang sama digabung. Nama kosong atau "-" tidak dihitung. Akun pelanggan tunai seperti CASH IDR tetap dihitung bila tercatat sebagai nama.
- Default tanggal awal dari transaksi pertama yang diimpor, tanggal akhir hari ini (zona Asia/Jakarta). Tombol Semua data memilih tanggal transaksi terakhir file. Customer unik dan laba kotor mengikuti kedua tanggal.
- Customer lama tidak belanja: gunakan seluruh histori yang tersedia sampai tanggal akhir filter (termasuk sebelum tanggal awal), ambang minimum hari bisa diubah, default 90 hari. Urut berdasarkan hari sejak faktur terakhir terbesar. Nilai pembelian terakhir adalah jumlah nilai seluruh baris faktur pada **hari** pembelian terakhir (jika beberapa faktur pada hari yang sama, dijumlahkan). Data setelah tanggal akhir tidak memengaruhi ranking. Ini indikator berdasarkan file yang diimpor saja, bukan bukti pelanggan benar-benar tidak membeli di luar data tersebut. Impor seluruh histori agar hasil dorman relevan; setiap impor menggantikan dataset lama.
- Top 10 laba kotor terkecil: pilih kelompok pelanggan atau barang. Urut berdasarkan nominal penjualan dikurangi HPP total, dari terendah, termasuk laba negatif. HPP nol merupakan data valid. Grafik disembunyikan jika ada satu atau lebih transaksi tanpa HPP pada periode, untuk menghindari ranking keliru.
- Report HTML wajib menyertakan **Total HPP per baris detail transaksi** bila ingin menghitung laba kotor. Header yang paling disarankan adalah `Total HPP`; alias seperti `HPP`, `Jumlah HPP`, `Harga Pokok Penjualan`, `Total COGS` dan `Total Cost` juga dikenali sebagai nilai total. Kolom HPP satuan tidak dikenali sebagai HPP total. Pastikan nominal HPP memang total untuk kuantitas baris dan basis penjualan konsisten; parser tidak menghitung HPP dari harga jual atau master harga.
- Kolom `Jumlah` tetap dianggap nilai penjualan, dengan mata uang IDR seperti V1. Cocokkan nilai dengan report laba kotor Accurate; retur, diskon, pajak, dan metode costing tergantung isi report sumber.
- PDF mengikuti filter melalui Print/Save as PDF. Excel native XLSX berisi Ringkasan, Detail (HPP dan laba kotor), enam rekap, Customer Dorman, Laba Kotor Terendah. Tab dorman dan laba hanya 10 teratas sesuai dashboard; rekap dimensi biasa berisi semua grup.
- API analisis dan Excel tetap di balik pemeriksaan aktivasi dari backend. Seluruh data sumber tetap terpisah per akun. Tidak ada perubahan mekanisme admin/berlangganan.

### Tes lokal tanpa DB
Setelah menginstal requirements, jalankan `python -m unittest discover -s tests -v` dari folder sales-bi. Tes mencakup rentang tanggal, customer unik, transaksi pada hari terakhir, HPP nol, HPP kosong, data lama, rugi dan hasil Excel. Uji deployment PostgreSQL dan antarmuka browser secara langsung sebelum produksi.

## Deploy Railway
1. Extract ZIP, upload semua isi folder ke repository GitHub private (termasuk Dockerfile dan railway.json).
2. Railway: New Project > Deploy from GitHub repo. Tambahkan service PostgreSQL dalam project yang sama.
3. Pada service aplikasi, Variables: `DATABASE_URL=${{Postgres.DATABASE_URL}}` (sesuaikan nama service), `ADMIN_EMAIL`, `ADMIN_PASSWORD` (acak, minimal 12 karakter), `COOKIE_SECURE=true`.
4. Settings > Networking > Generate Domain. Tambahkan `PUBLIC_URL=https://domain-anda.up.railway.app` (tanpa slash akhir, persis origin browser). Redeploy. Jangan expose port PostgreSQL publik.
5. Buka domain, login admin. Akun admin dibuat saat startup pertama; perubahan env password tidak mereset akun yang sudah ada. Pelanggan daftar melalui /register, admin verifikasi pembayaran secara manual dan aktifkan melalui /admin. Isi tanggal akhir jika berlangganan; kosong berarti tanpa batas. Tanggal akhir inklusif UTC.
6. Pelanggan login, import HTML Accurate, pilih periode, export PDF via dialog Print/Save as PDF dan Excel XLSX langsung. Import mengganti dataset sebelumnya. Data disimpan di PostgreSQL.

## Lokal
Buat database PostgreSQL, instal Python 3.12, `pip install -r requirements.txt`, set variabel dari .env.example di shell (file .env tidak otomatis dimuat), jalankan `uvicorn main:app --port 8000`.

## Batasan dan checklist sebelum menjual
- MVP belum diuji end-to-end dengan PostgreSQL/Railway/browser. Uji dua akun terpisah, pending, expired, revoke, upload, refresh, export, mobile dan backup/restore.
- Tambahkan rate limiting login/register, verifikasi email, reset password, MFA admin, monitoring, audit akses, kebijakan privasi dan retensi data, backup terjadwal, pengujian keamanan independen. Jangan jual sebagai production-ready sebelum itu.
- Pembayaran di luar aplikasi; tidak ada gateway, invoice billing, email otomatis atau pengelolaan banyak pengguna satu perusahaan. Admin audit perubahan disimpan di tabel audit, belum ada layar audit.
- Parser untuk struktur FastReport contoh, batas file 10 MB, asumsi IDR, nilai berdasarkan Jumlah. Angka float untuk visualisasi; untuk rekonsiliasi akuntansi gunakan Decimal/NUMERIC dan uji pembulatan. Pie memakai total Top 10; nilai negatif menggunakan bar. PDF melalui browser, bukan generator server. Data yang sudah diunduh pengguna tidak dapat ditarik kembali.
- Simpan secrets hanya di Railway Variables, bukan GitHub. Jangan commit report Accurate. Gunakan HTTPS dan backup PostgreSQL.
