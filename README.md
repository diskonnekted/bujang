# 💰 Bujang - Budget Urip Jawa Tengah

Aplikasi pencatatan keuangan, budgeting, dan rekapitulasi biaya belanja rumah tangga yang disesuaikan dengan standar harga komoditas wilayah **Jawa Tengah** (Semarang, Solo, Banyumas, Brebes, dsb.), dilengkapi dukungan **multi-sumber pemasukan** (gaji bulanan + sampingan/freelance), **analitik pengeluaran otomatis**, serta arsitektur backend **siap terhubung ke aplikasi Android**.

> **Bujang** = *Budget Urip Jawa Tengah* (Perencanaan Anggaran & Biaya Hidup Realistis Wilayah Jawa Tengah).

---

## 👥 Sistem Multi-User Privat (Terisolasi)

Aplikasi kini mendukung **Multi-User Privat**:
- Setiap pengguna dapat mendaftar (*register*) dan masuk (*login*) dengan akun privat masing-masing via email & password.
- **Isolasi Data 100%**: Catatan pemasukan, pengeluaran, batas anggaran, dan hasil analitik User A tidak akan pernah bercampur atau terlihat oleh User B.
- **Katalog Harga Acuan Bersama**: Seluruh pengguna tetap dapat melihat harga acuan standar Jawa Tengah, dan jika menambahkan item custom (*misal: Serabi Notosuman Solo*), item tersebut hanya akan muncul di katalog privat pengguna yang membuatnya.
- **Autentikasi Standar Industri**: Berbasis **JWT (JSON Web Token)** Bearer Token yang siap diintegrasikan ke Android (Retrofit Interceptor).
- **Akun Demo Bawaan**: Tersedia akun demo bawaan `budi@jateng.id` (password: `password123`) untuk pengujian langsung tanpa perlu registrasi awal.

---

## 🌟 Fitur Utama

1. **Multi-Sumber Pemasukan (Gaji & Sampingan)**
   - Tidak hanya gaji pokok bulanan: mencakup pekerjaan sampingan (*side hustle*), proyek *freelance*, usaha rumahan/jualan, imbal hasil investasi/reksadana, dan bonus/THR.
   - Analisis rasio diversifikasi pendapatan (% kontribusi pemasukan sampingan terhadap total pendapatan).

2. **Katalog Harga Acuan Wilayah Jawa Tengah**
   - *Pre-seeded* harga riil komoditas pokok di Jawa Tengah:
     - **Pangan & Sembako**: Beras C4/IR64 Super, Beras Medium, MinyaKita HET, Minyak Premium, Telur Ayam Ras, Gula Pasir, Terigu.
     - **Lauk Pauk & Protein**: Daging Sapi Boyolali, Ayam Broiler, Bandeng Segar Semarang, Lele, Tahu, Tempe Daun.
     - **Sayuran & Bumbu**: Bawang Merah Brebes, Bawang Putih Kating, Cabai Rawit Merah, Cabai Keriting, Sayur Bayam/Kangkung.
     - **Utilitas & Energi**: Gas Melon 3 Kg (HET Jateng), Gas 12 Kg Bright Gas, Token PLN R1 900VA/1300VA, Air Galon Aqua/Depot, Tagihan PDAM, Internet Fiber WiFi.
     - **BBM & Transportasi**: Pertalite RON 90, Pertamax RON 92, Servis motor berkala.
     - **Kebersihan & Konsumsi**: Sabun cuci, deterjen, makan ramesan/angkringan standar Jateng.

3. **Custom & Edit Harga Pengguna**
   - Pengguna bebas menambahkan barang kebutuhan baru (*custom item*).
   - Pengguna bebas mengubah (*edit*) harga standar, harga minimum, dan harga maksimum sesuai harga riil di pasar daerah masing-masing.
   - Opsi *Reset ke Standar Jateng* jika ingin mengembalikan nilai acuan awal.

