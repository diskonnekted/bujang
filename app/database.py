import sqlite3
import os
from pathlib import Path
from contextlib import contextmanager

BASE_DIR = Path(__file__).resolve().parent.parent
DB_DIR = BASE_DIR / "data"
DB_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DB_DIR / "budget.db"


def _budgets_has_user_unique(cursor) -> bool:
    """Benar bila ada index unik yang mencakup (user_id, category, month_year)."""
    cursor.execute("PRAGMA index_list(budgets)")
    for idx in cursor.fetchall():
        if not idx[2]:  # kolom 'unique' dari PRAGMA index_list
            continue
        cursor.execute(f"PRAGMA index_info(\"{idx[1]}\")")
        cols = {row[2] for row in cursor.fetchall()}
        if cols == {"user_id", "category", "month_year"}:
            return True
    return False


def _migrate_budgets_unique(cursor) -> None:
    """Bangun ulang tabel budgets yang constraint uniknya masih lama.

    Database buatan versi sebelum multi-user punya UNIQUE(category, month_year)
    tanpa user_id. CREATE TABLE IF NOT EXISTS tidak memperbaiki tabel yang
    sudah ada dan ALTER TABLE hanya bisa menambah kolom, bukan constraint.
    Akibatnya upsert ON CONFLICT(user_id, ...) tidak cocok dengan constraint
    mana pun dan setiap percobaan simpan anggaran gagal 500.
    """
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='budgets'")
    if not cursor.fetchone():
        return  # database baru; CREATE TABLE di atas sudah benar
    if _budgets_has_user_unique(cursor):
        return

    # Kolom user_id bisa belum ada di tabel yang sangat tua (ALTER TABLE di
    # init_db menambahkannya, tapi migrasi ini juga harus aman dipanggil
    # sendiri). Kalau belum ada, semua baris jatuh ke pemilik default 1.
    cursor.execute("PRAGMA table_info(budgets)")
    cols = {row[1] for row in cursor.fetchall()}
    user_expr = "COALESCE(user_id, 1)" if "user_id" in cols else "1"

    cursor.execute("""
        CREATE TABLE budgets_new (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL DEFAULT 1,
            category TEXT NOT NULL,
            monthly_limit REAL NOT NULL,
            month_year TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(user_id, category, month_year),
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        );
    """)
    # OR IGNORE: kalau DB lama sempat menumpuk dua user pada satu
    # (category, month_year), yang tersisa baris pertama -- bukan error 500.
    cursor.execute(f"""
        INSERT OR IGNORE INTO budgets_new (id, user_id, category, monthly_limit, month_year, created_at)
        SELECT id, {user_expr}, category, monthly_limit, month_year, created_at
        FROM budgets;
    """)
    cursor.execute("DROP TABLE budgets")
    cursor.execute("ALTER TABLE budgets_new RENAME TO budgets")


def get_db_path() -> Path:
    return DB_PATH

@contextmanager
def get_db():
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

def init_db():
    """Initializes tables for multi-user support, incomes, expenses, budgets, and central java price catalog."""
    with get_db() as conn:
        cursor = conn.cursor()
        
        # 1. Users Table (Multi-User Private Accounts)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)

        # 2. Price Catalog (Global Central Java Benchmark + User-specific Custom Items)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS price_references (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                region TEXT NOT NULL DEFAULT 'Jawa Tengah (Umum)',
                unit TEXT NOT NULL,
                standard_price REAL NOT NULL,
                price_min REAL NOT NULL,
                price_max REAL NOT NULL,
                is_custom INTEGER NOT NULL DEFAULT 0,
                user_id INTEGER,
                notes TEXT,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );
        """)
        
        # 3. Incomes (Pemasukan per User)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS incomes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 1,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                income_type TEXT NOT NULL, -- 'salary', 'side_income', 'investment', 'other'
                amount REAL NOT NULL,
                date TEXT NOT NULL, -- YYYY-MM-DD
                source_or_client TEXT,
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );
        """)
        
        # 4. Expenses (Pengeluaran per User)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 1,
                title TEXT NOT NULL,
                category TEXT NOT NULL,
                amount REAL NOT NULL,
                quantity REAL DEFAULT 1.0,
                unit TEXT,
                unit_price REAL,
                price_reference_id INTEGER,
                date TEXT NOT NULL, -- YYYY-MM-DD
                payment_method TEXT DEFAULT 'Tunai',
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE,
                FOREIGN KEY (price_reference_id) REFERENCES price_references (id) ON DELETE SET NULL
            );
        """)
        
        # 5. Monthly Budgets per User
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS budgets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL DEFAULT 1,
                category TEXT NOT NULL,
                monthly_limit REAL NOT NULL,
                month_year TEXT NOT NULL, -- Format 'YYYY-MM'
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(user_id, category, month_year),
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            );
        """)
        
        # Column Migrations (safe alter table if user_id was not yet in existing tables)
        for table, col in [("incomes", "user_id"), ("expenses", "user_id"), ("budgets", "user_id"), ("price_references", "user_id")]:
            try:
                cursor.execute(f"ALTER TABLE {table} ADD COLUMN {col} INTEGER DEFAULT 1;")
            except sqlite3.OperationalError:
                pass # Already exists

        _migrate_budgets_unique(cursor)

        # Indexes for high performance isolation
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_incomes_user ON incomes(user_id, date);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_expenses_user ON expenses(user_id, date);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_budgets_user ON budgets(user_id, month_year);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);")
