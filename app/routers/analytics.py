from fastapi import APIRouter, Query, Depends
from typing import Optional, Dict, Any, List
from datetime import date, datetime
import calendar
from app.database import get_db
from app.auth import get_current_user

router = APIRouter(prefix="/api/analytics", tags=["Analytics (Analitik Keuangan Rumah Tangga)"])

@router.get("/summary")
def get_financial_summary(
    month_year: Optional[str] = Query(None, description="Bulan YYYY-MM, cth: 2026-11"),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Menghitung ringkasan keuangan bulanan khusus data privat akun pengguna aktif."""
    target_month = month_year or date.today().strftime("%Y-%m")
    user_id = current_user["id"]
    
    try:
        dt = datetime.strptime(target_month, "%Y-%m")
        _, days_in_month = calendar.monthrange(dt.year, dt.month)
        current_day = min(date.today().day, days_in_month) if dt.year == date.today().year and dt.month == date.today().month else days_in_month
    except Exception:
        days_in_month = 30
        current_day = 30

    with get_db() as conn:
        cursor = conn.cursor()
        
        # 1. Total Incomes breakdown for this user
        cursor.execute("""
            SELECT 
                COALESCE(SUM(amount), 0.0) AS total_income,
                COALESCE(SUM(CASE WHEN income_type = 'salary' THEN amount ELSE 0 END), 0.0) AS salary_income,
                COALESCE(SUM(CASE WHEN income_type = 'side_income' THEN amount ELSE 0 END), 0.0) AS side_income,
                COALESCE(SUM(CASE WHEN income_type = 'investment' THEN amount ELSE 0 END), 0.0) AS investment_income,
                COALESCE(SUM(CASE WHEN income_type NOT IN ('salary', 'side_income', 'investment') THEN amount ELSE 0 END), 0.0) AS other_income
            FROM incomes
            WHERE user_id = ? AND strftime('%Y-%m', date) = ?
        """, (user_id, target_month))
        inc_data = dict(cursor.fetchone())
        
        # 2. Total Expenses & count for this user
        cursor.execute("""
            SELECT 
                COALESCE(SUM(amount), 0.0) AS total_expense,
                COUNT(*) AS transaction_count
            FROM expenses
            WHERE user_id = ? AND strftime('%Y-%m', date) = ?
        """, (user_id, target_month))
        exp_data = dict(cursor.fetchone())
        
        total_income = inc_data["total_income"]
        total_expense = exp_data["total_expense"]
        net_savings = total_income - total_expense
        savings_rate = round((net_savings / total_income * 100), 1) if total_income > 0 else 0.0
        
        side_percentage = round((inc_data["side_income"] / total_income * 100), 1) if total_income > 0 else 0.0
        daily_avg = round(total_expense / max(current_day, 1), 2)
        projected_expense = round(daily_avg * days_in_month, 2)
        
        return {
            "month_year": target_month,
            "total_income": total_income,
            "salary_income": inc_data["salary_income"],
            "side_income": inc_data["side_income"],
            "investment_income": inc_data["investment_income"],
            "other_income": inc_data["other_income"],
            "side_income_percentage": side_percentage,
            "total_expense": total_expense,
            "net_savings": net_savings,
            "savings_rate_percentage": savings_rate,
            "daily_average_expense": daily_avg,
            "projected_monthly_expense": projected_expense,
            "transaction_count": exp_data["transaction_count"],
            "days_elapsed": current_day,
            "days_in_month": days_in_month
        }

@router.get("/category-breakdown")
def get_category_breakdown(
    month_year: Optional[str] = Query(None, description="Bulan YYYY-MM"),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Menghitung rincian pengeluaran per kategori untuk akun pengguna aktif."""
    target_month = month_year or date.today().strftime("%Y-%m")
    user_id = current_user["id"]
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        cursor.execute("SELECT COALESCE(SUM(amount), 0.0) FROM expenses WHERE user_id = ? AND strftime('%Y-%m', date) = ?", (user_id, target_month))
        total_exp = cursor.fetchone()[0]
        
        cursor.execute("""
            SELECT 
                e.category,
                SUM(e.amount) AS total_amount,
                COUNT(e.id) AS count,
                COALESCE(b.monthly_limit, 0.0) AS budget_limit
            FROM expenses e
            LEFT JOIN budgets b ON e.category = b.category AND b.month_year = ? AND b.user_id = ?
            WHERE e.user_id = ? AND strftime('%Y-%m', e.date) = ?
            GROUP BY e.category
            ORDER BY total_amount DESC
        """, (target_month, user_id, user_id, target_month))
        
        rows = cursor.fetchall()
        results = []
        for r in rows:
            data = dict(r)
            cat_total = data["total_amount"]
            pct = round((cat_total / total_exp * 100), 1) if total_exp > 0 else 0.0
            limit = data["budget_limit"]
            
            if limit > 0:
                if cat_total > limit:
                    status = "overbudget"
                elif cat_total >= limit * 0.8:
                    status = "warning"
                else:
                    status = "safe"
                budget_used_pct = round((cat_total / limit * 100), 1)
            else:
                status = "no_limit"
                budget_used_pct = None
                
            results.append({
                "category": data["category"],
                "total_amount": cat_total,
                "percentage_of_total": pct,
                "transaction_count": data["count"],
                "budget_limit": limit if limit > 0 else None,
                "budget_used_percentage": budget_used_pct,
                "status": status
            })
            
        return results

@router.get("/jateng-comparison")
def get_jateng_benchmark_comparison(
    month_year: Optional[str] = Query(None, description="Bulan YYYY-MM"),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Menganalisis transaksi belanja pengguna dengan harga acuan standar Jawa Tengah."""
    target_month = month_year or date.today().strftime("%Y-%m")
    user_id = current_user["id"]
    
    with get_db() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT 
                e.id AS expense_id,
                e.title AS expense_title,
                e.category,
                e.amount,
                e.quantity,
                e.unit,
                e.unit_price,
                e.date,
                p.id AS price_ref_id,
                p.name AS standard_item_name,
                p.standard_price AS benchmark_price,
                p.price_min,
                p.price_max,
                p.region,
                p.unit AS benchmark_unit
            FROM expenses e
            JOIN price_references p ON e.price_reference_id = p.id
            WHERE e.user_id = ? AND strftime('%Y-%m', e.date) = ? AND e.unit_price IS NOT NULL AND e.unit_price > 0
            ORDER BY e.date DESC
        """, (user_id, target_month))
        
        rows = cursor.fetchall()
        items = []
        total_actual = 0.0
        total_benchmark_est = 0.0
        
        for r in rows:
            d = dict(r)
            actual_unit = d["unit_price"]
            bench_price = d["benchmark_price"]
            qty = d["quantity"] or 1.0
            
            diff_nominal = actual_unit - bench_price
            diff_pct = round((diff_nominal / bench_price * 100), 1) if bench_price > 0 else 0.0
            
            actual_total_item = actual_unit * qty
            bench_total_item = bench_price * qty
            
            total_actual += actual_total_item
            total_benchmark_est += bench_total_item
            
            if diff_pct < -5.0:
                eval_status = "cheaper"
            elif diff_pct > 8.0:
                eval_status = "expensive"
            else:
                eval_status = "fair"
                
            items.append({
                "expense_id": d["expense_id"],
                "expense_title": d["expense_title"],
                "standard_item_name": d["standard_item_name"],
                "category": d["category"],
                "date": d["date"],
                "quantity": qty,
                "unit": d["unit"] or d["benchmark_unit"],
                "user_unit_price": actual_unit,
                "benchmark_price": bench_price,
                "price_min": d["price_min"],
                "price_max": d["price_max"],
                "diff_nominal_per_unit": diff_nominal,
                "diff_percentage": diff_pct,
                "status": eval_status,
                "region": d["region"]
            })
            
        net_diff = total_actual - total_benchmark_est
        net_diff_pct = round((net_diff / total_benchmark_est * 100), 1) if total_benchmark_est > 0 else 0.0
        
        return {
            "month_year": target_month,
            "total_items_compared": len(items),
            "total_actual_spent": total_actual,
            "total_benchmark_equivalent": total_benchmark_est,
            "net_difference": net_diff,
            "net_difference_percentage": net_diff_pct,
            "items": items
        }

@router.get("/daily-trend")
def get_daily_trend(
    month_year: Optional[str] = Query(None, description="Bulan YYYY-MM"),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Mengambil tren transaksi harian khusus akun pengguna aktif."""
    target_month = month_year or date.today().strftime("%Y-%m")
    user_id = current_user["id"]
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT date, SUM(amount) AS expense_total, COUNT(*) AS tx_count
            FROM expenses
            WHERE user_id = ? AND strftime('%Y-%m', date) = ?
            GROUP BY date
            ORDER BY date ASC
        """, (user_id, target_month))
        exp_rows = {r["date"]: {"expense": r["expense_total"], "count": r["tx_count"]} for r in cursor.fetchall()}
        
        cursor.execute("""
            SELECT date, SUM(amount) AS income_total
            FROM incomes
            WHERE user_id = ? AND strftime('%Y-%m', date) = ?
            GROUP BY date
            ORDER BY date ASC
        """, (user_id, target_month))
        inc_rows = {r["date"]: r["income_total"] for r in cursor.fetchall()}
        
        all_dates = sorted(list(set(exp_rows.keys()) | set(inc_rows.keys())))
        trend = []
        for d in all_dates:
            trend.append({
                "date": d,
                "expense": exp_rows.get(d, {}).get("expense", 0.0),
                "income": inc_rows.get(d, 0.0),
                "transactions": exp_rows.get(d, {}).get("count", 0)
            })
            
        return {
            "month_year": target_month,
            "data": trend
        }

@router.get("/insights")
def get_smart_insights(
    month_year: Optional[str] = Query(None, description="Bulan YYYY-MM"),
    current_user: Dict[str, Any] = Depends(get_current_user)
):
    """Menghasilkan evaluasi cerdas berdasarkan data riil pengguna aktif."""
    target_month = month_year or date.today().strftime("%Y-%m")
    user_id = current_user["id"]
    
    with get_db() as conn:
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT 
                COALESCE(SUM(amount), 0.0) AS total_income,
                COALESCE(SUM(CASE WHEN income_type = 'salary' THEN amount ELSE 0 END), 0.0) AS salary,
                COALESCE(SUM(CASE WHEN income_type = 'side_income' THEN amount ELSE 0 END), 0.0) AS side
            FROM incomes WHERE user_id = ? AND strftime('%Y-%m', date) = ?
        """, (user_id, target_month))
        inc = cursor.fetchone()
        
        cursor.execute("SELECT COALESCE(SUM(amount), 0.0) FROM expenses WHERE user_id = ? AND strftime('%Y-%m', date) = ?", (user_id, target_month))
        total_exp = cursor.fetchone()[0]
        
        cursor.execute("""
            SELECT category, SUM(amount) AS total 
            FROM expenses WHERE user_id = ? AND strftime('%Y-%m', date) = ?
            GROUP BY category ORDER BY total DESC LIMIT 1
        """, (user_id, target_month))
        top_cat = cursor.fetchone()
        
        insights = []
        
        tot_inc = inc["total_income"]
        side_inc = inc["side"]
        salary_inc = inc["salary"]
        
        if side_inc > 0 and tot_inc > 0:
            side_pct = round(side_inc / tot_inc * 100, 1)
            insights.append({
                "type": "success",
                "badge": "Pemasukan Sampingan Aktif",
                "message": f"Pemasukan sampingan Anda mencapai Rp {side_inc:,.0f} ({side_pct}% dari total pemasukan). Ini sangat membantu menjaga ketahanan finansial keluarga di luar gaji tetap."
            })
        elif tot_inc > 0 and side_inc == 0:
            insights.append({
                "type": "info",
                "badge": "Peluang Pendapatan Sampingan",
                "message": "Bulan ini 100% pemasukan bersumber dari gaji pokok. Membangun keran pemasukan sampingan (freelance, jualan rumahan) dapat mempercepat pencapaian target tabungan keluarga."
            })
            
        net = tot_inc - total_exp
        if tot_inc > 0:
            save_rate = round(net / tot_inc * 100, 1)
            if save_rate >= 30:
                insights.append({
                    "type": "success",
                    "badge": "Tingkat Tabungan Prima",
                    "message": f"Luar biasa! Rasio tabungan Anda {save_rate}% (sisa saldo Rp {net:,.0f}). Melebihi standar minimum rekomendasi finansial 20%."
                })
            elif save_rate >= 10:
                insights.append({
                    "type": "info",
                    "badge": "Cashflow Positif",
                    "message": f"Rasio tabungan {save_rate}%. Anda memiliki sisa dana surplus Rp {net:,.0f} untuk dialokasikan ke dana darurat atau instrumen investasi."
                })
            elif save_rate >= 0:
                insights.append({
                    "type": "warning",
                    "badge": "Anggaran Cukup Ketat",
                    "message": f"Sisa saldo tersisa hanya Rp {net:,.0f} ({save_rate}%). Waspadai pengeluaran impulsif di sisa hari bulan ini."
                })
            else:
                insights.append({
                    "type": "danger",
                    "badge": "Defisit Anggaran",
                    "message": f"Pengeluaran bulan ini melebihi pemasukan sebesar Rp {abs(net):,.0f}. Segera evaluasi pos pengeluaran sekunder dan konsumsi jajan."
                })
                
        if top_cat:
            cat_name = top_cat["category"]
            cat_amount = top_cat["total"]
            pct_top = round(cat_amount / total_exp * 100, 1) if total_exp > 0 else 0
            insights.append({
                "type": "info",
                "badge": "Pos Belanja Terbesar",
                "message": f"Kategori '{cat_name}' merupakan pengeluaran terbesar (Rp {cat_amount:,.0f} atau {pct_top}% dari total belanja). Pastikan pos ini terkendali sesuai kebutuhan pokok."
            })
            
        return {
            "month_year": target_month,
            "insights": insights
        }
