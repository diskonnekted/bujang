"""
Indikator anomali harga pangan strategis -- Badan Pangan Nasional.

Sumber: data.badanpangan.go.id, dataset publikasi
"Indikator Anomali Harga Pangan Strategis". File CSV-nya dapat diunduh
langsung tanpa API key (rute /download/document/dataset/<id>/<token>.csv/csv),
jadi angkanya bisa diperbarui ulang.

Yang diambil: QIPA / AIPA / IFPA untuk Tepung Terigu Curah dan Kedelai Biji
Kering. Ketiganya INDEKS RELATIF terhadap harga acuan -- bukan harga rupiah.
- QIPA : Quarter-over-quarter Price Anomaly (perubahan antar triwulan)
- AIPA : Annual ... (antar tahun)
- IFPA : Index of Food Price Anomaly (gabungan)

Nilai positif = harga lebih tinggi dari pola normalnya. Label "Warning"
bila melewati ambang, "Alert" bila lebih jauh lagi.

Kurs memperberat keduanya: terigu 100% dari gandum impor, kedelai ~90%
impor, sehingga pelemahan rupiah menaikkan biaya bahan baku tahu-tempe.
"""

import csv
import io
import shutil
import subprocess
import threading
import time
from typing import Any, Dict, List, Optional

UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)

DATASET_URL = (
    "https://data.badanpangan.go.id/datasetpublications/"
    "lxy/indikator-anomali-harga-pangan-strategis-oktober-2026"
)
CSV_URL = (
    "https://data.badanpangan.go.id/download/document/dataset/"
    "505/1794466431.csv/csv"
)

CACHE_TTL_SECONDS = 24 * 3600
CURL_TIMEOUT = 45

# Komoditas yang dipantau Badan Pangan Nasional (13 pangan strategis).
# ``import_share`` = perkiraan porsi harga yang terseret kurs USD:
# 1.0 berarti seluruh harga mengikuti harga dunia, ~0 berarti murni
# domestik (panen lokal, distribusi, cuaca).
TARGETS = {
    "tepung_terigu": ("Tepung Terigu Curah", 1.00),
    "kedelai": ("Kedelai Biji Kering", 0.90),
    "bawang_putih": ("Bawang Putih", 0.95),
    "gula_pasir": ("Gula Pasir Lokal/Curah", 0.40),
    "minyak_goreng": ("Minyak Goreng Kemasan", 0.20),
    "telur_ayam": ("Telur Ayam Ras", 0.35),
    "daging_ayam": ("Daging Ayam Ras", 0.30),
    "beras_premium": ("Beras Premium", 0.15),
    "beras_medium": ("Beras Medium", 0.10),
    "daging_sapi": ("Daging Sapi Murni", 0.25),
    "cabai_merah": ("Cabai Merah Keriting", 0.02),
    "cabai_rawit": ("Cabai Rawit Merah", 0.02),
    "bawang_merah": ("Bawang Merah", 0.03),
}

# Nama tampilan ringkas untuk label kartu.
SHORT_LABELS = {
    "tepung_terigu": "Terigu Curah",
    "kedelai": "Kedelai Biji",
    "bawang_putih": "Bawang Putih",
    "gula_pasir": "Gula Pasir",
    "minyak_goreng": "Minyak Goreng",
    "telur_ayam": "Telur Ayam",
    "daging_ayam": "Daging Ayam",
    "beras_premium": "Beras Premium",
    "beras_medium": "Beras Medium",
    "daging_sapi": "Daging Sapi",
    "cabai_merah": "Cabai Merah",
    "cabai_rawit": "Cabai Rawit",
    "bawang_merah": "Bawang Merah",
}

GROUP_LABELS = {
    "impor": "Sangat terpapar dolar",
    "campuran": "Terpapar sebagian",
    "domestik": "Murni domestik",
}

MONTH_ORDER = [
    "Januari", "Februari", "Maret", "April", "Mei", "Juni",
    "Juli", "Agustus", "September", "Oktober", "November", "Desember",
]

_lock = threading.Lock()
_cache: Dict[str, Any] = {"rows": [], "fetched_at": 0.0, "live_once": False}


def _curl_get(url: str) -> Optional[str]:
    exe = shutil.which("curl")
    if not exe:
        return None
    try:
        proc = subprocess.run(
            [exe, "-s", "-L", "--max-time", str(CURL_TIMEOUT), "-A", UA, url],
            capture_output=True,
            timeout=CURL_TIMEOUT + 20,
        )
        if proc.returncode != 0 or not proc.stdout:
            return None
        return proc.stdout.decode("utf-8-sig", errors="replace")
    except Exception:
        return None


def _to_float(value: str) -> Optional[float]:
    try:
        return float(str(value).strip())
    except (TypeError, ValueError):
        return None


