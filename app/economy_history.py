"""Data historis parameter makro untuk grafik perbandingan.

Sumber angka dibedakan tegas per seri:

- `source="live"`    : diambil langsung dari situs resmi / API pasar.
                       BI Rate dan kurs USD/IDR termasuk kategori ini
                       (app/bi_history.py untuk riwayat, app/bi_rate.py
                       dan app/kurs.py untuk nilai terakhir).
- `source="acuan"`   : angka rilis resmi yang belum punya API publik
                       (BPS, Disnaker). Disimpan manual dan wajib
                       ditandai sebagai acuan di antarmuka.
- `source="fallback"`: sumber gagal dibaca, nilai cadangan yang dipakai.

Panel grafik menampilkan label ini supaya pembaca tahu mana yang
terverifikasi otomatis dan mana yang masih catatan.
"""

from typing import Any, Dict, List, Optional

from app import bi_history

# Periode dalam format YYYY-MM
MONTHS = [
    "2026-01", "2026-02", "2026-03", "2026-04", "2026-05", "2026-06",
    "2026-07", "2026-08", "2026-09", "2026-10", "2026-11", "2026-12",
]

# Cadangan bila scraping gagal total (server tanpa internet), supaya grafik
# tidak kosong. Nilai tetap ditandai `fallback` agar tidak dikira terverifikasi.
BI_RATE_FALLBACK = [4.75, 4.75, 4.75, 4.75, 5.25, 5.75,
                    5.75, 5.75, 5.75, 5.75, 6.00, 6.00]
KURS_FALLBACK = [16832, 16825, 16924, 17159, 17577, 17924,
                 18014, 17833, 17749, 17996, 18221, 18409]

# Inflasi Jawa Tengah kumulatif tahunan (%) -- acuan BPS, tanpa API publik
INFLASI_SERIES = [0.42, 0.75, 1.08, 1.42, 1.60, 1.85, 2.02, 2.18, 2.28, 2.35, 2.39, 2.41]

# UMP Jawa Tengah (Rp/bulan) -- SK Gubernur, berlaku per tahun
UMP_SERIES = [2_325_000] * 12

# Cadangan devisa Indonesia (miliar USD) -- rilis BI bulanan, manual
DEVISA_SERIES = [
    151.0, 152.3, 153.1, 152.4, 150.8, 151.2,
    150.4, 149.8, 149.5, 149.3, 149.2, 149.2,
]

SOURCE_LABELS = {
    "live": "Terverifikasi otomatis (sumber resmi)",
    "acuan": "Angka acuan (rilis resmi, input manual)",
    "fallback": "Cadangan (sumber belum terbaca)",
}

# Bobot pengaruh tiap parameter terhadap beban bulanan warga (jumlah = 1.0)
IMPACT_WEIGHTS = {
    "bi_rate": 0.28,
    "inflasi_jateng": 0.22,
    "kurs_usd": 0.35,
    "cadangan_devisa": 0.15,
}


def _fill_gaps(series: List[Optional[float]], fallback: List[float]) -> List[float]:
    """Ganti slot None dengan nilai cadangan agar grafik tidak bolong."""
    return [
        round(float(v), 2) if v is not None else float(fallback[i])
        for i, v in enumerate(series)
    ]


def _coverage(series: List[Optional[float]]) -> int:
    return sum(1 for v in series if v is not None)


