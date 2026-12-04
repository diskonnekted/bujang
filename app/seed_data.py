import sqlite3
from typing import List, Dict, Any
from app.auth import hash_password

CENTRAL_JAVA_PRICE_SEED: List[Dict[str, Any]] = [
    # 1. Sembako & Bahan Pangan Pokok
    {
        "name": "Beras Premium C4 / IR64",
        "category": "Pangan & Sembako",
        "region": "Jawa Tengah (Umum)",
        "unit": "kg",
        "standard_price": 14500.0,
        "price_min": 13500.0,
        "price_max": 16000.0,
        "is_custom": 0,
        "notes": "Acuan beras medium-super pasar tradisional Jateng (Solo, Semarang, Banyumas)"
    },
    {
        "name": "Beras Medium Pasar",
        "category": "Pangan & Sembako",
        "region": "Jawa Tengah (Umum)",
        "unit": "kg",
        "standard_price": 12800.0,
        "price_min": 12000.0,
        "price_max": 13500.0,
        "is_custom": 0,
        "notes": "Standar SPHP Bulog / beras medium pasar lokal"
    },
    {
        "name": "Minyak Goreng MinyaKita",
        "category": "Pangan & Sembako",
        "region": "Jawa Tengah (Umum)",
        "unit": "liter",
        "standard_price": 16000.0,
        "price_min": 15700.0,
        "price_max": 17000.0,
        "is_custom": 0,
        "notes": "HET resmi pemerintah untuk minyakita kemasan bantal/botol"
    },
    {
        "name": "Minyak Goreng Kemasan Premium",
        "category": "Pangan & Sembako",
        "region": "Jawa Tengah (Umum)",
        "unit": "pouch 2 liter",
        "standard_price": 36000.0,
        "price_min": 33000.0,
        "price_max": 40000.0,
        "is_custom": 0,
        "notes": "Bimoli / Tropical / Sania pouch 2L di minimarket/supermarket Jateng"
    },
    {
        "name": "Telur Ayam Ras",
        "category": "Pangan & Sembako",
        "region": "Jawa Tengah (Umum)",
        "unit": "kg",
        "standard_price": 27500.0,
        "price_min": 25000.0,
        "price_max": 30000.0,
        "is_custom": 0,
        "notes": "Harga kandang & pasar peternak Kendal/Blitar/Banyumas (rata-rata 16 butir per kg)"
    },
    {
        "name": "Gula Pasir Kristal Putih",
        "category": "Pangan & Sembako",
        "region": "Jawa Tengah (Umum)",
        "unit": "kg",
        "standard_price": 17500.0,
        "price_min": 16500.0,
        "price_max": 18500.0,
        "is_custom": 0,
        "notes": "Gula pasir curah/kemasan Gulaku di pasar Jateng"
    },
    {
        "name": "Tepung Terigu Serbaguna",
        "category": "Pangan & Sembako",
        "region": "Jawa Tengah (Umum)",
        "unit": "kg",
        "standard_price": 12000.0,
        "price_min": 11000.0,
        "price_max": 13500.0,
        "is_custom": 0,
        "notes": "Segitiga Biru / Mila kemasan 1 kg"
    },

    # 2. Lauk Pauk & Protein
    {
        "name": "Daging Ayam Broiler / Potong",
        "category": "Lauk Pauk & Protein",
        "region": "Jawa Tengah (Umum)",
        "unit": "kg",
        "standard_price": 34000.0,
        "price_min": 31000.0,
        "price_max": 38000.0,
        "is_custom": 0,
        "notes": "Karkas utuh ayam potong segar pasar tradisional"
    },
    {
        "name": "Daging Sapi Segar Kualitas 1",
        "category": "Lauk Pauk & Protein",
        "region": "Jawa Tengah (Umum)",
        "unit": "kg",
        "standard_price": 130000.0,
        "price_min": 125000.0,
        "price_max": 140000.0,
        "is_custom": 0,
        "notes": "Daging paha / has luar sapi lokal Boyolali / Salatiga"
    },
    {
        "name": "Ikan Bandeng Segar",
        "category": "Lauk Pauk & Protein",
        "region": "Semarang & Pantura",
        "unit": "kg",
        "standard_price": 32000.0,
        "price_min": 28000.0,
        "price_max": 36000.0,
        "is_custom": 0,
        "notes": "Bandeng tambak segar pesisir Semarang/Pati/Jepara isi 4-5 ekor"
    },
    {
        "name": "Ikan Lele Segar",
        "category": "Lauk Pauk & Protein",
        "region": "Jawa Tengah (Umum)",
        "unit": "kg",
        "standard_price": 24000.0,
        "price_min": 22000.0,
        "price_max": 27000.0,
        "is_custom": 0,
        "notes": "Lele budidaya lokal (isi 6-8 ekor per kg)"
    },
    {
        "name": "Tahu Putih / Kuning Sutra",
        "category": "Lauk Pauk & Protein",
        "region": "Jawa Tengah (Umum)",
        "unit": "bungkus (10 pcs)",
        "standard_price": 6000.0,
        "price_min": 5000.0,
        "price_max": 8000.0,
        "is_custom": 0,
        "notes": "Tahu segar khas pasar tradisional Jateng"
    },
    {
        "name": "Tempe Daun / Plastik Papan",
        "category": "Lauk Pauk & Protein",
        "region": "Jawa Tengah (Umum)",
        "unit": "papan besar",
        "standard_price": 5000.0,
        "price_min": 4000.0,
        "price_max": 7000.0,
        "is_custom": 0,
        "notes": "Tempe kedelai segar ukuran sedang-besar"
    },

    # 3. Sayuran & Bumbu Dapur
    {
        "name": "Bawang Merah Brebes Super",
        "category": "Sayur & Bumbu",
        "region": "Jawa Tengah (Brebes/Umum)",
        "unit": "kg",
        "standard_price": 32000.0,
        "price_min": 26000.0,
        "price_max": 40000.0,
        "is_custom": 0,
        "notes": "Bawang merah Brebes asli kupas kulit luar"
    },
    {
        "name": "Bawang Putih Kating",
        "category": "Sayur & Bumbu",
        "region": "Jawa Tengah (Umum)",
        "unit": "kg",
        "standard_price": 38000.0,
        "price_min": 34000.0,
        "price_max": 44000.0,
        "is_custom": 0,
        "notes": "Bawang putih kating wangi kualitas super"
    },
    {
        "name": "Cabai Rawit Merah (Setan)",
        "category": "Sayur & Bumbu",
        "region": "Jawa Tengah (Umum)",
        "unit": "kg",
        "standard_price": 45000.0,
        "price_min": 35000.0,
        "price_max": 65000.0,
        "is_custom": 0,
        "notes": "Cabai rawit merah pedas (fluktuatif tergantung musim hujan)"
    },
    {
        "name": "Cabai Merah Keriting",
        "category": "Sayur & Bumbu",
        "region": "Jawa Tengah (Umum)",
        "unit": "kg",
        "standard_price": 35000.0,
        "price_min": 28000.0,
        "price_max": 45000.0,
        "is_custom": 0,
        "notes": "Cabai keriting merah segar hasil tani Temanggung/Wonosobo"
    },
    {
        "name": "Sayur Bayam / Kangkung",
        "category": "Sayur & Bumbu",
        "region": "Jawa Tengah (Umum)",
        "unit": "ikat",
        "standard_price": 2500.0,
        "price_min": 2000.0,
        "price_max": 3500.0,
        "is_custom": 0,
        "notes": "Sayur daun segar petani lokal"
    },
    {
        "name": "Tomat Buah / Sayur",
        "category": "Sayur & Bumbu",
        "region": "Jawa Tengah (Umum)",
        "unit": "kg",
        "standard_price": 10000.0,
        "price_min": 7000.0,
        "price_max": 14000.0,
        "is_custom": 0,
        "notes": "Tomat merah segar Bandungan/Wonosobo"
    },

    # 4. Utilitas & Energi Rumah Tangga
    {
        "name": "Gas LPG 3 Kg Bersubsidi (Melon)",
        "category": "Tagihan & Utilitas",
        "region": "Jawa Tengah (Umum)",
        "unit": "tabung refill",
        "standard_price": 18000.0,
        "price_min": 17000.0,
        "price_max": 21000.0,
        "is_custom": 0,
        "notes": "HET pangkalan resmi Jawa Tengah Rp 18.000 (eceran toko Rp 20.000)"
    },
    {
        "name": "Gas Bright Gas 12 Kg",
        "category": "Tagihan & Utilitas",
        "region": "Jawa Tengah (Umum)",
        "unit": "tabung refill",
        "standard_price": 215000.0,
        "price_min": 210000.0,
        "price_max": 225000.0,
        "is_custom": 0,
        "notes": "Refill resmi Bright Gas Pertamina 12 kg"
    },
    {
        "name": "Air Galon Aqua Asli (Refill 19L)",
        "category": "Tagihan & Utilitas",
        "region": "Jawa Tengah (Umum)",
        "unit": "galon",
        "standard_price": 20000.0,
        "price_min": 19000.0,
        "price_max": 22000.0,
        "is_custom": 0,
        "notes": "Refill resmi air mineral Aqua galon 19 Liter"
    },
    {
        "name": "Air Galon Depot Isi Ulang RO",
        "category": "Tagihan & Utilitas",
        "region": "Jawa Tengah (Umum)",
        "unit": "galon",
        "standard_price": 6000.0,
        "price_min": 5000.0,
        "price_max": 8000.0,
        "is_custom": 0,
        "notes": "Air isi ulang depot reverse osmosis lokal"
    },
    {
        "name": "Token Listrik PLN R1 900 VA (100 kWh)",
        "category": "Tagihan & Utilitas",
        "region": "Jawa Tengah (Umum)",
        "unit": "100 kWh",
        "standard_price": 135200.0,
        "price_min": 135200.0,
        "price_max": 137500.0,
        "is_custom": 0,
        "notes": "Tarif resmi PLN non-subsidi per kWh Rp 1.352 + biaya admin"
    },
    {
        "name": "Token Listrik PLN R1 1300 VA (100 kWh)",
        "category": "Tagihan & Utilitas",
        "region": "Jawa Tengah (Umum)",
        "unit": "100 kWh",
        "standard_price": 144470.0,
        "price_min": 144470.0,
        "price_max": 147500.0,
        "is_custom": 0,
        "notes": "Tarif resmi PLN per kWh Rp 1.444,70 + biaya admin"
    },
    {
        "name": "Tagihan Air PDAM Rumah Tangga Jateng",
        "category": "Tagihan & Utilitas",
        "region": "Jawa Tengah (Semarang/Solo/Bms)",
        "unit": "bulan",
        "standard_price": 75000.0,
        "price_min": 45000.0,
        "price_max": 130000.0,
        "is_custom": 0,
        "notes": "Rata-rata tagihan air pemakaian 15-20 m3 per bulan keluarga kecil"
    },
    {
        "name": "Internet Fiber Rumah 30-50 Mbps",
        "category": "Tagihan & Utilitas",
        "region": "Jawa Tengah (Umum)",
        "unit": "bulan",
        "standard_price": 265000.0,
        "price_min": 210000.0,
        "price_max": 330000.0,
        "is_custom": 0,
        "notes": "Paket WiFi Indihome/Biznet/Iconnet/FirstMedia Jateng"
    },

    # 5. Bahan Bakar & Transportasi
    {
        "name": "BBM Pertalite (RON 90)",
        "category": "Transportasi",
        "region": "Jawa Tengah (Nasional)",
        "unit": "liter",
        "standard_price": 10000.0,
        "price_min": 10000.0,
        "price_max": 10000.0,
        "is_custom": 0,
        "notes": "Harga resmi SPBU Pertamina subsidi"
    },
    {
        "name": "BBM Pertamax (RON 92)",
        "category": "Transportasi",
        "region": "Jawa Tengah",
        "unit": "liter",
        "standard_price": 15950.0,
        "price_min": 15950.0,
        "price_max": 15950.0,
        "is_custom": 0,
        "notes": "Harga live MyPertamina per 2026-12-04 (Jawa Tengah)"
    },
    {
        "name": "Servis Rutin & Ganti Oli Motor Matic",
        "category": "Transportasi",
        "region": "Jawa Tengah (Umum)",
        "unit": "servis",
        "standard_price": 85000.0,
        "price_min": 75000.0,
        "price_max": 105000.0,
        "is_custom": 0,
        "notes": "Biaya jasa tune-up + oli MPX/Yamalube di bengkel resmi/umum"
    },

    # 6. Kebutuhan Sanitasi & Perlengkapan Rumah
    {
        "name": "Sabun Cuci Piring Cair 650-700ml",
        "category": "Kebersihan & Rumah Tangga",
        "region": "Jawa Tengah (Umum)",
        "unit": "pouch refill",
        "standard_price": 13500.0,
        "price_min": 12000.0,
        "price_max": 15500.0,
        "is_custom": 0,
        "notes": "Sunlight / Mama Lemon kemasan hemat refill"
    },
    {
        "name": "Deterjen Bubuk / Cair 750-800gr",
        "category": "Kebersihan & Rumah Tangga",
        "region": "Jawa Tengah (Umum)",
        "unit": "kemasan",
        "standard_price": 19000.0,
        "price_min": 17000.0,
        "price_max": 23000.0,
        "is_custom": 0,
        "notes": "Rinso / Daia / Attack pemakaian 2-3 minggu"
    },
    {
        "name": "Sabun Mandi Cair Refill 450ml",
        "category": "Kebersihan & Rumah Tangga",
        "region": "Jawa Tengah (Umum)",
        "unit": "pouch refill",
        "standard_price": 22000.0,
        "price_min": 19000.0,
        "price_max": 27000.0,
        "is_custom": 0,
        "notes": "Biore / Lifebuoy / Dettol sabun cair keluarga"
    },

    # 7. Konsumsi Harian & Makan di Luar
    {
        "name": "Makan Angkringan / Nasi Kucing Komplit",
        "category": "Konsumsi & Jajan",
        "region": "Solo / Semarang / Joglosemar",
        "unit": "porsi",
        "standard_price": 12000.0,
        "price_min": 8000.0,
        "price_max": 16000.0,
        "is_custom": 0,
        "notes": "2 nasi kucing + 2 sundukan sate puyuh/usus + es teh manis"
    },
    {
        "name": "Makan Warung Ramesan / Warteg Lengkap",
        "category": "Konsumsi & Jajan",
        "region": "Jawa Tengah (Umum)",
        "unit": "porsi",
        "standard_price": 17000.0,
        "price_min": 13000.0,
        "price_max": 23000.0,
        "is_custom": 0,
        "notes": "Nasi + sayur + ayam/ikan goreng + tempe orek + minum"
    }
]

