from pydantic import BaseModel, Field, EmailStr
from typing import Optional, List, Dict, Any
from datetime import date

# ----------------- AUTH & USER -----------------
class UserRegister(BaseModel):
    name: str = Field(..., min_length=2, description="Nama lengkap pengguna, cth: Budi Santoso")
    email: str = Field(..., description="Alamat email unik pengguna")
    password: str = Field(..., min_length=6, description="Password minimal 6 karakter")

class UserLogin(BaseModel):
    email: str = Field(..., description="Email terdaftar")
    password: str = Field(..., description="Password pengguna")

class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    created_at: str

    class Config:
        from_attributes = True

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse

# ----------------- INCOMES -----------------
class IncomeBase(BaseModel):
    title: str = Field(..., description="Nama atau deskripsi pemasukan, cth: Gaji Kantor, Project Freelance")
    category: str = Field(..., description="Kategori pemasukan, cth: Gaji Utama, Pekerjaan Sampingan, Usaha Sampingan, Investasi, Bonus")
    income_type: str = Field(default="salary", description="'salary' (gaji utama), 'side_income' (sampingan), 'investment' (investasi), 'other' (lain-lain)")
    amount: float = Field(..., gt=0, description="Nominal pemasukan dalam Rupiah")
    date: str = Field(default_factory=lambda: date.today().isoformat(), description="Tanggal transaksi (YYYY-MM-DD)")
    source_or_client: Optional[str] = Field(None, description="Pemberi kerja / Klien / Sumber pemasukan")
    notes: Optional[str] = Field(None, description="Catatan tambahan")

class IncomeCreate(IncomeBase):
    pass

class IncomeUpdate(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    income_type: Optional[str] = None
    amount: Optional[float] = Field(None, gt=0)
    date: Optional[str] = None
    source_or_client: Optional[str] = None
    notes: Optional[str] = None

class IncomeResponse(IncomeBase):
    id: int
    user_id: int
    created_at: str

    class Config:
        from_attributes = True

# ----------------- EXPENSES -----------------
class ExpenseBase(BaseModel):
    title: str = Field(..., description="Nama atau deskripsi pengeluaran, cth: Belanja Beras & Telur")
    category: str = Field(..., description="Kategori pengeluaran, cth: Pangan & Sembako, Tagihan & Utilitas, Transportasi")
    amount: float = Field(..., gt=0, description="Total nominal pengeluaran dalam Rupiah")
    quantity: Optional[float] = Field(1.0, gt=0, description="Jumlah kuantitas barang dibeli")
    unit: Optional[str] = Field(None, description="Satuan, cth: kg, liter, bungkus, bulan")
    unit_price: Optional[float] = Field(None, description="Harga per satuan (opsional)")
    price_reference_id: Optional[int] = Field(None, description="ID acuan harga standar Jawa Tengah jika terkait")
    date: str = Field(default_factory=lambda: date.today().isoformat(), description="Tanggal pengeluaran (YYYY-MM-DD)")
    payment_method: Optional[str] = Field("Tunai", description="Metode pembayaran: Tunai, Transfer Bank, QRIS, Kartu Debit")
    notes: Optional[str] = Field(None, description="Catatan tambahan")

class ExpenseCreate(ExpenseBase):
    pass

class ExpenseUpdate(BaseModel):
    title: Optional[str] = None
    category: Optional[str] = None
    amount: Optional[float] = Field(None, gt=0)
    quantity: Optional[float] = None
    unit: Optional[str] = None
    unit_price: Optional[float] = None
    price_reference_id: Optional[int] = None
    date: Optional[str] = None
    payment_method: Optional[str] = None
    notes: Optional[str] = None

class ExpenseResponse(ExpenseBase):
    id: int
    user_id: int
    created_at: str
    price_reference_name: Optional[str] = None
    benchmark_price: Optional[float] = None
    benchmark_unit: Optional[str] = None

    class Config:
        from_attributes = True

# ----------------- PRICE REFERENCE (JAWA TENGAH & CUSTOM) -----------------
class PriceReferenceBase(BaseModel):
    name: str = Field(..., description="Nama komoditas/layanan, cth: Beras C4 Premium")
    category: str = Field(..., description="Kategori, cth: Pangan & Sembako, Tagihan & Utilitas, Transportasi")
    region: str = Field("Jawa Tengah (Umum)", description="Wilayah acuan, cth: Jawa Tengah (Umum), Semarang, Solo, Banyumas")
    unit: str = Field(..., description="Satuan ukuran, cth: kg, liter, tabung, kWh, bulan")
    standard_price: float = Field(..., gt=0, description="Harga acuan rata-rata Jawa Tengah dalam Rupiah")
    price_min: Optional[float] = Field(0.0, description="Batas harga minimum di pasar")
    price_max: Optional[float] = Field(0.0, description="Batas harga maksimum di pasar")
    is_custom: Optional[int] = Field(0, description="1 jika ditambahkan kustom oleh pengguna, 0 bawaan Jawa Tengah")
    notes: Optional[str] = Field(None, description="Keterangan komoditas / sumber pasar")

class PriceReferenceCreate(PriceReferenceBase):
    pass

class PriceReferenceUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    region: Optional[str] = None
    unit: Optional[str] = None
    standard_price: Optional[float] = Field(None, gt=0)
    price_min: Optional[float] = None
    price_max: Optional[float] = None
    is_custom: Optional[int] = None
    notes: Optional[str] = None

class PriceReferenceResponse(PriceReferenceBase):
    id: int
    user_id: Optional[int] = None
    updated_at: str
    # Ditandai router bila baris katalog ditimpa harga live MyPertamina.
    fuel_live: bool = False

    class Config:
        from_attributes = True

# ----------------- BUDGETS -----------------
class BudgetBase(BaseModel):
    category: str = Field(..., description="Kategori anggaran")
    monthly_limit: float = Field(..., gt=0, description="Batas alokasi anggaran bulanan")
    # Tanpa pola ini, "2026-13" tersimpan lalu tidak pernah cocok dengan
    # filter month_year di GET/analitik -- anggaran hilang secara misterius.
    month_year: str = Field(..., pattern=r"^\d{4}-(0[1-9]|1[0-2])$",
                            description="Bulan target (YYYY-MM), cth: 2026-11")

class BudgetCreate(BudgetBase):
    pass

class BudgetResponse(BudgetBase):
    id: int
    user_id: int
    spent: Optional[float] = 0.0
    remaining: Optional[float] = 0.0
    percentage: Optional[float] = 0.0
    created_at: str

# ----------------- ANALYTICS -----------------
class AnalyticsSummary(BaseModel):
    month_year: str
    total_income: float
    salary_income: float
    side_income: float
    investment_income: float
    other_income: float
    side_income_percentage: float
    total_expense: float
    net_savings: float
    savings_rate_percentage: float
    daily_average_expense: float
    transaction_count: int

class CategoryBreakdownItem(BaseModel):
    category: str
    total_amount: float
    percentage: float
    budget_limit: Optional[float] = None
    status: str

class BenchmarkComparisonItem(BaseModel):
    expense_id: int
    expense_title: str
    item_name: str
    user_unit_price: float
    benchmark_price: float
    price_diff: float
    diff_percentage: float
    status: str
    unit: str
