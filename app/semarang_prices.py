"""Harga pangan harian tingkat pasar di Kabupaten Semarang.

Sumber: https://data.semarangkab.go.id/variant-price/<uuid>

Halaman variant-price memuat harga rupiah per kg untuk tiap pasar
(Bandarjo, Projo, ...) plus riwayat harian dalam tabel HTML. Parameter
``?range=`` menerima 1_week | 1_month | 3_months | 6_months | 1_year |
5_years | all.

Modul ini menyediakan transport (curl.exe, karena situs menolak httpx),
cache ber-TTL, dan fallback statis supaya endpoint tetap hidup saat
situs sumber mati.
"""

from __future__ import annotations

import html
import json
import os
import re
import subprocess
import tempfile
import time
from datetime import datetime, timezone

BASE_URL = "https://data.semarangkab.go.id/variant-price"
DETAIL_URL = BASE_URL + "/{uid}?range={range}"

CACHE_TTL_SECONDS = 6 * 3600
CURL_TIMEOUT = 45
DEFAULT_RANGE = "all"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# Komoditas yang dipakai aplikasi. UUID diambil dari halaman indeks
# /variant-price (kartu "ph-*").
COMMODITIES = {
    "kedelai_impor": {
        "uid": "a55f689c-3840-4933-8d27-16767148d93e",
        "label": "Kedelai Impor",
        "import_share": 1.0,
        "note": "Bahan baku tahu & tempe; hampir seluruhnya impor (AS/Brasil).",
    },
    "tepung_terigu": {
        "uid": "1d79cc37-4746-4cdb-9a69-ebb8ad0310d3",
        "label": "Tepung Terigu",
        "import_share": 1.0,
        "note": "Gandum 100% impor; harga tepung mengikuti kurs & harga gandum.",
    },
    "telur_ayam_ras": {
        "uid": "800fdd19-95b4-4537-9bd5-c6590abfc264",
        "label": "Telur Ayam Ras",
        "import_share": 0.35,
        "note": "Pakan ternak (jagung & bungkil kedelai) sebagian impor.",
    },
    "tahu_putih": {
        "uid": "b9220714-ba04-4e09-8324-5a7c06513ce5",
        "label": "Tahu Putih",
        "import_share": 0.9,
        "note": "Turunan langsung kedelai impor.",
    },
    "tempe_bungkus": {
        "uid": "4a023046-3969-4b25-abe7-ff62423c0094",
        "label": "Tempe Bungkus",
        "import_share": 0.9,
        "note": "Turunan langsung kedelai impor.",
    },
    "minyak_goreng_curah": {
        "uid": "a52df771-02fb-4653-bd1a-8cdd3eb3e575",
        "label": "Minyak Goreng Curah",
        "import_share": 0.2,
        "note": "Berbasis CPO domestik; impor terbatas pada kemasan/input.",
    },
    "beras_c4_medium": {
        "uid": "3cbe81b6-b883-4ef2-9cdf-6d4e56cd30a1",
        "label": "Beras Medium",
        "import_share": 0.15,
        "note": "Pembanding non-impor untuk melihat efek kurs relatif.",
    },
}

# Dipakai bila situs sumber tidak bisa dihubungi (nilai terakhir yang
# pernah berhasil di-scrape pada 2026-11-12, Kabupaten Semarang).
FALLBACK = {
    "kedelai_impor": 11500,
    "tepung_terigu": 12333,
    "telur_ayam_ras": 24833,
    "tahu_putih": 7000,
    "tempe_bungkus": 7500,
    "minyak_goreng_curah": 17000,
    "beras_c4_medium": 12500,
}

_state = {"documents": {}, "fetched_at": None, "status": "belum", "error": None}


# --------------------------------------------------------------------------
# transport
# --------------------------------------------------------------------------
def _fetch_html(uid, range_key=DEFAULT_RANGE):
    """Unduh satu halaman detail lewat curl.exe (situs menolak httpx)."""
    url = DETAIL_URL.format(uid=uid, range=range_key)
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
        if "Riwayat Harga" not in body:
            raise RuntimeError("halaman tidak memuat tabel riwayat harga")
        return body
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


# --------------------------------------------------------------------------
# parsing
# --------------------------------------------------------------------------
def _text(fragment):
    return html.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", fragment))).strip()


def _num(cell):
    """'12.333' -> 12333.0 ; '' -> None."""
    cell = (cell or "").strip().replace("Rp", "").replace(".", "").replace(",", ".")
    if not re.fullmatch(r"-?\d+(\.\d+)?", cell or ""):
        return None
    return float(cell)


def _iso_date(cell):
    m = re.fullmatch(r"(\d{2})-(\d{2})-(\d{4})", (cell or "").strip())
    if not m:
        return None
    return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"


