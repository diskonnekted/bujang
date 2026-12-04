"""Harga BBM live dari MyPertamina (API resmi Pertamina).

Pola sumber & scraper mengikuti app/bi_rate.py: situs blokir httpx,
jadi lewat curl dengan User-Agent peramban. Endpoint:
    GET /v2/price/check-source?code=PRICING_SOURCE  -> sumber harga
    GET /price?province=<nama>                      -> bila sumber NOPROFIT
    GET /v2/price?province=<nama>                   -> bila sumber PROFIT
Respons /price berisi seluruh provinsi: {data: {data: [{province, list_price: ...}]}}

Harga PERTALITE datang sebagai "Rp 10.000", produk lain sebagai "16300";
yang belum tersedia datang "0" -- ketiganya dinormalisasi ke rupiah bulat.
"""
import json
import re
import shutil
import subprocess
import time

BASE_URL = "https://api.web.mypertamina.id"
CHECK_URL = BASE_URL + "/v2/price/check-source?code=PRICING_SOURCE"
PRICE_V2_URL = BASE_URL + "/v2/price"
PRICE_URL = BASE_URL + "/price"
CACHE_TTL_SECONDS = 6 * 3600
CURL_TIMEOUT = 40
DEFAULT_PROVINCE = "Jawa Tengah"
USER_AGENT = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

# Pemetaan kode produk API -> label acuan yang dipakai di aplikasi.
# Kunci di sini harus sama dengan `name` pada seed_data.CENTRAL_JAVA_PRICE_SEED
# agar overlay harga live menimpa baris katalog yang tepat.
PRODUCT_LABELS = {
    "PERTALITE": "BBM Pertalite (RON 90)",
    "PERTAMAX": "BBM Pertamax (RON 92)",
    "PERTAMAX TURBO": "BBM Pertamax Turbo (RON 98)",
    "DEXLITE": "BBM Dexlite (CN 51)",
    "PERTAMINA DEX": "BBM Pertamina Dex (CN 53)",
}

# Cuplikan terverifikasi dari API MyPertamina (Prov. Jawa Tengah), ber-key
# KODE PRODUK seperti bentuk API. Dipakai kalau jaringan gagal, agar
# aplikasi tetap jujur: datanya diberi tanda stale.
FALLBACK = {
    "PERTALITE": 10000,
    "PERTAMAX": 15950,
    "PERTAMAX TURBO": 19600,
    "DEXLITE": 23700,
}
FALLBACK_UPDATED = "2026-09-02"

_state = {"data": None, "fetched_at": 0.0, "ok": False, "error": None}


def _curl_json(url):
    exe = shutil.which("curl")
    if not exe:
        raise RuntimeError("curl tidak ditemukan di PATH")
    cmd = [exe, "-s", "-L", "--max-time", str(CURL_TIMEOUT),
           "-A", USER_AGENT, "-H", "Accept: application/json", url]
    res = subprocess.run(cmd, capture_output=True, timeout=CURL_TIMEOUT + 10)
    if res.returncode != 0:
        raise RuntimeError(f"curl exit {res.returncode}")
    return json.loads(res.stdout.decode("utf-8", errors="replace"))


def _parse_price(raw):
    """'Rp 10.000' / '16300' / '0' -> int rupiah; 0 berarti belum tersedia."""
    if raw is None:
        return None
    cleaned = re.sub(r"[^\d]", "", str(raw))
    if not cleaned:
        return None
    value = int(cleaned)
    return value or None  # "0" -> tidak tersedia


def parse_price_payload(payload):
    """Respons /price -> {nama_provinsi: {PRODUCT: {"price": int, "updated": iso}}}"""
    body = payload.get("data") or {}
    rows = body.get("data")
    if not isinstance(rows, list):
        return {}
    out = {}
    for region in rows:
        province = str(region.get("province") or "").strip()
        if not province:
            continue
        fuels = {}
        for item in region.get("list_price") or []:
            product = str(item.get("product") or "").strip().upper()
            price = _parse_price(item.get("price"))
            updated = str(item.get("updatedDate") or "")[:10] or None
            if product:
                fuels[product] = {"price": price, "updated": updated}
        out[province] = fuels
    return out


