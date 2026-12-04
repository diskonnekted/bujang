"""
Data acuan ekonomi makro & mikro Jawa Tengah.

Semua angka adalah ESTIMASI ACUAN untuk keperluan simulasi/edukasi,
bukan angka resmi real-time. Sumber pola: BPS Jateng, BI, Disperindag, Bapanas.
"""

# 1. INDIKATOR MONETER & MAKRO INDONESIA / JAWA TENGAH
MACRO_INDICATORS = [
    {
        "key": "bi_rate",
        "label": "BI Rate (Suku Bunga Acuan)",
        "value": 6.00,
        "unit": "%",
        "period": "18 November 2026",
        "source": "Bank Indonesia",
        "trend": "naik",
        "delta_pct": 0.25,
        "note": "Rapat Dewan Gubernur menaikkan 25 bps dari 5,75% ke 6,00%.",
    },
    {
        "key": "inflasi_jateng",
        "label": "Inflasi Tahunan Jawa Tengah",
        "value": 2.41,
        "unit": "%",
        "period": "periode rilis terakhir",
        "source": "BPS Jawa Tengah (rilis bulanan)",
        "trend": "stabil",
        "delta_pct": -0.12,
        "note": "Masih dalam target sasaran inflasi nasional 2,5% ± 1%.",
    },
    {
        "key": "kurs_usd",
        "label": "Kurs USD / IDR",
        "value": 18413,
        "unit": "Rp",
        "period": "data pasar terakhir",
        "source": "open.er-api.com (diperbarui otomatis)",
        "trend": "naik",
        "delta_pct": 3.1,
        "note": "Angka ini selalu diambil live dari API kurs; referensi awal Rp 16.650.",
    },
    {
        "key": "cadangan_devisa",
        "label": "Cadangan Devisa Nasional",
        "value": 149.2,
        "unit": "miliar USD",
        "period": "periode rilis terakhir",
        "source": "Bank Indonesia (rilis bulanan)",
        "trend": "stabil",
        "delta_pct": 0.8,
        "note": "Setara 6,3 bulan impor — bantalan terhadap gejolak kurs.",
    },
    {
        "key": "ump_jateng",
        "label": "UMP Jawa Tengah 2026",
        "value": 2325000,
        "unit": "Rp/bulan",
        "period": "TA 2026",
        "source": "Pemprov Jawa Tengah",
        "trend": "naik",
        "delta_pct": 6.2,
        "note": "Acuan upah minimum; di bawah Kab. Semarang/Kota Semarang.",
    },
    {
        "key": "tpt_jateng",
        "label": "Tingkat Pengangguran Terbuka",
        "value": 4.24,
        "unit": "%",
        "period": "Februari 2026",
        "source": "BPS Jawa Tengah (Sakernas)",
        "trend": "turun",
        "delta_pct": -0.41,
        "note": "Turun dari 4,65% (Agustus 2025). Serapan kerja membaik di manufaktur & jasa.",
    },
]

# Hanya 2 angka di atas yang terverifikasi live (BI Rate & Kurs USD).
# Sisanya adalah angka acuan yang harus diperbarui manual saat rilis BPS/Disnaker baru.
LIVE_KEYS = {"bi_rate", "kurs_usd"}

# Garis kemiskinan & pengeluaran acuan
POVERTY_LINE_JATENG = 486_000  # Rp/kapita/bulan (estimasi 2026)
UMP_REFERENCE = 2_325_000

