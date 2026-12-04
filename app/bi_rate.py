"""
Pengambil suku bunga acuan (BI Rate) langsung dari situs resmi Bank Indonesia.

Situs BI memblokir User-Agent httpx (koneksi diputus). curl.exe berhasil
dengan User-Agent browser, jadi pengambilan memakai curl.

BI menyematkan data historis sebagai array JS:
    [1734480000000,6, "6,00 %"]  →  [epoch_ms, nilai, label]

Pendekatan sama seperti modul kurs: cache, fallback, dan tidak pernah
membuat aplikasi gagal karena internet mati.
"""

import re
import html
import json
import time
import shutil
import subprocess
import threading
import datetime
from typing import Any, Dict, List, Optional

BI_RATE_URL = "https://www.bi.go.id/id/statistik/indikator/bi-rate.aspx"

# nilai acuan cadangan bila semua sumber gagal (BI Rate per 18 Nov 2026)
FALLBACK_BI_RATE = 6.00
FALLBACK_BI_PERIOD = "18 November 2026"

CACHE_TTL_SECONDS = 3600  # BI Rate hanya berubah ~bulanan; 1 jam cukup longgar
CURL_TIMEOUT = 25

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

_lock = threading.Lock()
_cache: Dict[str, Any] = {
    "value": None,
    "period": None,
    "history": [],
    "fetched_at": 0.0,
    "stale": True,
}

def _curl_get(url: str) -> Optional[str]:
    """Ambil HTML via curl.exe (httpx diblokir situs BI)."""
    exe = shutil.which("curl")
    if not exe:
        return None
    try:
        proc = subprocess.run(
            [exe, "-s", "-L", "--max-time", str(CURL_TIMEOUT), "-A", USER_AGENT, url],
            capture_output=True,
            timeout=CURL_TIMEOUT + 10,
        )
        if proc.returncode != 0:
            return None
        body = proc.stdout.decode("utf-8", errors="replace")
        return body if len(body) > 10_000 else None
    except Exception:
        return None


def _parse_rate_series(raw_html: str) -> Optional[List[Dict[str, Any]]]:
    """
    Ekstrak deret historis BI Rate dari HTML.

    Pola: [<13 digit epoch ms>,<nilai>,"<label>"]
    """
    text = html.unescape(raw_html)
    pairs = re.findall(r'\[(\d{13}),([0-9.]+),"', text)
    if not pairs:
        return None

    unique = sorted({(int(a), float(b)) for a, b in pairs}, key=lambda x: x[0])
    history = [
        {
            "date": datetime.datetime.fromtimestamp(ts / 1000, datetime.timezone.utc).strftime("%Y-%m-%d"),
            "value": value,
        }
        for ts, value in unique
    ]
    return history or None


def _format_period(iso_date: str) -> str:
    try:
        d = datetime.date.fromisoformat(iso_date)
        bulan = [
            "Januari", "Februari", "Maret", "April", "Mei", "Juni",
            "Juli", "Agustus", "September", "Oktober", "November", "Desember",
        ]
        return f"{d.day} {bulan[d.month - 1]} {d.year}"
    except Exception:
        return iso_date


def get_bi_rate(force_refresh: bool = False) -> Dict[str, Any]:
    """
    Return dict BI Rate terkini.

    Struktur: value, period, change_bps, previous, history (12 titik terakhir),
    source, stale, mode ("live" | "cache" | "fallback")
    """
    now = time.time()

    with _lock:
        fresh = (now - _cache["fetched_at"]) < CACHE_TTL_SECONDS
        if _cache["value"] is not None and fresh and not force_refresh:
            return _build(cached=True)

        raw = _curl_get(BI_RATE_URL)
        history = _parse_rate_series(raw) if raw else None

        if history:
            latest = history[-1]
            previous = history[-2]["value"] if len(history) > 1 else latest["value"]
            _cache.update(
                value=latest["value"],
                period=_format_period(latest["date"]),
                history=history[-12:],
                previous=previous,
                fetched_at=now,
                stale=False,
                source_live_once=True,
            )
            return _build(cached=False)

        # Gagal ambil data baru
        if _cache["value"] is not None:
            _cache["stale"] = True
            return _build(cached=True)

        _cache.update(
            value=FALLBACK_BI_RATE,
            period=FALLBACK_BI_PERIOD,
            history=[{"date": "2026-11-18", "value": FALLBACK_BI_RATE}],
            previous=FALLBACK_BI_RATE,
            fetched_at=now,
            stale=True,
        )
        return _build(cached=False)


def _build(cached: bool) -> Dict[str, Any]:
    value = _cache["value"]
    previous = _cache.get("previous", value)
    change_bps = round((value - previous) * 100)

    if _cache["stale"]:
        mode = "cache" if _cache.get("source_live_once") else "fallback"
    else:
        mode = "live"

    return {
        "value": value,
        "period": _cache["period"],
        "previous": previous,
        "change_bps": change_bps,
        "trend": "naik" if change_bps > 0 else ("turun" if change_bps < 0 else "stabil"),
        "history": _cache["history"],
        "source": "Bank Indonesia (bi.go.id)",
        "fetched_at": int(_cache["fetched_at"]),
        "stale": bool(_cache["stale"]),
        "cached": cached,
        "mode": mode,
    }
