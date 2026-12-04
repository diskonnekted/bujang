from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, Response
from pathlib import Path
from contextlib import asynccontextmanager
import threading

from app.database import init_db, get_db
from app.seed_data import seed_database
from app import fuel_prices
from app.routers import auth, incomes, expenses, prices, budgets, analytics, economy, reports

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize tables and seed reference data
    init_db()
    with get_db() as conn:
        seed_database(conn)
    # Hangatkan cache harga BBM di latar belakang dan segarkan tiap 6 jam;
    # overlay di router murni baca cache, jadi request pengguna tak pernah
    # menunggu curl selesai.
    threading.Thread(target=fuel_prices.cache_loop, daemon=True).start()
    yield
    # Shutdown logic if any

app = FastAPI(
    title="Bujang - Analisa Ekonomi Penduduk Jawa Tengah",
    description="""
    Backend API & Web App untuk Pencatatan Keuangan dan Analisa Ekonomi Penduduk Jawa Tengah.
    Nama Aplikasi: **Bujang (Budget Urip Jawa Tengah)**
    
    ### Fitur Utama:
    * **Multi-Pemasukan**: Gaji Pokok, Usaha Sampingan, Freelance, Investasi, dan Bonus.
    * **Katalog Harga Acuan Jawa Tengah**: Sembako, bumbu, daging, utilitas PLN/PDAM/Gas LPG, BBM, dan kebutuhan rumah tangga standar Jateng (Semarang, Solo, Banyumas, dsb).
    * **Custom & Edit Harga**: Pengguna dapat menambah item baru atau mengedit harga acuan pasar lokal mereka sendiri.
    * **Analitik Pengeluaran Sederhana**: Cashflow real-time, breakdown per-kategori, tren harian, perbandingan harga belanja riil vs acuan Jateng, dan rekomendasi cerdas.
    * **Analisa Ekonomi Penduduk**: Pengaruh kurs USD/IDR, komoditas belanja impor, indikator moneter Indonesia & Jateng, serta grafik simulasi biaya bulanan minimal.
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
app.include_router(economy.router)
app.include_router(reports.router)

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

@app.get("/favicon.ico", include_in_schema=False)
def serve_favicon():
    """Ikon tab sederhana — mencegah 404 di console browser."""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
        '<rect width="32" height="32" rx="8" fill="#059669"/>'
        '<path d="M9 21V15M16 21V11M23 21V17" stroke="#fff" stroke-width="3" stroke-linecap="round"/>'
        "</svg>"
    )
    return Response(content=svg, media_type="image/svg+xml")


@app.get("/", include_in_schema=False)
def serve_index():
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(
            index_file,
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
        )
    return {"message": "Aplikasi Budgeting Backend is running. Open /docs for Swagger API documentation."}
