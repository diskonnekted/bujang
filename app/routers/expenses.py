from fastapi import APIRouter, HTTPException, Query, Depends
from typing import List, Optional, Dict, Any
from app.database import get_db
from app.models import ExpenseCreate, ExpenseUpdate, ExpenseResponse
from app.auth import get_current_user

router = APIRouter(prefix="/api/expenses", tags=["Expenses (Pengeluaran Rumah Tangga)"])

@router.get("", response_model=List[ExpenseResponse])
def get_expenses(
    month_year: Optional[str] = Query(None, description="Filter YYYY-MM, contoh: 2026-11"),
    category: Optional[str] = Query(None, description="Filter kategori"),
    payment_method: Optional[str] = None,
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Mengambil daftar transaksi pengeluaran khusus akun pengguna aktif."""
    query = """
        SELECT e.*, 
               p.name AS price_reference_name, 
               p.standard_price AS benchmark_price,
               p.unit AS benchmark_unit
        FROM expenses e
        LEFT JOIN price_references p ON e.price_reference_id = p.id
        WHERE e.user_id = ?
    """
    params = [current_user["id"]]
    
    if month_year:
        query += " AND strftime('%Y-%m', e.date) = ?"
        params.append(month_year)
    if category:
        query += " AND e.category = ?"
        params.append(category)
    if payment_method:
        query += " AND e.payment_method = ?"
        params.append(payment_method)
        
    query += " ORDER BY e.date DESC, e.id DESC"
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [dict(row) for row in rows]

@router.post("", response_model=ExpenseResponse, status_code=201)
def create_expense(expense: ExpenseCreate, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Mencatat pengeluaran rumah tangga baru ke akun pengguna aktif."""
    with get_db() as conn:
        cursor = conn.cursor()
        
        unit_price = expense.unit_price
        if unit_price is None and expense.quantity and expense.quantity > 0:
            unit_price = expense.amount / expense.quantity
            
        cursor.execute("""
            INSERT INTO expenses 
            (user_id, title, category, amount, quantity, unit, unit_price, price_reference_id, date, payment_method, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            current_user["id"], expense.title, expense.category, expense.amount,
            expense.quantity or 1.0, expense.unit, unit_price,
            expense.price_reference_id, expense.date,
            expense.payment_method or "Tunai", expense.notes
        ))
        new_id = cursor.lastrowid
        
        cursor.execute("""
            SELECT e.*, 
                   p.name AS price_reference_name, 
                   p.standard_price AS benchmark_price,
                   p.unit AS benchmark_unit
            FROM expenses e
            LEFT JOIN price_references p ON e.price_reference_id = p.id
            WHERE e.id = ?
        """, (new_id,))
        return dict(cursor.fetchone())

@router.get("/{expense_id}", response_model=ExpenseResponse)
def get_expense_by_id(expense_id: int, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Mengambil detail satu data pengeluaran."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT e.*, 
                   p.name AS price_reference_name, 
                   p.standard_price AS benchmark_price,
                   p.unit AS benchmark_unit
            FROM expenses e
            LEFT JOIN price_references p ON e.price_reference_id = p.id
            WHERE e.id = ? AND e.user_id = ?
        """, (expense_id, current_user["id"]))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Data pengeluaran tidak ditemukan")
        return dict(row)

@router.put("/{expense_id}", response_model=ExpenseResponse)
def update_expense(expense_id: int, update_data: ExpenseUpdate, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Memperbarui data pengeluaran."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM expenses WHERE id = ? AND user_id = ?", (expense_id, current_user["id"]))
        row = cursor.fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Data pengeluaran tidak ditemukan")
            
        current = dict(row)
        title = update_data.title if update_data.title is not None else current["title"]
        category = update_data.category if update_data.category is not None else current["category"]
        amount = update_data.amount if update_data.amount is not None else current["amount"]
        quantity = update_data.quantity if update_data.quantity is not None else current["quantity"]
        unit = update_data.unit if update_data.unit is not None else current["unit"]
        unit_price = update_data.unit_price if update_data.unit_price is not None else current["unit_price"]
        price_ref_id = update_data.price_reference_id if update_data.price_reference_id is not None else current["price_reference_id"]
        date_val = update_data.date if update_data.date is not None else current["date"]
        payment_method = update_data.payment_method if update_data.payment_method is not None else current["payment_method"]
        notes = update_data.notes if update_data.notes is not None else current["notes"]
        
        if unit_price is None and quantity and quantity > 0:
            unit_price = amount / quantity
            
        cursor.execute("""
            UPDATE expenses
            SET title = ?, category = ?, amount = ?, quantity = ?, unit = ?,
                unit_price = ?, price_reference_id = ?, date = ?, payment_method = ?, notes = ?
            WHERE id = ? AND user_id = ?
        """, (title, category, amount, quantity, unit, unit_price, price_ref_id, date_val, payment_method, notes, expense_id, current_user["id"]))
        
        cursor.execute("""
            SELECT e.*, 
                   p.name AS price_reference_name, 
                   p.standard_price AS benchmark_price,
                   p.unit AS benchmark_unit
            FROM expenses e
            LEFT JOIN price_references p ON e.price_reference_id = p.id
            WHERE e.id = ?
        """, (expense_id,))
        return dict(cursor.fetchone())

@router.delete("/{expense_id}")
def delete_expense(expense_id: int, current_user: Dict[str, Any] = Depends(get_current_user)):
    """Menghapus data pengeluaran."""
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM expenses WHERE id = ? AND user_id = ?", (expense_id, current_user["id"]))
        if not cursor.fetchone():
            raise HTTPException(status_code=404, detail="Data pengeluaran tidak ditemukan")
        cursor.execute("DELETE FROM expenses WHERE id = ? AND user_id = ?", (expense_id, current_user["id"]))
        return {"status": "success", "message": f"Pengeluaran ID {expense_id} berhasil dihapus"}