def _fetch_all():
    source = None
    try:
        check = _curl_json(CHECK_URL)
        source = ((check.get("data") or {}).get("data") or {}).get("pricingSource")
    except Exception:
        source = None  # bila cek gagal, coba kedua endpoint urut
    for url in ([PRICE_V2_URL, PRICE_URL] if source == "PROFIT" else [PRICE_URL, PRICE_V2_URL]):
        try:
            payload = _curl_json(url)
            regions = parse_price_payload(payload)
            if regions:
                return regions, url
        except Exception:
            continue
    raise RuntimeError("endpoint harga BBM MyPertamina tidak merespons")


def refresh(force=False):
    """Tarik harga live; menyimpan cache 6 jam agar tidak membebani API."""
    now = time.time()
    if not force and _state["data"] and now - _state["fetched_at"] < CACHE_TTL_SECONDS:
        return _state
    try:
        regions, url = _fetch_all()
        _state.update({
            "data": regions, "fetched_at": now, "ok": True, "error": None,
            "source_url": url,
        })
    except Exception as exc:
        _state.update({"ok": False, "error": str(exc), "fetched_at": now})
    return _state


def reset_cache():
    _state.update({"data": None, "fetched_at": 0.0, "ok": False, "error": None})


def get_province(province=DEFAULT_PROVINCE, force=False):
    """Harga BBM satu provinsi -> {ok, stale, province, last_update, fuels{}}."""
    state = refresh(force)
    if state["ok"] and state["data"]:
        target = province and next(
            (k for k in state["data"]
             if k.lower() == str(province).lower()
             or k.lower().endswith(str(province).lower())),
            None)
        fuels = state["data"].get(target, {}) if target else {}
        updated = max((f["updated"] or "" for f in fuels.values()), default=None)
        return {
            "ok": True, "stale": False, "province": target or province,
            "last_update": updated, "source": "MyPertamina (API resmi Pertamina)",
            "fuels": fuels,
        }
    # Fallback: tetap tampilkan angka terverifikasi, tapi tandai basi.
    return {
        "ok": False, "stale": True, "province": province,
        "last_update": FALLBACK_UPDATED, "error": state.get("error"),
        "source": "cache terverifikasi (API live tidak terjangkau)",
        "fuels": {code: {"price": price, "updated": FALLBACK_UPDATED}
                  for code, price in FALLBACK.items()},
    }


def overlay(province=DEFAULT_PROVINCE):
    """Map label acuan katalog -> harga live, untuk menimpa baris katalog.

    Murni baca state cache: tidak pernah memanggil jaringan, supaya jalur
    request /api/prices tetap cepat dan pengujian tidak menyentuh API
    eksternal. Pengisian cache dilakukan thread latar belakang sejak
    aplikasi hidup. Cache kedaluwarsa tetap dipakai, hanya ditandai stale.
    """
    if not _state["ok"] or not _state["data"]:
        return {}
    target = next(
        (k for k in _state["data"]
         if k.lower() == str(province).lower()
         or k.lower().endswith(str(province).lower())),
        None)
    fuels = _state["data"].get(target, {}) if target else {}
    stale = _state["fetched_at"] > 0 and \
        (time.time() - _state["fetched_at"]) > CACHE_TTL_SECONDS
    out = {}
    for code, label in PRODUCT_LABELS.items():
        item = fuels.get(code)
        if item and item["price"]:
            out[label] = {
                "price": item["price"],
                "updated": item["updated"],
                "stale": stale,
            }
    return out


def cache_loop():
    """Jaga cache tetap segar sepanjang umur aplikasi (tiap TTL)."""
    while True:
        refresh(force=True)
        time.sleep(CACHE_TTL_SECONDS)


def status():
    """Kesehatan cache tanpa memicu fetch (aman dipanggil berulang)."""
    return {
        "ok": _state["ok"],
        "error": _state.get("error"),
        "cached": bool(_state["data"]),
        "age_seconds": int(time.time() - _state["fetched_at"]) if _state["fetched_at"] else None,
        "provinces": len(_state["data"]) if _state["data"] else 0,
        "source_url": _state.get("source_url"),
    }
