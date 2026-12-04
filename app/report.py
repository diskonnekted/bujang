"""Laporan analisa pemasukan & pengeluaran: HTML (siap cetak/PDF), CSV, dan Excel.

Semua angka dihitung ulang dari tabel ``incomes`` dan ``expenses`` milik
akun yang sedang login, sehingga laporan yang diunduh tidak pernah bocor
antar akun dan selalu mencerminkan data terbaru.
"""

from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime

from app.database import get_db

# Kategori tersimpan di database sebagai label Indonesia siap pakai
# (lihat <option> di index.html). Map ini hanya untuk merapikan penulisan.
CATEGORY_LABELS = {
    "Pangan & Sembako": "Pangan & Sembako",
    "Lauk Pauk & Protein": "Lauk Pauk & Protein",
    "Sayur & Bumbu": "Sayur & Bumbu",
    "Tagihan & Utilitas": "Tagihan & Utilitas",
    "Transportasi": "Transportasi",
    "Kebersihan & Rumah Tangga": "Kebersihan & Rumah Tangga",
    "Konsumsi & Jajan": "Konsumsi & Jajan",
    "Kesehatan": "Kesehatan",
    "Pendidikan / Anak": "Pendidikan / Anak",
    "Lain-lain": "Lain-lain",
}

# Nama kategori lama / singkatan yang mungkin masih tersimpan.
CATEGORY_ALIASES = {
    "makanan": "Pangan & Sembako",
    "belanja": "Kebersihan & Rumah Tangga",
    "utilitas": "Tagihan & Utilitas",
    "sewa": "Tagihan & Utilitas",
    "pendidikan": "Pendidikan / Anak",
    "hiburan": "Lain-lain",
    "pakaian": "Lain-lain",
    "tagihan": "Tagihan & Utilitas",
    "lainnya": "Lain-lain",
}

UNCATEGORIZED = "Tanpa Kategori"

INCOME_TYPE_LABELS = {
    "salary": "Gaji / Pendapatan Utama",
    "side_income": "Pendapatan Sampingan",
    "investment": "Hasil Investasi",
    "other": "Lainnya",
}

MONTH_NAMES = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]


# --------------------------------------------------------------------------
# agregasi
# --------------------------------------------------------------------------
def _fetch_rows(conn, user_id, months):
    """Ambil transaksi untuk daftar bulan (YYYY-MM) sekaligus."""
    if not months:
        return [], []
    marks = ",".join("?" for _ in months)
    cur = conn.cursor()

    cur.execute(f"""
        SELECT id, date, title, category, amount, quantity, unit, unit_price,
               payment_method, notes
        FROM expenses
        WHERE user_id = ? AND strftime('%Y-%m', date) IN ({marks})
        ORDER BY date, id
    """, (user_id, *months))
    expenses = [dict(r) for r in cur.fetchall()]

    cur.execute(f"""
        SELECT id, date, title, income_type, amount, source_or_client, notes
        FROM incomes
        WHERE user_id = ? AND strftime('%Y-%m', date) IN ({marks})
        ORDER BY date, id
    """, (user_id, *months))
    incomes = [dict(r) for r in cur.fetchall()]

    return incomes, expenses


def _bucket(items, key_fn):
    out = {}
    for it in items:
        k = key_fn(it)
        out[k] = out.get(k, 0.0) + float(it["amount"] or 0)
    return out


def category_label(raw):
    """Kategori tersimpan sudah berbahasa Indonesia; rapikan + kenali slug lama."""
    if not raw:
        return UNCATEGORIZED
    key = CATEGORY_ALIASES.get(raw, raw)
    return CATEGORY_LABELS.get(key, key)


def income_type_label(raw):
    if not raw:
        return "Lainnya"
    return INCOME_TYPE_LABELS.get(raw, raw)


