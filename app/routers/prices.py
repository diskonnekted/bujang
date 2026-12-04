from fastapi import APIRouter, HTTPException, Query, Depends
from typing import List, Optional, Dict, Any
from datetime import datetime
from app.database import get_db
from app.models import PriceReferenceCreate, PriceReferenceUpdate, PriceReferenceResponse
from app.auth import get_current_user
from app.seed_data import CENTRAL_JAVA_PRICE_SEED
from app import fuel_prices

router = APIRouter(prefix="/api/prices", tags=["Price References (Daftar Harga Jawa Tengah)"])

@router.get("", response_model=List[PriceReferenceResponse])
def get_prices(
    category: Optional[str] = Query(None, description="Filter berdasarkan kategori"),
    region: Optional[str] = Query(None, description="Filter wilayah di Jawa Tengah"),
    search: Optional[str] = Query(None, description="Pencarian nama barang/komoditas"),
    is_custom: Optional[int] = Query(None, description="1 untuk buatan user, 0 untuk standar Jateng"),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Mengambil katalog harga acuan standar Jawa Tengah dan item custom milik pengguna aktif."""
    query = "SELECT * FROM price_references WHERE (is_custom = 0 OR user_id = ?)"
    params = [current_user["id"]]
    
    if category:
        query += " AND category = ?"
        params.append(category)
    if region:
        query += " AND region LIKE ?"
        params.append(f"%{region}%")
    if search:
        query += " AND (name LIKE ? OR notes LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])
    if is_custom is not None:
        query += " AND is_custom = ?"
        params.append(is_custom)
        
    query += " ORDER BY is_custom DESC, category ASC, name ASC"
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        # BBM bisa berubah bulanan, jadi baris katalog Pertalite/Pertamax
        # dst. ditimpa harga live dari API resmi MyPertamina (cache 6 jam).
        # Dengan begini dropdown pengeluaran, kalkulator, dan halaman harga
        # menampilkan angka yang sama tanpa perubahan di sisi klien.
        live_fuel = fuel_prices.overlay()
        result = []
        for row in rows:
            item = dict(row)
            live = live_fuel.get(item.get("name")) if item.get("is_custom") == 0 else None
            if live:
                item["standard_price"] = live["price"]
                item["price_min"] = live["price"]
                item["price_max"] = live["price"]
                suffix = " (fallback terverifikasi)" if live["stale"] else ""
                item["notes"] = f"Harga live MyPertamina per {live['updated']}{suffix}"
                item["fuel_live"] = True
            result.append(item)
        return result


@router.get("/fuel")
def get_fuel_prices(province: Optional[str] = Query(None, max_length=60)):
    """Harga BBM live per provinsi (API resmi MyPertamina/Pertamina).

    Publik: hanya data harga nasional, tanpa data pengguna.
    """
    return fuel_prices.get_province(province or fuel_prices.DEFAULT_PROVINCE)


@router.post("", response_model=PriceReferenceResponse, status_code=201)
def create_price_item(item: PriceReferenceCreate, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Menambahkan item harga baru / custom ke katalog pribadi pengguna."""
    with get_db() as conn:
        cursor = conn.cursor()
        now = datetime.now().isoformat()
        cursor.execute("""
            INSERT INTO price_references 
            (name, category, region, unit, standard_price, price_min, price_max, is_custom, user_id, notes, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            item.name, item.category, item.region or "Jawa Tengah (Umum)",
            item.unit, item.standard_price,
            item.price_min if item.price_min is not None else item.standard_price * 0.9,
            item.price_max if item.price_max is not None else item.standard_price * 1.15,
            1, current_user["id"], item.notes, now
        ))
        new_id = cursor.lastrowid
        cursor.execute("SELECT * FROM price_references WHERE id = ?", (new_id,))
        return dict(cursor.fetchone())

@router.get("/{price_id}", response_model=PriceReferenceResponse)
def get_price_by_id(price_id: int, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Mengambil detail acuan harga berdasarkan ID."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM price_references WHERE id = ? AND (is_custom = 0 OR user_id = ?)", (price_id, current_user["id"]))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Item acuan harga tidak ditemukan")
        return dict(row)

@router.put("/{price_id}", response_model=PriceReferenceResponse)
def update_price_item(price_id: int, update_data: PriceReferenceUpdate, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Memperbarui atau mengedit harga acuan."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM price_references WHERE id = ? AND (is_custom = 0 OR user_id = ?)", (price_id, current_user["id"]))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Item acuan harga tidak ditemukan")
            
        current = dict(row)
        name = update_data.name if update_data.name is not None else current["name"]
        category = update_data.category if update_data.category is not None else current["category"]
        region = update_data.region if update_data.region is not None else current["region"]
        unit = update_data.unit if update_data.unit is not None else current["unit"]
        standard_price = update_data.standard_price if update_data.standard_price is not None else current["standard_price"]
        price_min = update_data.price_min if update_data.price_min is not None else current["price_min"]
        price_max = update_data.price_max if update_data.price_max is not None else current["price_max"]
        is_custom = update_data.is_custom if update_data.is_custom is not None else current["is_custom"]
        notes = update_data.notes if update_data.notes is not None else current["notes"]
        now = datetime.now().isoformat()
        
        cursor.execute("""
            UPDATE price_references
            SET name = ?, category = ?, region = ?, unit = ?, standard_price = ?,
                price_min = ?, price_max = ?, is_custom = ?, notes = ?, updated_at = ?
            WHERE id = ?
        """, (name, category, region, unit, standard_price, price_min, price_max, is_custom, notes, now, price_id))
        
        cursor.execute("SELECT * FROM price_references WHERE id = ?", (price_id,))
        return dict(cursor.fetchone())

@router.delete("/{price_id}")
def delete_price_item(price_id: int, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Menghapus item harga custom milik pengguna."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM price_references WHERE id = ? AND is_custom = 1 AND user_id = ?", (price_id, current_user["id"]))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Item harga custom tidak ditemukan atau tidak memiliki hak akses")
        cursor.execute("DELETE FROM price_references WHERE id = ?", (price_id,))
        return {"status": "success", "message": f"Acuan harga custom ID {price_id} berhasil dihapus"}

@router.post("/reset-defaults")
def reset_default_prices():
    """Mengembalikan daftar harga standar Jawa Tengah ke nilai awal."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM price_references WHERE is_custom = 0")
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
        return {"status": "success", "message": "Harga acuan standar Jawa Tengah berhasil diperbarui"}