def parse_detail_page(text):
    """Kembalikan dict {meta.., points:[{date, price, bandarjo, projo}]}."""
    name = re.search(r'<th>Nama Barang</th>\s*<td>(.*?)</td>', text, re.S)
    unit = re.search(r'<th>Satuan</th>\s*<td>(.*?)</td>', text, re.S)
    declared = re.search(r'<th>Jumlah Data</th>\s*<td>\s*(\d+)\s*</td>', text, re.S)

    start = text.find("Riwayat Harga")
    if start < 0:
        raise ValueError("tidak ada tabel Riwayat Harga")
    tbody = re.search(r"<tbody>[\s\S]*?</tbody>", text[start:])
    if not tbody:
        raise ValueError("tabel riwayat kosong")

    points = []
    for row in re.findall(r"<tr>([\s\S]*?)</tr>", tbody.group(0)):
        cells = [_text(c) for c in re.findall(r"<td[^>]*>([\s\S]*?)</td>", row)]
        if len(cells) < 6:
            continue
        iso = _iso_date(cells[0])
        if not iso:
            continue
        # Tata letak: tanggal | bandarjo | projo | kemarin | hari ini |
        #            perubahan | persentase | status   (8 sel)
        # Bentuk ringkas: tanggal | kemarin | hari ini | ...   (6 sel)
        if len(cells) >= 8:
            bandarjo, projo = _num(cells[1]), _num(cells[2])
            price = _num(cells[4])
        else:
            bandarjo = projo = None
            price = _num(cells[2])
        if price is None:
            continue
        points.append({
            "date": iso,
            "price": price,
            "bandarjo": bandarjo,
            "projo": projo,
        })

    points.sort(key=lambda p: p["date"])
    return {
        "name": _text(name.group(1)) if name else None,
        "unit": _text(unit.group(1)) if unit else None,
        "declared_count": int(declared.group(1)) if declared else None,
        "points": points,
    }


# --------------------------------------------------------------------------
# cache / refresh
# --------------------------------------------------------------------------
def _refresh_all():
    result = {}
    for key, spec in COMMODITIES.items():
        doc = parse_detail_page(_fetch_html(spec["uid"]))
        result[key] = doc
    return result


def refresh(force=False):
    """Muat ulang semua komoditas bila cache kedaluwarsa."""
    now = time.time()
    if not force and _state["fetched_at"] and now - _state["fetched_at"] < CACHE_TTL_SECONDS:
        return _state
    _state["fetched_at"] = now
    try:
        docs = _refresh_all()
        if not any(d["points"] for d in docs.values()):
            raise RuntimeError("tidak ada titik harga")
        _state["documents"] = docs
        _state["status"] = "live"
        _state["error"] = None
    except Exception as exc:  # noqa: BLE001 - tetap layani fallback
        _state["status"] = "fallback" if not _state["documents"] else "live"
        _state["error"] = str(exc)[:200]
        _state["fetched_at"] = now - CACHE_TTL_SECONDS + 300  # coba lagi 5 mnt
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
        "source_url": BASE_URL,
        "currency": "IDR",
        "unit": "kg",
    }


# --------------------------------------------------------------------------
# query helpers
# --------------------------------------------------------------------------
def get_series():
    """Serial harian rupiah/kg per komoditas."""
    out = {}
    for key, spec in COMMODITIES.items():
        doc = _state["documents"].get(key)
        points = doc["points"] if doc else []
        if not points:
            out[key] = {
                "label": spec["label"],
                "unit": "kg",
                "points": [],
                "source": "fallback",
            }
            continue
        out[key] = {
            "label": spec["label"],
            "unit": "kg",
            "points": points,
            "source": "live",
        }
    return out


def summary():
    """Ringkasan perubahan harga + tarikan kurs per komoditas."""
    series = get_series()
    out = {"status": status(), "items": []}
    for key, spec in COMMODITIES.items():
        data = series[key]
        pts = data["points"]
        if pts:
            first, last = pts[0], pts[-1]
            price = last["price"]
            chg = price - first["price"]
            pct = chg / first["price"] * 100 if first["price"] else 0.0
            # perubahan terhadap titik sebelumnya
            prev = pts[-2]["price"] if len(pts) > 1 else first["price"]
            daily = price - prev
            daily_pct = daily / prev * 100 if prev else 0.0
            item = {
                "date": last["date"],
                "first_date": first["date"],
                "price": price,
                "first_price": first["price"],
                "change": round(chg, 2),
                "change_pct": round(pct, 2),
                "daily_change": round(daily, 2),
                "daily_pct": round(daily_pct, 2),
                "points": len(pts),
                "bandarjo": last.get("bandarjo"),
                "projo": last.get("projo"),
            }
        else:
            price = float(FALLBACK.get(key, 0))
            item = {
                "date": None,
                "first_date": None,
                "price": price,
                "first_price": price,
                "change": 0.0,
                "change_pct": 0.0,
                "daily_change": 0.0,
                "daily_pct": 0.0,
                "points": 0,
                "bandarjo": None,
                "projo": None,
            }
        item.update({
            "key": key,
            "label": spec["label"],
            "unit": "kg",
            "import_share": spec["import_share"],
            "note": spec["note"],
            "source": data["source"],
        })
        out["items"].append(item)
    out["items"].sort(key=lambda i: i["change_pct"], reverse=True)
    return out


def monthly_average():
    """Rata-rata harga per bulan -> dipakai untuk grafik berdampingan."""
    series = get_series()
    buckets = {}
    for key, data in series.items():
        for p in data["points"]:
            buckets.setdefault(p["date"][:7], {}).setdefault(key, []).append(p["price"])
    months = sorted(buckets)
    rows = []
    for m in months:
        row = {"month": m}
        for key in COMMODITIES:
            vals = buckets[m].get(key)
            row[key] = round(sum(vals) / len(vals), 0) if vals else None
        rows.append(row)
    return rows


def reset_cache():
    _state.update({"documents": {}, "fetched_at": None, "status": "belum", "error": None})


if __name__ == "__main__":
    import sys
    st = refresh(force=True)
    print(json.dumps(status(), indent=1, ensure_ascii=False).encode("ascii", "replace").decode())
    s = summary()
    for it in s["items"]:
        line = "{:<20} Rp{:>9,.0f}/kg  {:+.1f}%  ({} titik, {})".format(
            it["label"], it["price"], it["change_pct"], it["points"], it["source"])
        print(line.encode("ascii", "replace").decode())