def build_report(user_id, months, user_label=""):
    """Susun struktur laporan lengkap untuk satu atau beberapa bulan."""
    months = sorted(set(months))
    with get_db() as conn:
        incomes, expenses = _fetch_rows(conn, user_id, months)

    total_income = sum(float(i["amount"] or 0) for i in incomes)
    total_expense = sum(float(e["amount"] or 0) for e in expenses)
    balance = total_income - total_expense

    by_month = {}
    for m in months:
        inc = sum(float(i["amount"] or 0) for i in incomes if i["date"][:7] == m)
        exp = sum(float(e["amount"] or 0) for e in expenses if e["date"][:7] == m)
        by_month[m] = {
            "month": m,
            "label": _month_label(m),
            "income": inc,
            "expense": exp,
            "balance": inc - exp,
            "savings_rate": round((inc - exp) / inc * 100, 1) if inc else 0.0,
        }

    cat_totals = _bucket(expenses, lambda e: e["category"] or "lainnya")
    categories = []
    for cat, total in sorted(cat_totals.items(), key=lambda kv: kv[1], reverse=True):
        count = sum(1 for e in expenses if (e["category"] or "lainnya") == cat)
        categories.append({
            "category": cat,
            "label": category_label(cat),
            "total": total,
            "share_pct": round(total / total_expense * 100, 1) if total_expense else 0.0,
            "count": count,
            "average": round(total / count, 2) if count else 0.0,
        })

    inc_totals = _bucket(incomes, lambda i: i["income_type"] or "other")
    income_sources = []
    for t, total in sorted(inc_totals.items(), key=lambda kv: kv[1], reverse=True):
        count = sum(1 for i in incomes if (i["income_type"] or "other") == t)
        income_sources.append({
            "type": t,
            "label": income_type_label(t),
            "total": total,
            "share_pct": round(total / total_income * 100, 1) if total_income else 0.0,
            "count": count,
        })

    pay_totals = _bucket(expenses, lambda e: e["payment_method"] or "Tunai")
    payments = [
        {"method": m, "total": t, "share_pct": round(t / total_expense * 100, 1) if total_expense else 0.0}
        for m, t in sorted(pay_totals.items(), key=lambda kv: kv[1], reverse=True)
    ]

    active_days = len({e["date"] for e in expenses}) or 1
    daily_avg = total_expense / active_days if expenses else 0.0

    biggest = max(expenses, key=lambda e: float(e["amount"] or 0)) if expenses else None

    top_cat = categories[0] if categories else None

    return {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "period": {
            "months": months,
            "label": _period_label(months),
            "count": len(months),
        },
        "user_label": user_label,
        "summary": {
            "total_income": total_income,
            "total_expense": total_expense,
            "balance": balance,
            "savings_rate": round(balance / total_income * 100, 1) if total_income else 0.0,
            "income_count": len(incomes),
            "expense_count": len(expenses),
            "daily_average_expense": round(daily_avg, 2),
            "biggest_expense": biggest,
            "top_category": top_cat,
        },
        "by_month": [by_month[m] for m in months],
        "categories": categories,
        "income_sources": income_sources,
        "payments": payments,
        "incomes": incomes,
        "expenses": expenses,
    }


def _month_label(m):
    try:
        y, mo = m.split("-")
        return f"{MONTH_NAMES[int(mo) - 1]} {y}"
    except (ValueError, IndexError):
        return m


def _period_label(months):
    if not months:
        return "-"
    if len(months) == 1:
        return _month_label(months[0])
    return f"{_month_label(months[0])} – {_month_label(months[-1])}"


# --------------------------------------------------------------------------
# format
# --------------------------------------------------------------------------
def rupiah(value, decimals=0):
    v = float(value or 0)
    formatted = f"{abs(v):,.{decimals}f}".replace(",", ".")
    sign = "-" if v < 0 else ""
    return f"{sign}Rp {formatted}"


def _num(value):
    """Angka format Indonesia tanpa simbol (untuk CSV)."""
    v = float(value or 0)
    return f"{v:.2f}".replace(".", ",")


def _safe_filename(text):
    return re.sub(r"[^A-Za-z0-9_-]+", "-", text).strip("-")


def build_filename(report, ext):
    months = report["period"]["months"]
    span = months[0] if len(months) == 1 else f"{months[0]}_sd_{months[-1]}"
    return f"laporan-keuangan-{_safe_filename(span)}.{ext}"


