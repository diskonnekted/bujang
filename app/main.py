from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pathlib import Path
from contextlib import asynccontextmanager

from app.database import init_db, get_db
from app.seed_data import seed_database
from app.routers import auth, incomes, expenses, prices, budgets, analytics

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize tables and seed reference data
    init_db()
    with get_db() as conn:
        seed_database(conn)
    yield
    # Shutdown logic if any

app = FastAPI(
    title="Bujang - Budget Urip Jawa Tengah",
    description="""
    Backend API & Web App untuk Pencatatan Keuangan dan Rekap Biaya Rumah Tangga (Wilayah Jawa Tengah).
    Nama Aplikasi: **Bujang (Budget Urip Jawa Tengah)**
    
    ### Fitur Utama:
    * **Multi-Pemasukan**: Gaji Pokok, Usaha Sampingan, Freelance, Investasi, dan Bonus.
    * **Katalog Harga Acuan Jawa Tengah**: Sembako, bumbu, daging, utilitas PLN/PDAM/Gas LPG, BBM, dan kebutuhan rumah tangga standar Jateng (Semarang, Solo, Banyumas, dsb).
    * **Custom & Edit Harga**: Pengguna dapat menambah item baru atau mengedit harga acuan pasar lokal mereka sendiri.
    * **Analitik Pengeluaran Sederhana**: Cashflow real-time, breakdown per-kategori, tren harian, perbandingan harga belanja riil vs acuan Jateng, dan rekomendasi cerdas.
    * **Backend Siap Android**: Endpoint RESTful JSON bersih, CORS aktif, terstandarisasi untuk Retrofit / Ktor / Volley.
    """,
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for Android clients, emulators, local web interfaces
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API Routers
app.include_router(auth.router)
app.include_router(incomes.router)
app.include_router(expenses.router)
app.include_router(prices.router)
app.include_router(budgets.router)
app.include_router(analytics.router)

@app.get("/api/health", tags=["System"])
def health_check():
    """Health check endpoint for Android and monitoring clients."""
    return {
        "status": "healthy",
        "service": "Bujang - Budget Urip Jawa Tengah",
        "version": "1.0.0"
    }

# Mount static directory for Frontend Dashboard
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

@app.get("/", include_in_schema=False)
def serve_index():
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "Aplikasi Budgeting Backend is running. Open /docs for Swagger API documentation."}