4. **Fungsi Analitik Sederhana & Cerdas**
   - **Cashflow Real-Time**: Total Pemasukan vs Total Pengeluaran, Sisa Saldo (*Net Savings*), dan Tingkat Tabungan (*Savings Rate* %).
   - **Evaluasi Acuan Jateng**: Membandingkan harga belanja riil pengguna dengan harga standar komoditas Jawa Tengah (deteksi otomatis: *Lebih Hemat*, *Sesuai Standar*, atau *Di Atas Acuan*).
   - **Pengeluaran per Kategori**: Visualisasi alokasi biaya dan progress terhadap pagu anggaran (*Safe*, *Warning >80%*, *Overbudget*).
   - **Tren Harian**: Grafik pergerakan arus kas harian dalam satu bulan.
   - **Smart Insights**: Saran keuangan berbasis data riil (misal evaluasi pos paling boros atau apresiasi rasio tabungan).

5. **Backend Siap Terhubung ke Aplikasi Android**
   - Format RESTful JSON terstandarisasi.
   - Mendukung CORS penuh (`allow_origins=*`).
   - Dokumentasi interaktif Swagger UI otomatis di `/docs` dan schema OpenAPI di `/openapi.json` yang dapat diimpor langsung ke Android Studio (Retrofit / Ktor).
   - Menyediakan panduan integrasi Android lengkap di direktori `android_docs/ANDROID_INTEGRATION_GUIDE.md`.

---

## 🛠️ Cara Menjalankan Aplikasi

### Persyaratan
- Python 3.10+ (atau gunakan `uv`)

### Langkah Menjalankan:
```bash
# 1. Masuk ke direktori proyek
cd i:\budgeting

# 2. Aktifkan virtual environment (jika belum aktif)
.\.venv\Scripts\Activate.ps1

# 3. Jalankan server
python run.py
```

Setelah server berjalan:
- **Akses Dashboard Web**: Buka browser di [http://localhost:8000](http://localhost:8000)
- **Akses Dokumentasi API Swagger**: Buka di [http://localhost:8000/docs](http://localhost:8000/docs)
- **Akses dari Android Emulator**: Gunakan base URL `http://10.0.2.2:8000`

---

## 📱 Ringkasan Endpoint REST API untuk Android

| Metode | Endpoint | Deskripsi |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Cek status kesehatan backend |
| `GET` | `/api/analytics/summary?month_year=YYYY-MM` | Ringkasan keuangan, cashflow, rasio gaji vs sampingan |
| `GET` | `/api/analytics/category-breakdown?month_year=YYYY-MM` | Rekap belanja per kategori vs batas budget |
| `GET` | `/api/analytics/jateng-comparison?month_year=YYYY-MM` | Analisis perbandingan belanja riil vs acuan Jateng |
| `GET` | `/api/analytics/daily-trend?month_year=YYYY-MM` | Tren harian pengeluaran dan pemasukan |
| `GET` | `/api/analytics/insights?month_year=YYYY-MM` | Rekomendasi keuangan cerdas otomatis |
| `GET` | `/api/incomes?income_type=...&month_year=...` | Ambil daftar pemasukan |
| `POST`| `/api/incomes` | Tambah pemasukan baru (gaji/sampingan) |
| `PUT` | `/api/incomes/{id}` | Edit pemasukan |
| `DELETE`| `/api/incomes/{id}` | Hapus pemasukan |
| `GET` | `/api/expenses?category=...&month_year=...` | Ambil daftar pengeluaran |
| `POST`| `/api/expenses` | Catat pengeluaran baru |
| `PUT` | `/api/expenses/{id}` | Edit pengeluaran |
| `DELETE`| `/api/expenses/{id}` | Hapus pengeluaran |
| `GET` | `/api/prices?category=...&search=...` | Ambil katalog harga acuan Jateng & custom |
| `POST`| `/api/prices` | Tambah komoditas custom baru |
| `PUT` | `/api/prices/{id}` | Edit harga acuan komoditas |
| `GET` | `/api/budgets?month_year=YYYY-MM` | Ambil target anggaran bulanan |
| `POST`| `/api/budgets` | Pasang batas anggaran bulanan |
