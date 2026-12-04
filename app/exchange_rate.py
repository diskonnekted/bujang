"""
Pengambil kurs USD/IDR live dengan cache dan fallback berlapis.

Sumber (urut prioritas):
1. open.er-api.com  — gratis, tanpa API key, data harian.
2. api.frankfurter.app — cadangan (ECB reference).

Prinsip: aplikasi TIDAK boleh gagal hanya karena internet mati.
Jika semua sumber gagal, pakai nilai terakhir yang di-cache; bila cache
kosong, pakai acuan struktural BASE_USD dan tandai data sebagai "stale".
"""

import time
import threading
from typing import Any, Dict, Optional

import httpx

# Acuan struktural — dipakai sebagai nilai awal & cadangan terakhir.
BASE_USD = 16650.0

# Cache TTL: kurs tidak perlu diambil tiap request.
CACHE_TTL_SECONDS = 600  # 10 menit
REQUEST_TIMEOUT = 8.0

_lock = threading.Lock()
_cache: Dict[str, Any] = {
    "kurs": None,
    "source": None,
    "as_of": None,
    "fetched_at": 0.0,
    "stale": True,
}

SOURCES = [
    {
        "name": "open.er-api.com",
        "url": "https://open.er-api.com/v6/latest/USD",
        "parse": lambda d: (float(d["rates"]["IDR"]), d.get("time_last_update_utc")),
    },
    {
        "name": "frankfurter.app",
        "url": "https://api.frankfurter.app/latest?from=USD&to=IDR",
        "parse": lambda d: (float(d["rates"]["IDR"]), d.get("date")),
    },
]


def _fetch_remote() -> Optional[Dict[str, Any]]:
    """Coba setiap sumber berurutan. Kembalikan hasil pertama yang valid."""
    for src in SOURCES:
        try:
            res = httpx.get(src["url"], timeout=REQUEST_TIMEOUT, follow_redirects=True)
            if res.status_code != 200:
                continue
            data = res.json()  # sumber bisa balas HTML → ValueError/JSONDecodeError
            rate, as_of = src["parse"](data)
            # Sanity check: kurs rupiah realistis
            if not (5000 <= rate <= 50000):
                continue
            return {"kurs": round(rate, 2), "source": src["name"], "as_of": as_of}
        except Exception:
            continue
    return None


def get_live_usd_idr(force_refresh: bool = False) -> Dict[str, Any]:
    """
    Return dict berisi kurs USD/IDR terbaru.

    Struktur:
      kurs, base_kurs, change_pct, source, as_of, fetched_at,
      stale (bool), cached (bool), mode ("live" | "cache" | "fallback")
    """
    now = time.time()

    with _lock:
        fresh = (now - _cache["fetched_at"]) < CACHE_TTL_SECONDS
        if _cache["kurs"] is not None and fresh and not force_refresh:
            return _build_response(cached=True)

        remote = _fetch_remote()

        if remote:
            _cache.update(
                kurs=remote["kurs"],
                source=remote["source"],
                as_of=remote["as_of"],
                fetched_at=now,
                stale=False,
            )
            return _build_response(cached=False)

        # Gagal ambil data baru
        if _cache["kurs"] is not None:
            _cache["stale"] = True
            return _build_response(cached=True)

        # Tidak ada cache sama sekali → pakai acuan struktural
        _cache.update(
            kurs=BASE_USD,
            source="acuan-struktural",
            as_of=None,
            fetched_at=now,
            stale=True,
        )
        return _build_response(cached=False)


def _build_response(cached: bool) -> Dict[str, Any]:
    kurs = _cache["kurs"]
    change_pct = (kurs / BASE_USD - 1.0) * 100

    if _cache["stale"]:
        mode = "cache" if _cache["source"] != "acuan-struktural" else "fallback"
    else:
        mode = "live"

    return {
        "kurs": kurs,
        "base_kurs": BASE_USD,
        "change_pct": round(change_pct, 2),
        "source": _cache["source"],
        "as_of": _cache["as_of"],
        "fetched_at": int(_cache["fetched_at"]),
        "stale": bool(_cache["stale"]),
        "cached": cached,
        "mode": mode,
    }
