"""Endpoint cetak / unduh laporan analisa pemasukan & pengeluaran.

Format:
  - ``html``  -> halaman siap cetak (Ctrl+P -> Simpan sebagai PDF)
  - ``csv``   -> buka di Excel/Sheets (UTF-8 + BOM, pemisah titik koma)
  - ``xlsx``  -> workbook 4 sheet, tanpa dependensi eksternal

Parameter ``months`` menerima satu bulan (``2026-12``) atau beberapa
(``2026-09,2026-10,2026-11``). Bila kosong, dipakai bulan berjalan.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from app import report as report_lib
from app.auth import get_current_user

router = APIRouter(prefix="/api/reports", tags=["Laporan (Cetak & Unduh)"])

MEDIA_TYPES = {
    "html": "text/html; charset=utf-8",
    "csv": "text/csv; charset=utf-8",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


def _parse_months(raw: Optional[str]) -> List[str]:
    if not raw:
        return [date.today().strftime("%Y-%m")]

    months = []
    for chunk in raw.split(","):
        m = chunk.strip()
        if not m:
            continue
        # validasi bentuk YYYY-MM supaya tidak ada injeksi ke klausa IN
        parts = m.split("-")
        if len(parts) != 2 or not all(p.isdigit() for p in parts):
            raise HTTPException(400, f"Format bulan tidak valid: {m}. Gunakan YYYY-MM.")
        if not (1 <= int(parts[1]) <= 12):
            raise HTTPException(400, f"Bulan di luar 1-12: {m}")
        months.append(f"{int(parts[0]):04d}-{int(parts[1]):02d}")

    if not months:
        raise HTTPException(400, "Tidak ada bulan yang valid.")
    if len(set(months)) > 24:
        raise HTTPException(400, "Maksimal 24 bulan sekaligus.")
    return months


def _build(months_raw, current_user):
    months = _parse_months(months_raw)
    label = current_user.get("name") or current_user.get("email") or ""
    return report_lib.build_report(current_user["id"], months, label)


@router.get("/preview")
def preview_report(
    months: Optional[str] = Query(None, description="2026-12 atau 2026-09,2026-10"),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Struktur laporan (JSON) — dipakai UI untuk pratinjau sebelum diunduh."""
    data = _build(months, current_user)
    return {
        "period": data["period"],
        "summary": data["summary"],
        "by_month": data["by_month"],
        "categories": data["categories"],
        "income_sources": data["income_sources"],
        "payments": data["payments"],
        "counts": {
            "incomes": len(data["incomes"]),
            "expenses": len(data["expenses"]),
        },
    }


@router.get("/export")
def export_report(
    format: str = Query("html", pattern="^(html|csv|xlsx)$"),
    months: Optional[str] = Query(None),
    inline: bool = Query(False, description="True = buka di browser (cetak), False = unduh"),
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Unduh laporan dalam format html, csv, atau xlsx."""
    data = _build(months, current_user)
    filename = report_lib.build_filename(data, format)

    if format == "csv":
        body = report_lib.render_csv(data).encode("utf-8")
    elif format == "xlsx":
        body = report_lib.render_xlsx(data)
    else:
        body = report_lib.render_html(data).encode("utf-8")

    disposition = "inline" if (inline and format == "html") else "attachment"
    return Response(
        content=body,
        media_type=MEDIA_TYPES[format],
        headers={
            "Content-Disposition": (
                f"{disposition}; filename=\"{filename}\"; "
                f"filename*=UTF-8''{quote(filename)}"
            ),
            "Cache-Control": "no-store",
        },
    )