INITIAL_INCOMES = [
    {
        "title": "Gaji Pokok Bulanan (PT Sinergi Sejahtera)",
        "category": "Gaji Utama",
        "income_type": "salary",
        "amount": 5500000.0,
        "date": "2026-11-01",
        "source_or_client": "Kantor Utama",
        "notes": "Transfer gaji bulanan reguler"
    },
    {
        "title": "Jasa Freelance Web Desain UMKM Semarang",
        "category": "Pekerjaan Sampingan",
        "income_type": "side_income",
        "amount": 1800000.0,
        "date": "2026-11-08",
        "source_or_client": "Klien Toko Batik Online",
        "notes": "Pembuatan landing page toko oleh-oleh khas Jateng"
    },
    {
        "title": "Hasil Penjualan Sambal Kemasan (Usaha Rumahan)",
        "category": "Usaha Sampingan",
        "income_type": "side_income",
        "amount": 950000.0,
        "date": "2026-11-15",
        "source_or_client": "Pesanan WhatsApp & Marketplace",
        "notes": "Batch penjualan sambal bawang dan cumi 40 botol"
    },
    {
        "title": "Bagi Hasil / Dividen Reksadana Pasar Uang",
        "category": "Investasi & Pasif",
        "income_type": "investment",
        "amount": 250000.0,
        "date": "2026-11-20",
        "source_or_client": "Aplikasi Bibit / Reksadana",
        "notes": "Imbal hasil passive income bulanan"
    }
]