def parse_anomaly_csv(raw: str) -> List[Dict[str, Any]]:
    """Ambil baris QIPA/AIPA/IFPA untuk komoditas yang diincar."""
    if not raw or "Komoditas" not in raw:
        return []

    wanted = {name.lower(): k for k, (name, _share) in TARGETS.items()}
    out: List[Dict[str, Any]] = []

    for row in csv.DictReader(io.StringIO(raw)):
        key = (row.get("Komoditas") or "").strip().lower()
        if key not in wanted:
            continue

        month = (row.get("Bulan") or "").strip()
        try:
            year = int((row.get("Tahun") or "").strip())
        except ValueError:
            continue
        if month not in MONTH_ORDER:
            continue

        out.append({
            "key": wanted[key],
            "label": SHORT_LABELS.get(wanted[key], TARGETS[wanted[key]][0]),
            "full_label": TARGETS[wanted[key]][0],
            "import_share": TARGETS[wanted[key]][1],
            "year": year,
            "month": month,
            "month_num": MONTH_ORDER.index(month) + 1,
            "period": f"{year}-{MONTH_ORDER.index(month) + 1:02d}",
            "qipa": _to_float(row.get("QIPA")),
            "aipa": _to_float(row.get("AIPA")),
            "ifpa": _to_float(row.get("IFPA")),
            "status": (row.get("Status") or "").strip(),
        })

    out.sort(key=lambda r: (r["key"], r["year"], r["month_num"]))
    return out


def refresh(force: bool = False) -> Dict[str, Any]:
    now = time.time()
    with _lock:
        fresh = (now - _cache["fetched_at"]) < CACHE_TTL_SECONDS
        if not force and _cache["live_once"] and fresh:
            return status()

        raw = _curl_get(CSV_URL)
        rows = parse_anomaly_csv(raw) if raw else []
        if rows:
            _cache["rows"] = rows
            _cache["fetched_at"] = now
            _cache["live_once"] = True

        return status()


def status() -> Dict[str, Any]:
    rows = _cache["rows"]
    fresh = (time.time() - _cache["fetched_at"]) < CACHE_TTL_SECONDS
    if fresh:
        mode = "live"
    elif rows:
        mode = "cache"
    else:
        mode = "fallback"

    return {
        "mode": mode,
        "stale": not fresh,
        "fetched_at": int(_cache["fetched_at"]),
        "points": len(rows),
        "source": "Badan Pangan Nasional - Indikator Anomali Harga Pangan Strategis",
        "measure": "indeks relatif terhadap harga acuan, bukan rupiah",
    }


def get_series(force: bool = False) -> List[Dict[str, Any]]:
    refresh(force=force)
    return list(_cache["rows"])


def summary(force: bool = False) -> List[Dict[str, Any]]:
    """
    Ringkasan per komoditas: nilai terakhir, puncak, dan rentang.

    `latest_ifpa` dipakai sebagai ukuran tekanan; `peak_period` menandai
    bulan dengan anomali tertinggi sepanjang tahun berjalan.
    """
    rows = get_series(force=force)
    out: List[Dict[str, Any]] = []

    for key, (full_label, share) in TARGETS.items():
        label = SHORT_LABELS.get(key, full_label)
        if share >= 0.8:
            group = "impor"
        elif share >= 0.2:
            group = "campuran"
        else:
            group = "domestik"

        sub = [r for r in rows if r["key"] == key and r["ifpa"] is not None]
        if not sub:
            out.append({
                "key": key, "label": label, "full_label": full_label,
                "import_share": share, "group": group,
                "available": False,
                "latest": None, "latest_period": None,
                "peak_ifpa": None, "peak_period": None,
                "min_ifpa": None, "max_ifpa": None, "points": 0,
                "status": None, "source": "Badan Pangan Nasional (belum terbaca)",
            })
            continue

        latest = sub[-1]
        peak = max(sub, key=lambda r: r["ifpa"])
        vals = [r["ifpa"] for r in sub]
        first = sub[0]

        out.append({
            "key": key,
            "label": label,
            "full_label": full_label,
            "import_share": share,
            "group": group,
            "available": True,
            "first_ifpa": round(first["ifpa"], 4),
            "first_period": first["period"],
            "change_ifpa": round(latest["ifpa"] - first["ifpa"], 4),
            "latest_ifpa": round(latest["ifpa"], 4),
            "latest_qipa": round(latest["qipa"], 4) if latest["qipa"] is not None else None,
            "latest_aipa": round(latest["aipa"], 4) if latest["aipa"] is not None else None,
            "latest_period": latest["period"],
            "peak_ifpa": round(peak["ifpa"], 4),
            "peak_period": peak["period"],
            "min_ifpa": round(min(vals), 4),
            "max_ifpa": round(max(vals), 4),
            "points": len(sub),
            "status": latest["status"],
            "series": [
                {"period": r["period"], "ifpa": round(r["ifpa"], 4),
                 "qipa": round(r["qipa"], 4) if r["qipa"] is not None else None,
                 "aipa": round(r["aipa"], 4) if r["aipa"] is not None else None,
                 "status": r["status"]}
                for r in sub
            ],
            "source": "Badan Pangan Nasional - Indikator Anomali Harga Pangan Strategis",
            "source_url": DATASET_URL,
        })

    return out
