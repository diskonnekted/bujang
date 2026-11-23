from fastapi import APIRouter, HTTPException, Query, Depends, status
from typing import List, Optional, Dict, Any
from app.database import get_db
from app.models import IncomeCreate, IncomeUpdate, IncomeResponse
from app.auth import get_current_user

router = APIRouter(prefix="/api/incomes", tags=["Incomes (Pemasukan)"])

@router.get("", response_model=List[IncomeResponse])
def get_incomes(
    month_year: Optional[str] = Query(None, description="Filter by YYYY-MM, e.g. 2026-11"),
    income_type: Optional[str] = Query(None, description="salary, side_income, investment, other"),
    category: Optional[str] = None,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Mengambil daftar pemasukan khusus akun pengguna yang sedang login."""
    query = "SELECT * FROM incomes WHERE user_id = ?"
    params = [current_user["id"]]
    
    if month_year:
        query += " AND strftime('%Y-%m', date) = ?"
        params.append(month_year)
    if income_type:
        query += " AND income_type = ?"
        params.append(income_type)
    if category:
        query += " AND category = ?"
        params.append(category)
        
    query += " ORDER BY date DESC, id DESC"
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]

@router.post("", response_model=IncomeResponse, status_code=201)
def create_income(income: IncomeCreate, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Mencatat pemasukan baru (gaji atau sampingan) ke akun pengguna aktif."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO incomes (user_id, title, category, income_type, amount, date, source_or_client, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            current_user["id"], income.title, income.category, income.income_type,
            income.amount, income.date, income.source_or_client, income.notes
        ))
        new_id = cursor.lastrowid
        cursor.execute("SELECT * FROM incomes WHERE id = ?", (new_id,))
        row = cursor.fetchone()
        return dict(row)

@router.get("/{income_id}", response_model=IncomeResponse)
def get_income_by_id(income_id: int, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Mengambil detail satu data pemasukan."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM incomes WHERE id = ? AND user_id = ?", (income_id, current_user["id"]))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Data pemasukan tidak ditemukan")
        return dict(row)

@router.put("/{income_id}", response_model=IncomeResponse)
def update_income(income_id: int, income_update: IncomeUpdate, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Memperbarui data pemasukan."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM incomes WHERE id = ? AND user_id = ?", (income_id, current_user["id"]))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Data pemasukan tidak ditemukan")
        
        current = dict(row)
        title = income_update.title if income_update.title is not None else current["title"]
        category = income_update.category if income_update.category is not None else current["category"]
        income_type = income_update.income_type if income_update.income_type is not None else current["income_type"]
        amount = income_update.amount if income_update.amount is not None else current["amount"]
        date_val = income_update.date if income_update.date is not None else current["date"]
        source_val = income_update.source_or_client if income_update.source_or_client is not None else current["source_or_client"]
        notes_val = income_update.notes if income_update.notes is not None else current["notes"]
        
        cursor.execute("""
            UPDATE incomes 
            SET title = ?, category = ?, income_type = ?, amount = ?, date = ?, source_or_client = ?, notes = ?
            WHERE id = ? AND user_id = ?
        """, (title, category, income_type, amount, date_val, source_val, notes_val, income_id, current_user["id"]))
        
        cursor.execute("SELECT * FROM incomes WHERE id = ?", (income_id,))
        return dict(cursor.fetchone())

@router.delete("/{income_id}")
def delete_income(income_id: int, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Menghapus data pemasukan pengguna."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM incomes WHERE id = ? AND user_id = ?", (income_id, current_user["id"]))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Data pemasukan tidak ditemukan")
        cursor.execute("DELETE FROM incomes WHERE id = ? AND user_id = ?", (income_id, current_user["id"]))
        return {"status": "success", "message": f"Pemasukan ID {income_id} berhasil dihapus"}