INITIAL_EXPENSES = [
    {
        "title": "Belanja Beras C4 Premium & Minyakita",
        "category": "Pangan & Sembako",
        "amount": 177000.0,
        "quantity": 10.0,
        "unit": "kg beras + 2L minyak",
        "unit_price": 14500.0,
        "price_reference_id": 1,
        "date": "2026-11-02",
        "payment_method": "Tunai",
        "notes": "Beras 10 kg Rp 145.000 + 2 liter MinyaKita Rp 32.000"
    },
    {
        "title": "Token Listrik Rumah 1300 VA",
        "category": "Tagihan & Utilitas",
        "amount": 250000.0,
        "quantity": 1.0,
        "unit": "bulan",
        "unit_price": 250000.0,
        "price_reference_id": 24,
        "date": "2026-11-03",
        "payment_method": "Transfer Bank",
        "notes": "Token PLN via m-banking"
    },
    {
        "title": "Tagihan WiFi Indihome Rumah",
        "category": "Tagihan & Utilitas",
        "amount": 285000.0,
        "quantity": 1.0,
        "unit": "bulan",
        "unit_price": 285000.0,
        "price_reference_id": 26,
        "date": "2026-11-05",
        "payment_method": "QRIS",
        "notes": "Paket 30 Mbps"
    },
    {
        "title": "Belanja Protein Mingguan (Ayam & Telur)",
        "category": "Lauk Pauk & Protein",
        "amount": 123000.0,
        "quantity": 2.0,
        "unit": "kg",
        "unit_price": 34000.0,
        "price_reference_id": 8,
        "date": "2026-11-07",
        "payment_method": "Tunai",
        "notes": "2 kg Ayam potong (Rp 68.000) + 2 kg Telur (Rp 55.000)"
    },
    {
        "title": "Isi Bensin Pertalite Motor",
        "category": "Transportasi",
        "amount": 50000.0,
        "quantity": 5.0,
        "unit": "liter",
        "unit_price": 10000.0,
        "price_reference_id": 27,
        "date": "2026-11-09",
        "payment_method": "QRIS",
        "notes": "BBM motor harian kantor"
    },
    {
        "title": "Refill Gas LPG 3 Kg (2 Tabung)",
        "category": "Tagihan & Utilitas",
        "amount": 38000.0,
        "quantity": 2.0,
        "unit": "tabung",
        "unit_price": 19000.0,
        "price_reference_id": 20,
        "date": "2026-11-12",
        "payment_method": "Tunai",
        "notes": "Beli di toko tetangga Rp 19.000/tabung"
    },
    {
        "title": "Belanja Bumbu Dapur & Sayuran Segar",
        "category": "Sayur & Bumbu",
        "amount": 65000.0,
        "quantity": 1.0,
        "unit": "paket sayur",
        "unit_price": 65000.0,
        "price_reference_id": 14,
        "date": "2026-11-14",
        "payment_method": "Tunai",
        "notes": "Bawang merah 1/2 kg, cabai rawit 1/4 kg, sayur kangkung, tahu tempe"
    },
    {
        "title": "Makan Malam Keluarga Luar Rumah",
        "category": "Konsumsi & Jajan",
        "amount": 115000.0,
        "quantity": 1.0,
        "unit": "makan bersama",
        "unit_price": 115000.0,
        "price_reference_id": 34,
        "date": "2026-11-16",
        "payment_method": "QRIS",
        "notes": "Ayam bakar & es kelapa muda di warung tenda lokal"
    },
    {
        "title": "Servis Motor & Ganti Oli Rutin",
        "category": "Transportasi",
        "amount": 88000.0,
        "quantity": 1.0,
        "unit": "servis",
        "unit_price": 88000.0,
        "price_reference_id": 29,
        "date": "2026-11-18",
        "payment_method": "Debit ATM",
        "notes": "Ganti oli gardan & oli mesin matic"
    }
]