# --------------------------------------------------------------------------
# CSV
# --------------------------------------------------------------------------
def render_csv(report):
    buf = io.StringIO()
    buf.write("\ufeff")  # BOM supaya Excel membaca UTF-8 dengan benar
    w = csv.writer(buf, delimiter=";", quoting=csv.QUOTE_MINIMAL)

    s = report["summary"]
    w.writerow(["LAPORAN KEUANGAN RUMAH TANGGA"])
    w.writerow(["Periode", report["period"]["label"]])
    w.writerow(["Pemilik akun", report["user_label"] or "-"])
    w.writerow(["Dibuat", report["generated_at"]])
    w.writerow([])

    w.writerow(["RINGKASAN", "Nilai"])
    w.writerow(["Total Pemasukan", _num(s["total_income"])])
    w.writerow(["Total Pengeluaran", _num(s["total_expense"])])
    w.writerow(["Saldo Bersih", _num(s["balance"])])
    w.writerow(["Rasio Tabungan (%)", _num(s["savings_rate"])])
    w.writerow(["Jumlah Transaksi Masuk", s["income_count"]])
    w.writerow(["Jumlah Transaksi Keluar", s["expense_count"]])
    w.writerow(["Rata-rata Pengeluaran per Hari Aktif", _num(s["daily_average_expense"])])
    w.writerow([])

    if len(report["by_month"]) > 1:
        w.writerow(["RINCIAN PER BULAN"])
        w.writerow(["Bulan", "Pemasukan", "Pengeluaran", "Saldo", "Rasio Tabungan (%)"])
        for row in report["by_month"]:
            w.writerow([row["label"], _num(row["income"]), _num(row["expense"]),
                        _num(row["balance"]), _num(row["savings_rate"])])
        w.writerow([])

    w.writerow(["PENGELUARAN PER KATEGORI"])
    w.writerow(["Kategori", "Total", "Porsi (%)", "Transaksi", "Rata-rata per Transaksi"])
    for c in report["categories"]:
        w.writerow([c["label"], _num(c["total"]), _num(c["share_pct"]),
                    c["count"], _num(c["average"])])
    w.writerow([])

    w.writerow(["SUMBER PEMASUKAN"])
    w.writerow(["Jenis", "Total", "Porsi (%)", "Transaksi"])
    for i in report["income_sources"]:
        w.writerow([i["label"], _num(i["total"]), _num(i["share_pct"]), i["count"]])
    w.writerow([])

    w.writerow(["METODE PEMBAYARAN"])
    w.writerow(["Metode", "Total", "Porsi (%)"])
    for p in report["payments"]:
        w.writerow([p["method"], _num(p["total"]), _num(p["share_pct"])])
    w.writerow([])

    w.writerow(["DAFTAR PENGELUARAN"])
    w.writerow(["Tanggal", "Keterangan", "Kategori", "Jumlah", "Metode", "Jumlah/Ukuran", "Satuan", "Catatan"])
    for e in report["expenses"]:
        w.writerow([
            e["date"],
            e["title"],
            category_label(e["category"]),
            _num(e["amount"]),
            e["payment_method"] or "Tunai",
            _num(e["quantity"]) if e["quantity"] else "",
            e["unit"] or "",
            e["notes"] or "",
        ])
    w.writerow([])

    w.writerow(["DAFTAR PEMASUKAN"])
    w.writerow(["Tanggal", "Keterangan", "Jenis", "Jumlah", "Sumber/Pemberi", "Catatan"])
    for i in report["incomes"]:
        w.writerow([
            i["date"],
            i["title"],
            income_type_label(i["income_type"]),
            _num(i["amount"]),
            i["source_or_client"] or "",
            i["notes"] or "",
        ])

    return buf.getvalue()


# --------------------------------------------------------------------------
# XLSX (dibuat manual dengan zipfile — tanpa dependensi tambahan)
# --------------------------------------------------------------------------
def _xlsx_escape(text):
    s = str(text)
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return "".join(ch for ch in s if ch in "\t\n" or ord(ch) >= 32)


def _col_letter(idx):
    """0 -> A, 25 -> Z, 26 -> AA."""
    letters = ""
    idx += 1
    while idx:
        idx, rem = divmod(idx - 1, 26)
        letters = chr(65 + rem) + letters
    return letters


