"""
Seri historis terverifikasi dari Bank Indonesia.

Dua sumber, dua teknik, keduanya memakai curl.exe karena situs BI memutus
koneksi httpx.

1. BI Rate  -- bi.go.id/id/statistik/indikator/bi-rate.aspx
   BI menyematkan seluruh riwayat di dalam HTML sebagai array JavaScript:
       [1734480000000,6.00,"6,00 %"]      ->    [epoch_ms, nilai, label]
   Pola yang sama dipakai app/bi_rate.py untuk titik terakhir; di sini yang
   diambil seluruhnya (ratusan titik, mencakup beberapa tahun).

2. JISDOR  -- bi.go.id/id/statistik/informasi-kurs/jisdor/default.aspx
   Halaman JISDOR adalah grid ASP.NET yang hanya menampilkan 10 baris terakhir
   dan mengabaikan filter tanggal untuk tampilan HTML. Tombol "Export" pada
   grid yang sama mengembalikan file .xlsx berisi seluruh rentang tanggal:
       __EVENTTARGET = <prefix>ButtonExport, TextBoxFrom, TextBoxDateTo
   Tanggal mulai dibaca per tahun (bulan pada TextBoxFrom diabaikan BI), jadi
   rentang 01/01/<tahun> .. hari ini menghasilkan seluruh kurs harian sejak
   tahun itu.

Hasil scraping di-cache (TTL), dan bila internet mati modul mengembalikan
cache lama atau deret kosong -- tidak pernah membuat aplikasi gagal.
"""

import datetime
import html
import io
import re
import shutil
import subprocess
import threading
import time
import urllib.parse
import zipfile
from typing import Any, Dict, List, Optional, Tuple
import xml.etree.ElementTree as ET

BI_RATE_HISTORY_URL = "https://www.bi.go.id/id/statistik/indikator/bi-rate.aspx"
JISDOR_URL = "https://www.bi.go.id/id/statistik/informasi-kurs/jisdor/default.aspx"

# Kontrol ASP.NET pada halaman JISDOR. Tombol "Export" bukan <input> melainkan
# <a> dengan href __doPostBack, sedangkan kotak tanggal berupa <input name=...>.
_BUTTON_EXPORT_RE = re.compile(r"__doPostBack\(&#39;([^&']*ButtonExport)&#39;")
_TB_FROM_RE = re.compile(r'<input[^>]*name="([^"]*\$TextBoxFrom)"')
_TB_TO_RE = re.compile(r'<input[^>]*name="([^"]*\$TextBoxDateTo)"')

CACHE_TTL_SECONDS = 6 * 3600
CURL_TIMEOUT = 40
JISDOR_FIRST_YEAR = 2015
MAX_ATTEMPTS = 3

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"

_lock = threading.Lock()
_cache: Dict[str, Any] = {
    "bi_series": [],
    "jisdor": {},
    "fetched_at": 0.0,
    "live_once": False,
}


# --------------------------------------------------------------------------
# Transport
# --------------------------------------------------------------------------

def _curl(*args: str) -> Optional[bytes]:
    exe = shutil.which("curl")
    if not exe:
        return None
    try:
        proc = subprocess.run(
            [exe, "-s", "-L", "--max-time", str(CURL_TIMEOUT), "-A", USER_AGENT, *args],
            capture_output=True,
            timeout=CURL_TIMEOUT + 15,
        )
        if proc.returncode != 0:
            return None
        return proc.stdout or None
    except Exception:
        return None


def _curl_get(url: str) -> Optional[str]:
    body = _curl(url)
    if not body:
        return None
    text = body.decode("utf-8", errors="replace")
    return text if len(text) > 10_000 else None


# --------------------------------------------------------------------------
# BI Rate
# --------------------------------------------------------------------------

def parse_bi_rate_history(raw_html: str) -> List[Dict[str, Any]]:
    """Ekstrak seluruh deret BI Rate dari array JS di halaman bi-rate.aspx."""
    text = html.unescape(raw_html)
    pairs = re.findall(r'\[(\d{13}),([0-9.]+),"', text)
    if not pairs:
        return []

    unique = sorted({(int(a), float(b)) for a, b in pairs}, key=lambda x: x[0])
    return [
        {
            "date": datetime.datetime.fromtimestamp(
                ts / 1000, datetime.timezone.utc
            ).strftime("%Y-%m-%d"),
            "value": value,
        }
        for ts, value in unique
    ]


def _fetch_bi_rate_history() -> List[Dict[str, Any]]:
    raw = _curl_get(BI_RATE_HISTORY_URL)
    return parse_bi_rate_history(raw) if raw else []


# --------------------------------------------------------------------------
# JISDOR
# --------------------------------------------------------------------------