INITIAL_BUDGETS = [
    {"category": "Pangan & Sembako", "monthly_limit": 1500000.0, "month_year": "2026-11"},
    {"category": "Lauk Pauk & Protein", "monthly_limit": 900000.0, "month_year": "2026-11"},
    {"category": "Sayur & Bumbu", "monthly_limit": 400000.0, "month_year": "2026-11"},
    {"category": "Tagihan & Utilitas", "monthly_limit": 950000.0, "month_year": "2026-11"},
    {"category": "Transportasi", "monthly_limit": 500000.0, "month_year": "2026-11"},
    {"category": "Kebersihan & Rumah Tangga", "monthly_limit": 250000.0, "month_year": "2026-11"},
    {"category": "Konsumsi & Jajan", "monthly_limit": 600000.0, "month_year": "2026-11"}
]

def seed_database(conn: sqlite3.Connection):
    """Populates the database with default user, Central Java price references, and sample user data."""
    cursor = conn.cursor()
    
    # 1. Seed Demo User (Budi Santoso)
    cursor.execute("SELECT COUNT(*) FROM users;")
    user_count = cursor.fetchone()[0]
    default_user_id = 1
    if user_count == 0:
        hashed_pwd = hash_password("password123")
        cursor.execute("""
            INSERT INTO users (id, name, email, password_hash)
            VALUES (1, 'Budi Santoso (Semarang)', 'budi@jateng.id', ?)
        """, (hashed_pwd,))
        default_user_id = 1
    else:
        cursor.execute("SELECT id FROM users ORDER BY id ASC LIMIT 1;")
        default_user_id = cursor.fetchone()[0]

    # 2. Seed Central Java Price References (Global, is_custom=0, user_id=NULL)
    cursor.execute("SELECT COUNT(*) FROM price_references WHERE is_custom = 0;")
    price_count = cursor.fetchone()[0]
    if price_count == 0:
        for p in CENTRAL_JAVA_PRICE_SEED:
            cursor.execute("""
                INSERT INTO price_references 
                (name, category, region, unit, standard_price, price_min, price_max, is_custom, user_id, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, ?)
            """, (
                p["name"], p["category"], p["region"], p["unit"],
                p["standard_price"], p["price_min"], p["price_max"],
                0, p["notes"]
            ))
            
    # 3. Seed Incomes for default demo user
    cursor.execute("SELECT COUNT(*) FROM incomes WHERE user_id = ?;", (default_user_id,))
    income_count = cursor.fetchone()[0]
    if income_count == 0:
        for inc in INITIAL_INCOMES:
            cursor.execute("""
                INSERT INTO incomes (user_id, title, category, income_type, amount, date, source_or_client, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                default_user_id, inc["title"], inc["category"], inc["income_type"],
                inc["amount"], inc["date"], inc["source_or_client"], inc["notes"]
            ))
            
    # 4. Seed Expenses for default demo user
    cursor.execute("SELECT COUNT(*) FROM expenses WHERE user_id = ?;", (default_user_id,))
    expense_count = cursor.fetchone()[0]
    if expense_count == 0:
        for exp in INITIAL_EXPENSES:
            cursor.execute("""
                INSERT INTO expenses 
                (user_id, title, category, amount, quantity, unit, unit_price, price_reference_id, date, payment_method, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                default_user_id, exp["title"], exp["category"], exp["amount"],
                exp.get("quantity", 1.0), exp.get("unit", ""),
                exp.get("unit_price", exp["amount"]),
                exp.get("price_reference_id"), exp["date"],
                exp.get("payment_method", "Tunai"), exp.get("notes", "")
            ))
            
    # 5. Seed Budgets for default demo user
    cursor.execute("SELECT COUNT(*) FROM budgets WHERE user_id = ?;", (default_user_id,))
    budget_count = cursor.fetchone()[0]
    if budget_count == 0:
        for b in INITIAL_BUDGETS:
            cursor.execute("""
                INSERT OR IGNORE INTO budgets (user_id, category, monthly_limit, month_year)
                VALUES (?, ?, ?, ?)
            """, (default_user_id, b["category"], b["monthly_limit"], b["month_year"]))