def _sheet_xml(rows, widths=None, bold_rows=()):
    """rows: list of list; sel bertipe int/float jadi sel numerik."""
    parts = []
    for r_idx, row in enumerate(rows, start=1):
        cells = []
        for c_idx, value in enumerate(row):
            ref = f"{_col_letter(c_idx)}{r_idx}"
            if value is None or value == "":
                continue
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                cells.append(f'<c r="{ref}"><v>{value}</v></c>')
            else:
                style = ' s="1"' if r_idx in bold_rows else ""
                cells.append(
                    f'<c r="{ref}" t="inlineStr"{style}><is><t>'
                    f'{_xlsx_escape(value)}</t></is></c>'
                )
        parts.append(f'<row r="{r_idx}">{"".join(cells)}</row>')

    cols = ""
    if widths:
        cols = "<cols>" + "".join(
            f'<col min="{i+1}" max="{i+1}" width="{w}" customWidth="1"/>'
            for i, w in enumerate(widths)
        ) + "</cols>"

    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f"{cols}<sheetData>{''.join(parts)}</sheetData></worksheet>"
    )


def render_xlsx(report):
    """Mengembalikan bytes XLSX (zip)."""
    import zipfile

    s = report["summary"]
    bold = set()

    ringkasan = [["LAPORAN KEUANGAN RUMAH TANGGA"]]
    ringkasan.append(["Periode", report["period"]["label"]])
    ringkasan.append(["Pemilik akun", report["user_label"] or "-"])
    ringkasan.append(["Dibuat", report["generated_at"]])
    ringkasan.append([])
    bold.add(6)
    ringkasan.append(["RINGKASAN", "Nilai"])
    for label, key, is_pct in [
        ("Total Pemasukan", "total_income", False),
        ("Total Pengeluaran", "total_expense", False),
        ("Saldo Bersih", "balance", False),
        ("Rasio Tabungan (%)", "savings_rate", False),
        ("Jumlah Transaksi Masuk", "income_count", False),
        ("Jumlah Transaksi Keluar", "expense_count", False),
        ("Rata-rata Pengeluaran per Hari Aktif", "daily_average_expense", False),
    ]:
        ringkasan.append([label, s[key]])

    if len(report["by_month"]) > 1:
        ringkasan.append([])
        bold.add(len(ringkasan) + 1)
        ringkasan.append(["RINCIAN PER BULAN"])
        bold.add(len(ringkasan) + 1)
        ringkasan.append(["Bulan", "Pemasukan", "Pengeluaran", "Saldo", "Rasio Tabungan (%)"])
        for row in report["by_month"]:
            ringkasan.append([row["label"], row["income"], row["expense"],
                              row["balance"], row["savings_rate"]])

    kategori = [["Kategori", "Total", "Porsi (%)", "Transaksi", "Rata-rata"]]
    bold.add(1)
    for c in report["categories"]:
        kategori.append([c["label"], c["total"], c["share_pct"], c["count"], c["average"]])

    pemasukan = [["Tanggal", "Keterangan", "Jenis", "Jumlah", "Sumber/Pemberi", "Catatan"]]
    bold.add(1)
    for i in report["incomes"]:
        pemasukan.append([i["date"], i["title"],
                          income_type_label(i["income_type"]),
                          float(i["amount"] or 0), i["source_or_client"] or "", i["notes"] or ""])

    pengeluaran = [["Tanggal", "Keterangan", "Kategori", "Jumlah", "Metode",
                    "Jumlah/Ukuran", "Satuan", "Catatan"]]
    bold.add(1)
    for e in report["expenses"]:
        pengeluaran.append([
            e["date"], e["title"],
            category_label(e["category"]),
            float(e["amount"] or 0), e["payment_method"] or "Tunai",
            float(e["quantity"]) if e["quantity"] else "",
            e["unit"] or "", e["notes"] or "",
        ])

    sheets = [
        ("Ringkasan", _sheet_xml(ringkasan, [42, 22, 22, 18, 20], bold)),
        ("Per Kategori", _sheet_xml(kategori, [28, 18, 12, 12, 18], bold)),
        ("Pemasukan", _sheet_xml(pemasukan, [13, 34, 26, 16, 24, 30], bold)),
        ("Pengeluaran", _sheet_xml(pengeluaran, [13, 34, 24, 16, 16, 14, 10, 30], bold)),
    ]

    n = len(sheets)

    def sheet_ref(i, name):
        return (f'<sheet name="{name}" sheetId="{i+1}" '
                f'r:id="rId{i+1}"/>')

    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f'<sheets>{"".join(sheet_ref(i, name) for i, (name, _) in enumerate(sheets))}'
        '</sheets></workbook>'
    )

    wb_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(
            f'<Relationship Id="rId{i+1}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{i+1}.xml"/>'
            for i in range(n)
        )
        + f'<Relationship Id="rId{n+1}" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/>'
        '</Relationships>'
    )

    styles = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<fonts count="2">'
        '<font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><name val="Calibri"/></font>'
        '</fonts>'
        '<fills count="2"><fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
        '</cellXfs></styleSheet>'
    )

    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
        + "".join(
            f'<Override PartName="/xl/worksheets/sheet{i+1}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            for i in range(n)
        )
        + '</Types>'
    )

    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/>'
        '</Relationships>'
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", root_rels)
        z.writestr("xl/workbook.xml", workbook)
        z.writestr("xl/_rels/workbook.xml.rels", wb_rels)
        z.writestr("xl/styles.xml", styles)
        for i, (_name, xml) in enumerate(sheets):
            z.writestr(f"xl/worksheets/sheet{i+1}.xml", xml)
    return buf.getvalue()


