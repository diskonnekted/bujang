from fastapi import APIRouter, HTTPException, Query, Depends
from typing import List, Optional, Dict, Any
from datetime import date
from app.database import get_db
from app.models import BudgetCreate, BudgetResponse
from app.auth import get_current_user

router = APIRouter(prefix="/api/budgets", tags=["Budgets (Anggaran Bulanan)"])

@router.get("", response_model=List[BudgetResponse])
def get_budgets(
    month_year: Optional[str] = Query(None, description="Bulan format YYYY-MM"),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Mengambil target anggaran bulanan khusus akun pengguna aktif."""
    target_month = month_year or date.today().strftime("%Y-%m")
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT b.id, b.user_id, b.category, b.monthly_limit, b.month_year, b.created_at,
                   COALESCE(e.total_spent, 0.0) AS spent
            FROM budgets b
            LEFT JOIN (
                SELECT category, SUM(amount) AS total_spent
                FROM expenses
                WHERE user_id = ? AND strftime('%Y-%m', date) = ?
                GROUP BY category
            ) e ON b.category = e.category
            WHERE b.user_id = ? AND b.month_year = ?
            ORDER BY b.category ASC
        """, (current_user["id"], target_month, current_user["id"], target_month))
        
        rows = cursor.fetchall()
        results = []
        for r in rows:
            data = dict(r)
            spent = data["spent"]
            limit = data["monthly_limit"]
            data["remaining"] = limit - spent
            data["percentage"] = round((spent / limit * 100), 1) if limit > 0 else 0.0
            results.append(data)
            
        return results

@router.post("", response_model=BudgetResponse, status_code=201)
def set_budget(budget: BudgetCreate, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Menetapkan batas anggaran per kategori untuk akun pengguna aktif."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO budgets (user_id, category, monthly_limit, month_year)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(user_id, category, month_year) DO UPDATE SET
                monthly_limit = excluded.monthly_limit
        """, (current_user["id"], budget.category, budget.monthly_limit, budget.month_year))
        
        cursor.execute("""
            SELECT b.id, b.user_id, b.category, b.monthly_limit, b.month_year, b.created_at,
                   COALESCE((
                       SELECT SUM(amount) FROM expenses 
                       WHERE user_id = b.user_id AND category = b.category AND strftime('%Y-%m', date) = b.month_year
                   ), 0.0) AS spent
            FROM budgets b
            WHERE b.user_id = ? AND b.category = ? AND b.month_year = ?
        """, (current_user["id"], budget.category, budget.month_year))
        row = cursor.fetchone()
        data = dict(row)
        spent = data["spent"]
        limit = data["monthly_limit"]
        data["remaining"] = limit - spent
        data["percentage"] = round((spent / limit * 100), 1) if limit > 0 else 0.0
        return data

@router.delete("/{budget_id}")
def delete_budget(budget_id: int, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Menghapus alokasi anggaran milik pengguna."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM budgets WHERE id = ? AND user_id = ?", (budget_id, current_user["id"]))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Data anggaran tidak ditemukan")
        cursor.execute("DELETE FROM budgets WHERE id = ? AND user_id = ?", (budget_id, current_user["id"]))
        return {"status": "success", "message": f"Anggaran ID {budget_id} berhasil dihapus"}