# 2. KOMODITAS BELANJA YANG TERPAPAR DOLAR
# import_share = porsi biaya yang terpengaruh langsung perubahan kurs
IMPORTED_COMMODITIES = [
    {
        "name": "Gandum / Terigu (industri mie, roti, bakery)",
        "category": "Pangan Pokok",
        "origin": "Australia, Kanada, Ukraina",
        "import_share": 1.00,
        "consumption_share": 0.055,
        "note": "100% gandum Indonesia impor — mie instan & roti ikut naik saat dolar menguat.",
    },
    {
        "name": "Kedelai (tempe, tahu, kecap)",
        "category": "Pangan Pokok",
        "origin": "Amerika Serikat, Brasil",
        "import_share": 0.90,
        "consumption_share": 0.070,
        "note": "~90% kebutuhan kedelai nasional impor; tempe-tahu tertekan langsung.",
    },
    {
        "name": "Bawang Putih",
        "category": "Bumbu Dapur",
        "origin": "China",
        "import_share": 0.95,
        "consumption_share": 0.030,
        "note": "Hampir seluruh bawang putih nasional dari China.",
    },
    {
        "name": "BBM Nonsubsidi (Pertamax, Solar Industri)",
        "category": "Transportasi & Energi",
        "origin": "Singapura, Timur Tengah",
        "import_share": 0.75,
        "consumption_share": 0.090,
        "note": "Harga BBM nonsubsidi mengikuti pergerakan dolar & harga minyak dunia.",
    },
    {
        "name": "LPG Nonsubsidi (12 kg)",
        "category": "Energi Rumah Tangga",
        "origin": "Timur Tengah",
        "import_share": 0.70,
        "consumption_share": 0.045,
        "note": "LPG 12 kg melayani kelas menengah; LPG 3 kg bersubsidi relatif terlindungi.",
    },
    {
        "name": "Susu & Produk Olahan Susu (impor)",
        "category": "Protein & Bayi",
        "origin": "Selandia Baru, Australia",
        "import_share": 0.85,
        "consumption_share": 0.040,
        "note": "Susu bubuk, keju, mentega; susu bayi sangat sensitif.",
    },
    {
        "name": "Obat-obatan & Alkes",
        "category": "Kesehatan",
        "origin": "India, China, Eropa",
        "import_share": 0.90,
        "consumption_share": 0.035,
        "note": "Bahan baku farmasi & alat kesehatan mayoritas impor.",
    },
    {
        "name": "Elektronik & Ponsel",
        "category": "Sekunder",
        "origin": "China, Vietnam, Korea",
        "import_share": 0.80,
        "consumption_share": 0.030,
        "note": "Barang tahan lama; dampak kurs terasa saat pembelian, bukan bulanan.",
    },
    {
        "name": "Pupuk & Bibit Pertanian",
        "category": "Produksi Tani",
        "origin": "China, Eropa",
        "import_share": 0.60,
        "consumption_share": 0.025,
        "note": "Relevan untuk petani Jateng — biaya produksi mengikuti kurs.",
    },
]

# 3. STRUKTUR BIAYA MINIMAL BULANAN PENDUDUK JAWA TENGAH
# Acuan: pola SUSENAS BPS yang disederhanakan.
# import_share di sini = sensitivitas pos tersebut terhadap kurs dolar.
MINIMUM_MONTHLY_BASELINE = [
    {"key": "makan_minum", "label": "Makanan & Minuman", "amount": 720_000, "import_share": 0.18, "ess": True},
    {"key": "perumahan", "label": "Perumahan & Utilitas (listrik, air)", "amount": 430_000, "import_share": 0.12, "ess": True},
    {"key": "transport", "label": "Transportasi", "amount": 220_000, "import_share": 0.35, "ess": True},
    {"key": "kesehatan", "label": "Kesehatan", "amount": 85_000, "import_share": 0.30, "ess": True},
    {"key": "pendidikan", "label": "Pendidikan", "amount": 90_000, "import_share": 0.08, "ess": True},
    {"key": "komunikasi", "label": "Komunikasi & Internet", "amount": 105_000, "import_share": 0.20, "ess": False},
    {"key": "kebersihan", "label": "Kebersihan & Perawatan Diri", "amount": 75_000, "import_share": 0.25, "ess": False},
    {"key": "pakaian", "label": "Pakaian & Alas Kaki", "amount": 70_000, "import_share": 0.45, "ess": False},
    {"key": "misc", "label": "Sosial, Jajan & Cadangan", "amount": 130_000, "import_share": 0.10, "ess": False},
]

# Total basis 1 penduduk = Rp 1.925.000 (sekitar 83% UMP Jateng) — realistis untuk "minimal wajar".

SCENARIOS = {
    "hemat": {"label": "Hemat / Minimal", "multiplier": 0.85, "desc": "Masak sendiri, transportasi motor, utilitas minimal."},
    "normal": {"label": "Normal / Wajar", "multiplier": 1.00, "desc": "Pola konsumsi umum pekerja lajang Jateng."},
    "pesimis": {"label": "Pesimis / Tertekan", "multiplier": 1.22, "desc": "Kos kota besar, makan luar, kurs melemah & inflasi tinggi."},
}

# Rentang pergerakan kurs untuk grafik simulasi
USD_SCENARIO_POINTS = [15500, 16000, 16300, 16650, 17000, 17500, 18000, 18500]
