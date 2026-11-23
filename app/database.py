import sqlite3
import os
from pathlib import Path
from contextlib import contextmanager

BASE_DIR = Path(__file__).resolve().parent.parent
DB_DIR = BASE_DIR / "data"
DB_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DB_DIR / "budget.db"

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

        # Indexes for high performance isolation
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_incomes_user ON incomes(user_id, date);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_expenses_user ON expenses(user_id, date);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_budgets_user ON budgets(user_id, month_year);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);")