def build_series(force_refresh: bool = False) -> Dict[str, Any]:
    """
    Susun seluruh seri bulanan 2026.

    BI Rate memakai nilai yang berlaku di akhir bulan (step function).
    Kurs memakai rata-rata kurs harian JISDOR dalam bulan itu.
    """
    status = bi_history.refresh(force=force_refresh)
    bi_events = bi_history.get_bi_rate_history()
    jisdor_daily = bi_history.get_jisdor_history()

    bi_raw: List[Optional[float]] = (
        bi_history.monthly_rate_from_events(bi_events, MONTHS) if bi_events
        else [None] * len(MONTHS)
    )
    kurs_raw: List[Optional[float]] = (
        bi_history.monthly_from_daily(jisdor_daily, MONTHS, "avg") if jisdor_daily
        else [None] * len(MONTHS)
    )

    bi_monthly = _fill_gaps(bi_raw, BI_RATE_FALLBACK)
    kurs_monthly = _fill_gaps(kurs_raw, KURS_FALLBACK)

    bi_covered = _coverage(bi_raw)
    kurs_covered = _coverage(kurs_raw)
    threshold = len(MONTHS) // 2

    meta = {
        "bi_rate": {
            "source": "live" if bi_covered >= threshold else "fallback",
            "points": status["bi_rate"]["points"],
            "first": status["bi_rate"]["first"],
            "last": status["bi_rate"]["last"],
            "detail": status["bi_rate"]["source"],
            "method": "Nilai yang berlaku pada akhir bulan",
            "covered_months": bi_covered,
        },
        "kurs_usd": {
            "source": "live" if kurs_covered >= threshold else "fallback",
            "points": status["jisdor"]["points"],
            "first": status["jisdor"]["first"],
            "last": status["jisdor"]["last"],
            "detail": status["jisdor"]["source"],
            "method": "Rata-rata kurs harian JISDOR dalam bulan",
            "covered_months": kurs_covered,
        },
        "inflasi_jateng": {
            "source": "acuan",
            "detail": "BPS Provinsi Jawa Tengah",
            "method": "Kumulatif tahunan",
        },
        "cadangan_devisa": {
            "source": "acuan",
            "detail": "Bank Indonesia - rilis bulanan",
            "method": "Posisi akhir bulan",
        },
        "mode": status["mode"],
        "stale": status["stale"],
        "fetched_at": status["fetched_at"],
    }
    for entry in meta.values():
        if isinstance(entry, dict) and "source" in entry:
            entry["source_label"] = SOURCE_LABELS[entry["source"]]

    return {
        "bi_rate": bi_monthly,
        "kurs_usd": kurs_monthly,
        "params": _build_params(bi_monthly, kurs_monthly, meta),
        "meta": meta,
    }


def _build_params(
    bi_monthly: List[float],
    kurs_monthly: List[float],
    meta: Dict[str, Any],
) -> List[Dict[str, Any]]:
    """
    Parameter yang bisa dibandingkan dalam satu grafik.

    `axis` memisahkan skala (persen vs rupiah vs miliar USD) agar seri
    yang nilainya jauh berbeda tidak saling menenggelamkan.
    `direction` = arah yang memberatkan warga.
    """
    def entry(
        key: str, label: str, unit: str, series: List[float], axis: str,
        direction: str, note: str, measure: Optional[str] = None,
    ) -> Dict[str, Any]:
        item: Dict[str, Any] = {
            "key": key,
            "label": label,
            "unit": unit,
            "series": series,
            "axis": axis,
            "direction": direction,
            "impact_weight": IMPACT_WEIGHTS[key],
            "source": meta[key]["source"],
            "source_label": meta[key]["source_label"],
            "note": note,
        }
        if measure:
            item["measure"] = measure
        return item

    return [
        entry("bi_rate", "BI Rate", "%", bi_monthly, "persen", "up",
              "Bunga acuan naik menaikkan cicilan & menekan konsumsi."),
        entry("inflasi_jateng", "Inflasi Jateng (kumulatif)", "%",
              list(INFLASI_SERIES), "persen", "up",
              "Kenaikan harga barang & jasa yang dibayar warga tiap bulan.",
              measure="pp"),
        entry("kurs_usd", "Kurs USD / IDR", "Rp", kurs_monthly, "rupiah", "up",
              "Pelemahan rupiah langsung menaikkan harga barang impor."),
        entry("cadangan_devisa", "Cadangan Devisa", "miliar USD",
              list(DEVISA_SERIES), "devisa", "down",
              "Cadangan menipis melemahkan kemampuan menahan gejolak kurs."),
    ]


def compare_params(force_refresh: bool = False) -> List[Dict[str, Any]]:
    """Parameter perbandingan tanpa perlu menyentuh seri mentah."""
    return build_series(force_refresh=force_refresh)["params"]
