"""Benchmark harga komoditas global dari Trading Economics.

Halaman komoditas TE memuat blok JSON ``TEChartsMeta`` berisi nilai
terakhir, tanggal, serta nilai pembanding (sebulan / setahun), plus
``TEForecast``. Halaman terbuka tanpa perlu API key.

Dipasangkan dengan harga pasar lokal (semarang_prices) untuk menjelaskan
kenapa harga rupiah bergerak: kedelai dunia naik/turun + kurs bergerak
= harga daging kedelai di pasar Bandarjo.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import time
from datetime import datetime, timezone

BASE_URL = "https://id.tradingeconomics.com/commodity/{slug}"

CACHE_TTL_SECONDS = 6 * 3600
CURL_TIMEOUT = 45

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

COMMODITIES = {
    "soybeans": {
        "label": "Kedelai (CBOT, AS)",
        "unit": "USD/bushel",
        "exchange": "CBOT",
        "relevance": "Patokan harga kedelai impor yang jadi bahan tahu & tempe.",
    },
    "eggs-ch": {
        "label": "Telur (DCE, Tiongkok)",
        "unit": "CNY/500kg",
        "exchange": "DCE",
        "relevance": "Patokan harga telur Asia; bukan acuan langsung pasar Indonesia.",
    },
}

_state = {"documents": {}, "fetched_at": None, "status": "belum", "error": None}


def _fetch_html(slug):
    url = BASE_URL.format(slug=slug)
    fd, path = tempfile.mkstemp(suffix=".html")
    os.close(fd)
    try:
        proc = subprocess.run(
            ["curl.exe", "-s", "-L", "-A", USER_AGENT,
             "--max-time", str(CURL_TIMEOUT), url, "-o", path],
            capture_output=True, text=True, timeout=CURL_TIMEOUT + 10,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"curl gagal (exit {proc.returncode})")
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            body = fh.read()
        if "TEChartsMeta" not in body:
            raise RuntimeError("halaman tidak memuat TEChartsMeta")
        return body
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def _grab(blob, key):
    m = re.search(r'"' + re.escape(key) + r'"\s*:\s*"?([^,"}]+)"?', blob)
    if not m:
        return None
    raw = m.group(1).strip().strip('"')
    try:
        return float(raw)
    except ValueError:
        return raw


def _ms_to_iso(raw):
    """'\\/Date(243734400000)\\/' -> '1977-09-01'."""
    m = re.search(r"Date\((-?\d+)\)", str(raw or ""))
    if not m:
        return None
    try:
        return datetime.fromtimestamp(int(m.group(1)) / 1000, timezone.utc).date().isoformat()
    except (OverflowError, OSError, ValueError):
        return None


def parse_commodity_page(text):
    meta = re.search(r"TEChartsMeta\s*=\s*(\[[\s\S]*?\]);", text)
    if not meta:
        raise ValueError("TEChartsMeta tidak ditemukan")
    blob = meta.group(1)

    last = _grab(blob, "last")
    name = _grab(blob, "name")
    ticker = _grab(blob, "ticker")
    first_date = _ms_to_iso(_grab(blob, "first_date"))

    forecast = None
    fc = re.search(r"TEForecast\s*=\s*\[([^\]]*)\]", text)
    if fc:
        parsed = []
        for v in fc.group(1).split(","):
            v = v.strip().strip('"')
            if not v:
                continue
            try:
                parsed.append(float(v))
            except ValueError:
                parsed.append(v)
        forecast = parsed or None

    updated = re.search(r"TELastUpdate\s*=\s*'([^']*)'", text)
    upd = updated.group(1) if updated else None
    if upd and re.fullmatch(r"\d{14}", upd):
        upd = f"{upd[:4]}-{upd[4:6]}-{upd[6:8]}"

    return {
        "ok": True,
        "name": name,
        "ticker": ticker,
        "last": last,
        "first_date": first_date,
        "forecast": forecast,
        "updated": upd,
    }


def _refresh_all():
    out = {}
    for key, spec in COMMODITIES.items():
        try:
            doc = parse_commodity_page(_fetch_html(key))
            doc.update({"label": spec["label"], "unit": spec["unit"],
                        "exchange": spec["exchange"],
                        "relevance": spec["relevance"], "key": key})
            out[key] = doc
        except Exception as exc:  # noqa: BLE001 - satu komoditas boleh gagal
            out[key] = {
                "ok": False, "key": key, "label": spec["label"],
                "unit": spec["unit"], "exchange": spec["exchange"],
                "relevance": spec["relevance"],
                "error": str(exc)[:160],
            }
    return out


def refresh(force=False):
    now = time.time()
    if not force and _state["fetched_at"] and now - _state["fetched_at"] < CACHE_TTL_SECONDS:
        return _state
    _state["fetched_at"] = now
    try:
        docs = _refresh_all()
        _state["documents"] = docs
        _state["status"] = "live" if any(d.get("ok") for d in docs.values()) else "fallback"
        _state["error"] = None
    except Exception as exc:  # noqa: BLE001
        _state["status"] = "fallback" if not _state["documents"] else "live"
        _state["error"] = str(exc)[:200]
        _state["fetched_at"] = now - CACHE_TTL_SECONDS + 300
    return _state


def status():
    return {
        "status": _state["status"],
        "error": _state["error"],
        "fetched_at": (
            datetime.fromtimestamp(_state["fetched_at"], timezone.utc).isoformat()
            if _state["fetched_at"] else None
        ),
        "commodities": list(COMMODITIES),
        "source_url": BASE_URL.format(slug="soybeans"),
    }


def summary():
    return {
        "status": status(),
        "items": [_state["documents"].get(k) or {"ok": False, "key": k,
                                                 "label": s["label"], "unit": s["unit"],
                                                 "exchange": s["exchange"]}
                  for k, s in COMMODITIES.items()],
    }


def reset_cache():
    _state.update({"documents": {}, "fetched_at": None, "status": "belum", "error": None})


if __name__ == "__main__":
    refresh(force=True)
    data = summary()
    print(json.dumps(data, indent=1, ensure_ascii=False).encode("ascii", "replace").decode())