# --------------------------------------------------------------------------
# HTML (siap cetak / simpan sebagai PDF)
# --------------------------------------------------------------------------
def render_html(report):
    s = report["summary"]

    def esc(t):
        return (str(t if t is not None else "")
                .replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

    def pct_bar(pct, tone):
        width = max(0.0, min(100.0, float(pct or 0)))
        return (f'<div class="bar"><span class="{tone}" '
                f'style="width:{width:.1f}%"></span></div>')

    cat_rows = "".join(
        f"<tr><td>{esc(c['label'])}</td>"
        f"<td class='num'>{rupiah(c['total'])}</td>"
        f"<td class='num'>{c['share_pct']:.1f}%</td>"
        f"<td>{pct_bar(c['share_pct'], 'bar-cat')}</td>"
        f"<td class='num'>{c['count']}</td>"
        f"<td class='num'>{rupiah(c['average'])}</td></tr>"
        for c in report["categories"]
    ) or "<tr><td colspan='6' class='empty'>Belum ada pengeluaran.</td></tr>"

    inc_rows = "".join(
        f"<tr><td>{esc(i['label'])}</td>"
        f"<td class='num'>{rupiah(i['total'])}</td>"
        f"<td class='num'>{i['share_pct']:.1f}%</td>"
        f"<td>{pct_bar(i['share_pct'], 'bar-in')}</td>"
        f"<td class='num'>{i['count']}</td></tr>"
        for i in report["income_sources"]
    ) or "<tr><td colspan='5' class='empty'>Belum ada pemasukan.</td></tr>"

    pay_rows = "".join(
        f"<tr><td>{esc(p['method'])}</td><td class='num'>{rupiah(p['total'])}</td>"
        f"<td class='num'>{p['share_pct']:.1f}%</td></tr>"
        for p in report["payments"]
    ) or "<tr><td colspan='3' class='empty'>Belum ada data.</td></tr>"

    month_block = ""
    if len(report["by_month"]) > 1:
        m_rows = "".join(
            f"<tr><td>{esc(m['label'])}</td>"
            f"<td class='num green'>{rupiah(m['income'])}</td>"
            f"<td class='num red'>{rupiah(m['expense'])}</td>"
            f"<td class='num {'green' if m['balance'] >= 0 else 'red'}'>{rupiah(m['balance'])}</td>"
            f"<td class='num'>{m['savings_rate']:.1f}%</td></tr>"
            for m in report["by_month"]
        )
        month_block = f"""
        <h2>Rincian per Bulan</h2>
        <table>
          <thead><tr><th>Bulan</th><th class="num">Pemasukan</th><th class="num">Pengeluaran</th>
          <th class="num">Saldo</th><th class="num">Rasio Tabungan</th></tr></thead>
          <tbody>{m_rows}</tbody>
        </table>"""

    exp_rows = "".join(
        f"<tr><td class='nowrap'>{esc(e['date'])}</td><td>{esc(e['title'])}</td>"
        f"<td>{esc(category_label(e['category']))}</td>"
        f"<td class='num red'>{rupiah(e['amount'])}</td>"
        f"<td>{esc(e['payment_method'] or 'Tunai')}</td></tr>"
        for e in report["expenses"]
    ) or "<tr><td colspan='5' class='empty'>Tidak ada transaksi.</td></tr>"

    inc_list_rows = "".join(
        f"<tr><td class='nowrap'>{esc(i['date'])}</td><td>{esc(i['title'])}</td>"
        f"<td>{esc(income_type_label(i['income_type']))}</td>"
        f"<td class='num green'>{rupiah(i['amount'])}</td>"
        f"<td>{esc(i['source_or_client'] or '-')}</td></tr>"
        for i in report["incomes"]
    ) or "<tr><td colspan='5' class='empty'>Tidak ada transaksi.</td></tr>"

    bal = s["balance"]
    bal_class = "green" if bal >= 0 else "red"
    top = s["top_category"]
    big = s["biggest_expense"]

    return f"""<!DOCTYPE html>
<html lang="id">
<head>
<meta charset="UTF-8">
<title>Laporan Keuangan {esc(report['period']['label'])}</title>
<style>
  @page {{ size: A4; margin: 16mm 14mm; }}
  * {{ box-sizing: border-box; }}
  body {{ font-family: -apple-system, "Segoe UI", Roboto, Arial, sans-serif;
         color: #1e293b; margin: 0; font-size: 11px; line-height: 1.5; }}
  .wrap {{ max-width: 900px; margin: 0 auto; padding: 24px; }}
  .head {{ display: flex; justify-content: space-between; align-items: flex-start;
           border-bottom: 3px solid #059669; padding-bottom: 12px; margin-bottom: 4px; }}
  .brand {{ font-size: 20px; font-weight: 800; color: #065f46; letter-spacing: -0.4px; }}
  .brand span {{ color: #10b981; }}
  .sub {{ color: #64748b; font-size: 10px; margin-top: 2px; }}
  .meta {{ text-align: right; font-size: 10px; color: #475569; }}
  .meta b {{ color: #1e293b; display: block; font-size: 12px; }}
  h2 {{ font-size: 12px; text-transform: uppercase; letter-spacing: 0.6px;
        color: #065f46; margin: 22px 0 8px; padding-bottom: 4px;
        border-bottom: 1px solid #e2e8f0; }}
  .kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-top: 16px; }}
  .kpi {{ border: 1px solid #e2e8f0; border-radius: 8px; padding: 10px 12px; }}
  .kpi .lb {{ font-size: 9px; text-transform: uppercase; letter-spacing: 0.4px;
              color: #64748b; font-weight: 700; }}
  .kpi .vl {{ font-size: 15px; font-weight: 800; margin-top: 3px; }}
  .kpi .ex {{ font-size: 9px; color: #94a3b8; margin-top: 2px; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 6px; }}
  th {{ background: #f1f5f9; font-size: 9px; text-transform: uppercase;
        letter-spacing: 0.4px; color: #475569; text-align: left;
        padding: 6px 8px; border-bottom: 1px solid #cbd5e1; }}
  td {{ padding: 5px 8px; border-bottom: 1px solid #f1f5f9; vertical-align: top; }}
  tbody tr:nth-child(even) {{ background: #fafafa; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }}
  .green {{ color: #047857; font-weight: 600; }}
  .red {{ color: #be123c; font-weight: 600; }}
  .nowrap {{ white-space: nowrap; }}
  .empty {{ color: #94a3b8; text-align: center; padding: 14px; font-style: italic; }}
  .bar {{ background: #e2e8f0; border-radius: 99px; height: 6px; width: 100%;
          overflow: hidden; min-width: 60px; }}
  .bar span {{ display: block; height: 100%; border-radius: 99px; }}
  .bar-cat {{ background: #f43f5e; }}
  .bar-in {{ background: #10b981; }}
  .foot {{ margin-top: 24px; padding-top: 10px; border-top: 1px solid #e2e8f0;
           font-size: 9px; color: #94a3b8; }}
  tr {{ page-break-inside: avoid; }}
  table {{ page-break-inside: auto; }}
  @media print {{
    .noprint {{ display: none !important; }}
    body {{ font-size: 10px; }}
    .wrap {{ padding: 0; max-width: none; }}
  }}
</style>
</head>
<body>
<div class="wrap">

  <div class="head">
    <div>
      <div class="brand">Bu<span>jang</span></div>
      <div class="sub">Budget Urip Jawa Tengah &middot; Laporan Keuangan Rumah Tangga</div>
    </div>
    <div class="meta">
      <b>{esc(report['period']['label'])}</b>
      {esc(report['user_label'] or 'Akun privat')}<br>
      Dibuat {esc(report['generated_at'])}
    </div>
  </div>

  <div class="kpis">
    <div class="kpi">
      <div class="lb">Pemasukan</div>
      <div class="vl green">{rupiah(s['total_income'])}</div>
      <div class="ex">{s['income_count']} transaksi</div>
    </div>
    <div class="kpi">
      <div class="lb">Pengeluaran</div>
      <div class="vl red">{rupiah(s['total_expense'])}</div>
      <div class="ex">{s['expense_count']} transaksi</div>
    </div>
    <div class="kpi">
      <div class="lb">Saldo Bersih</div>
      <div class="vl {bal_class}">{rupiah(bal)}</div>
      <div class="ex">Rasio tabungan {s['savings_rate']:.1f}%</div>
    </div>
    <div class="kpi">
      <div class="lb">Rata-rata/Hari</div>
      <div class="vl">{rupiah(s['daily_average_expense'])}</div>
      <div class="ex">hari aktif belanja</div>
    </div>
  </div>

  <p style="font-size:10px;color:#475569;margin:10px 0 0;">
    Kategori terbesar: <b>{esc(top['label']) if top else '-'}</b>
    {f"({rupiah(top['total'])} &middot; {top['share_pct']:.1f}%)" if top else ""}.
    Pengeluaran terbesar: <b>{esc(big['title']) if big else '-'}</b>
    {f"({rupiah(big['amount'])}, {esc(big['date'])})" if big else ""}.
  </p>

  {month_block}

  <h2>Pengeluaran per Kategori</h2>
  <table>
    <thead><tr><th>Kategori</th><th class="num">Total</th><th class="num">Porsi</th>
    <th></th><th class="num">Transaksi</th><th class="num">Rata-rata</th></tr></thead>
    <tbody>{cat_rows}</tbody>
  </table>

  <h2>Sumber Pemasukan</h2>
  <table>
    <thead><tr><th>Jenis</th><th class="num">Total</th><th class="num">Porsi</th>
    <th></th><th class="num">Transaksi</th></tr></thead>
    <tbody>{inc_rows}</tbody>
  </table>

  <h2>Metode Pembayaran</h2>
  <table>
    <thead><tr><th>Metode</th><th class="num">Total</th><th class="num">Porsi</th></tr></thead>
    <tbody>{pay_rows}</tbody>
  </table>

  <h2>Rincian Pemasukan</h2>
  <table>
    <thead><tr><th>Tanggal</th><th>Keterangan</th><th>Jenis</th>
    <th class="num">Jumlah</th><th>Sumber</th></tr></thead>
    <tbody>{inc_list_rows}</tbody>
  </table>

  <h2>Rincian Pengeluaran</h2>
  <table>
    <thead><tr><th>Tanggal</th><th>Keterangan</th><th>Kategori</th>
    <th class="num">Jumlah</th><th>Metode</th></tr></thead>
    <tbody>{exp_rows}</tbody>
  </table>

  <div class="foot">
    Dokumen ini dihasilkan otomatis oleh Bujang &mdash; Budget Urip Jawa Tengah
    pada {esc(report['generated_at'])}. Seluruh angka dihitung ulang dari catatan
    transaksi akun yang sedang masuk; bukan data agregat. Nominal dalam Rupiah.
    Gunakan Ctrl+P untuk mencetak atau "Simpan sebagai PDF".
  </div>
</div>
</body>
</html>"""