def _hidden_fields(page: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for tag in re.findall(r'<input[^>]*type="hidden"[^>]*>', page, re.I):
        name = re.search(r'name="([^"]+)"', tag)
        if not name:
            continue
        value = re.search(r'value="([^"]*)"', tag)
        out[name.group(1)] = html.unescape(value.group(1)) if value else ""
    return out


def _jisdor_controls(page: str) -> Optional[Tuple[str, str, str]]:
    btn = _BUTTON_EXPORT_RE.search(page)
    frm = _TB_FROM_RE.search(page)
    to = _TB_TO_RE.search(page)
    if not (btn and frm and to):
        return None
    return btn.group(1), frm.group(1), to.group(1)


def _parse_xlsx_rows(blob: bytes) -> List[Tuple[str, str]]:
    """Ambil pasangan (tanggal, nilai) dari kolom tanggal + kurs file export BI."""
    try:
        zf = zipfile.ZipFile(io.BytesIO(blob))
    except Exception:
        return []

    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    shared: List[str] = []
    root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
    for si in root.findall(_NS + "si"):
        shared.append("".join(t.text or "" for t in si.iter(_NS + "t")))

    try:
        sheet = ET.fromstring(zf.read("xl/worksheets/sheet1.xml"))
    except KeyError:
        return []

    rows: List[Tuple[str, str]] = []
    for row in sheet.iter(_NS + "row"):
        cells: List[str] = []
        for cell in row.findall(_NS + "c"):
            kind = cell.get("t")
            val = cell.find(_NS + "v")
            if kind == "s" and val is not None and val.text is not None:
                idx = int(val.text)
                cells.append(shared[idx] if idx < len(shared) else "")
            elif val is not None and val.text is not None:
                cells.append(val.text)
            else:
                cells.append("")

        # Baris data: kolom 1 = nomor urut, kolom 2 = tanggal, kolom 3 = kurs
        if len(cells) >= 3 and cells[0].strip().isdigit():
            date_s = cells[1]
            rate_s = cells[2]
            if re.search(r"\d{4}", date_s) and rate_s.strip():
                rows.append((date_s, rate_s))
    return rows


def parse_jisdor_rate(rate_text: str) -> Optional[float]:
    """'16.725,00' -> 16725.0"""
    cleaned = re.sub(r"[^\d,.]", "", rate_text)
    if not cleaned:
        return None
    # Format Indonesia: titik ribuan, koma desimal
    if "," in cleaned:
        whole, _, frac = cleaned.rpartition(",")
        cleaned = whole.replace(".", "") + "." + frac
    else:
        cleaned = cleaned.replace(".", "")
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_jisdor_date(date_text: str) -> Optional[str]:
    """
    Tanggal pada file ekspor BI -> ISO 'YYYY-MM-DD'.

    BI memakai M/D/YYYY pada sel (Excel) sementara input filter memakai
    D/M/YYYY. Karena itu urutannya dideteksi dari nilainya: bila angka
    pertama > 12 berarti hari; bila angka kedua > 12 berarti bulan di depan.
    Bila keduanya <= 12, dipakai M/D/YYYY sesuai bentuk sel Excel.
    """
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", date_text)
    if not m:
        return None
    first, second, year = int(m.group(1)), int(m.group(2)), int(m.group(3))

    if first > 12:
        day, month = first, second
    elif second > 12:
        month, day = first, second
    else:
        month, day = first, second

    try:
        return datetime.date(year, month, day).isoformat()
    except ValueError:
        return None


def _dmy(d: datetime.date) -> str:
    return f"{d.day:02d}/{d.month:02d}/{d.year}"


def _jisdor_export(from_date: datetime.date, to_date: datetime.date) -> List[Tuple[str, str]]:
    """Minta file .xlsx JISDOR untuk rentang tanggal (input BI: DD/MM/YYYY)."""
    page = _curl_get(JISDOR_URL)
    if not page:
        return []

    controls = _jisdor_controls(page)
    if not controls:
        return []

    from_s, to_s = _dmy(from_date), _dmy(to_date)
    fields = _hidden_fields(page)
    body = _jisdor_body(fields, controls, from_s, to_s)

    for _ in range(MAX_ATTEMPTS):
        blob = _curl_with_body(body)
        if blob and blob[:2] == b"PK":
            return _parse_xlsx_rows(blob)

        # Viewstate kedaluwarsa: ambil halaman baru lalu ulangi
        page = _curl_get(JISDOR_URL)
        controls = _jisdor_controls(page) if page else None
        if not controls:
            return []
        body = _jisdor_body(_hidden_fields(page), controls, from_s, to_s)
        time.sleep(1)
    return []


def _jisdor_body(
    fields: Dict[str, str], controls: Tuple[str, str, str], from_s: str, to_s: str
) -> bytes:
    fields = dict(fields)
    fields["__EVENTTARGET"] = controls[0]
    fields["__EVENTARGUMENT"] = ""
    fields[controls[1]] = from_s
    fields[controls[2]] = to_s
    return urllib.parse.urlencode(fields, quote_via=urllib.parse.quote).encode()


def _curl_with_body(body: bytes) -> Optional[bytes]:
    exe = shutil.which("curl")
    if not exe:
        return None
    try:
        proc = subprocess.run(
            [exe, "-s", "-L", "--max-time", str(CURL_TIMEOUT), "-A", USER_AGENT,
             "-H", "Content-Type: application/x-www-form-urlencoded",
             "-e", JISDOR_URL,
             JISDOR_URL, "--data-binary", "@-"],
            input=body,
            capture_output=True,
            timeout=CURL_TIMEOUT + 15,
        )
        if proc.returncode != 0:
            return None
        return proc.stdout or None
    except Exception:
        return None


def _fetch_jisdor_history(years: int = 2) -> List[Dict[str, Any]]:
    """
    Kurs JISDOR harian untuk `years` tahun terakhir.

    Satu permintaan bisa mencakup beberapa tahun sekaligus, jadi cukup satu
    kali ekspor. Bila kosong, coba mundur per tahun.
    """
    today = datetime.date.today()
    first_year = max(JISDOR_FIRST_YEAR, today.year - years + 1)
    start = datetime.date(first_year, 1, 1)

    raw = _jisdor_export(start, today)
    while not raw and start.year < today.year:
        start = datetime.date(start.year + 1, 1, 1)
        raw = _jisdor_export(start, today)

    out: Dict[str, float] = {}
    for date_s, rate_s in raw:
        iso = parse_jisdor_date(date_s)
        rate = parse_jisdor_rate(rate_s)
        if iso and rate:
            out[iso] = rate

    return [{"date": d, "value": v} for d, v in sorted(out.items())]


# --------------------------------------------------------------------------
# Agregasi bulanan
# --------------------------------------------------------------------------

def monthly_from_daily(
    daily: List[Dict[str, Any]], months: List[str], how: str = "avg"
) -> List[Optional[float]]:
    """
    Rapatkan deret harian ke slot bulanan `months` (format YYYY-MM).

    how="avg"    -> rata-rata harian dalam bulan itu
    how="last"   -> nilai pada hari terakhir bulan itu
    Bulan tanpa data -> None (jangan dikarang).
    """
    buckets: Dict[str, List[float]] = {}
    for row in daily:
        buckets.setdefault(row["date"][:7], []).append(row["value"])

    out: List[Optional[float]] = []
    for m in months:
        vals = buckets.get(m)
        if not vals:
            out.append(None)
        elif how == "last":
            out.append(round(vals[-1], 2))
        else:
            out.append(round(sum(vals) / len(vals), 2))
    return out


def monthly_rate_from_events(
    events: List[Dict[str, Any]], months: List[str]
) -> List[Optional[float]]:
    """Nilai BI Rate yang berlaku pada akhir tiap bulan (step function)."""
    out: List[Optional[float]] = []
    for m in months:
        end = m + "-31"
        applicable = [e["value"] for e in events if e["date"] <= end]
        out.append(applicable[-1] if applicable else None)
    return out


# --------------------------------------------------------------------------
# API publik
# --------------------------------------------------------------------------

def _is_fresh(now: float) -> bool:
    return (now - _cache["fetched_at"]) < CACHE_TTL_SECONDS


def refresh(force: bool = False) -> Dict[str, Any]:
    """
    Ambil ulang BI Rate + JISDOR. Return ringkasan status.

    Bila pengambilan gagal dan cache masih ada, cache lama dipertahankan
    dengan mode "cache"/"fallback".
    """
    now = time.time()
    with _lock:
        if not force and _cache["live_once"] and _is_fresh(now):
            return status()

        bi = _fetch_bi_rate_history()
        jisdor = _fetch_jisdor_history()

        if bi:
            _cache["bi_series"] = bi
            _cache["live_once"] = True
        if jisdor:
            _cache["jisdor"] = {"daily": jisdor, "fetched_at": int(now)}
            _cache["live_once"] = True
        if bi or jisdor:
            _cache["fetched_at"] = now

        return status()


def status() -> Dict[str, Any]:
    bi = _cache["bi_series"]
    jisdor = _cache.get("jisdor") or {}
    daily = jisdor.get("daily") or []
    fresh = _is_fresh(time.time())

    if fresh:
        mode = "live"
    elif bi or daily:
        mode = "cache"
    else:
        mode = "fallback"

    return {
        "mode": mode,
        "stale": not fresh,
        "fetched_at": int(_cache["fetched_at"]),
        "bi_rate": {
            "available": bool(bi),
            "points": len(bi),
            "first": bi[0]["date"] if bi else None,
            "last": bi[-1]["date"] if bi else None,
            "source": "Bank Indonesia - tabel historis BI Rate",
        },
        "jisdor": {
            "available": bool(daily),
            "points": len(daily),
            "first": daily[0]["date"] if daily else None,
            "last": daily[-1]["date"] if daily else None,
            "fetched_at": jisdor.get("fetched_at"),
            "source": "Bank Indonesia - tabel JISDOR (ekspor resmi)",
        },
    }


def get_bi_rate_history(force: bool = False) -> List[Dict[str, Any]]:
    refresh(force=force)
    return list(_cache["bi_series"])


def get_jisdor_history(force: bool = False) -> List[Dict[str, Any]]:
    refresh(force=force)
    return list((_cache.get("jisdor") or {}).get("daily") or [])
