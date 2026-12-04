from fastapi import APIRouter, Query
from typing import Any, Dict, List, Optional

from app.economy_data import (
    MACRO_INDICATORS,
    IMPORTED_COMMODITIES,
    MINIMUM_MONTHLY_BASELINE,
    SCENARIOS,
    USD_SCENARIO_POINTS,
    POVERTY_LINE_JATENG,
    UMP_REFERENCE,
)
from app.exchange_rate import BASE_USD, get_live_usd_idr
from app.bi_rate import get_bi_rate
from app.economy_history import MONTHS, compare_params, build_series
from app import bapanas
from app import semarang_prices as semarang
from app import commodity_benchmark as benchmark

router = APIRouter(prefix="/api/economy", tags=["Economy (Analisa Ekonomi Penduduk Jawa Tengah)"])


def _kurs_delta(current_kurs: float) -> float:
    """Perubahan relatif kurs terhadap acuan dasar."""
    return current_kurs / BASE_USD - 1.0


def _resolve_kurs(explicit: Optional[float]) -> float:
    """Pakai kurs dari query jika ada, selain itu ambil kurs live (dengan cache)."""
    if explicit is not None:
        return explicit
    return get_live_usd_idr()["kurs"]


@router.get("/kurs")
def get_kurs(force_refresh: bool = Query(False, description="Paksa ambil ulang dari sumber, abaikan cache")):
    """Kurs USD/IDR live terkini beserta sumber & status keshahihan datanya."""
    return get_live_usd_idr(force_refresh=force_refresh)


@router.get("/bi-rate")
def get_bi_rate_endpoint(force_refresh: bool = Query(False, description="Paksa ambil ulang dari bi.go.id")):
    """Suku bunga acuan BI Rate terkini, langsung dari situs resmi Bank Indonesia."""
    return get_bi_rate(force_refresh=force_refresh)


def _macro_snapshot() -> Dict[str, Any]:
    return {item["key"]: item for item in MACRO_INDICATORS}


@router.get("/macro")
def get_macro():
    """Indikator moneter & makro Indonesia / Jawa Tengah.

    Kurs USD/IDR dan BI Rate diambil live; indikator lain masih data acuan statis.
    """
    live = get_live_usd_idr()
    bi = get_bi_rate()

    indicators = []
    for item in MACRO_INDICATORS:
        if item["key"] == "kurs_usd":
            ind = dict(item)
            ind["value"] = live["kurs"]
            ind["delta_pct"] = live["change_pct"]
            ind["period"] = live["as_of"] or "kurs live"
            ind["source"] = f"{live['source']} (live)"
            ind["trend"] = "naik" if live["change_pct"] > 0 else ("turun" if live["change_pct"] < 0 else "stabil")
            ind["note"] = (
                "Kurs diperbarui otomatis dari sumber pasar, dibandingkan acuan "
                f"Rp {BASE_USD:,.0f}.".replace(",", ".")
            )
            ind["live"] = not live["stale"]
            indicators.append(ind)
        elif item["key"] == "bi_rate":
            ind = dict(item)
            ind["value"] = bi["value"]
            ind["delta_pct"] = round(bi["change_bps"] / 100, 2)
            ind["period"] = bi["period"]
            ind["source"] = "Bank Indonesia (live)"
            ind["trend"] = bi["trend"]
            arah = "naik" if bi["change_bps"] > 0 else ("turun" if bi["change_bps"] < 0 else "tetap")
            ind["note"] = (
                f"Rapat Dewan Gubernur {arah} {abs(bi['change_bps'])} bps "
                f"dari {bi['previous']:.2f}% → {bi['value']:.2f}%."
            )
            ind["live"] = not bi["stale"]
            indicators.append(ind)
        else:
            ind = dict(item)
            ind["live"] = False
            ind["status"] = "acuan"
            indicators.append(ind)

    verified = [i["key"] for i in indicators if i.get("live")]
    reference = [i["key"] for i in indicators if not i.get("live")]

    return {
        "indicators": indicators,
        "kurs_live": live,
        "bi_rate_live": bi,
        "poverty_line_jateng": POVERTY_LINE_JATENG,
        "ump_reference": UMP_REFERENCE,
        "verified_keys": verified,
        "reference_keys": reference,
        "disclaimer": (
            "Terverifikasi live: "
            + ", ".join(verified)
            + ". Sisanya angka acuan (BPS / Disnaker) yang tidak punya API publik, "
            "diperbarui manual setiap rilis baru."
        ),
    }


def _overlay_live(series: List[float], param_key: str, live_val: Optional[float]) -> List[float]:
    """Timpakan nilai live ke titik terakhir seri bulanan."""
    if live_val is None:
        return list(series)
    out = list(series)
    out[-1] = round(float(live_val), 2)
    return out


@router.get("/trend-compare")
def get_trend_compare(force_refresh: bool = Query(False)):
    """Satu grafik berisi semua parameter makro + grafik dampaknya ke warga Jateng.

    Tiap parameter dinyatakan sebagai persen perubahan sejak Januari 2026
    (titik awal = 0%), supaya skala persen dan rupiah bisa dibandingkan dalam
    satu bidang. BI Rate dan kurs berasal dari tabel historis Bank Indonesia;
    titik terakhir ditimpa nilai live paling baru.
    """
    live_kurs = get_live_usd_idr(force_refresh=force_refresh)
    live_bi = get_bi_rate(force_refresh=force_refresh)

    live_map = {
        "kurs_usd": live_kurs.get("kurs"),
        "bi_rate": live_bi.get("value"),
    }

    hist = build_series(force_refresh=force_refresh)
    kurs_series = hist["kurs_usd"]

    params: List[Dict[str, Any]] = []
    for p in hist["params"]:
        series = _overlay_live(p["series"], p["key"], live_map.get(p["key"]))
        base = series[0] if series[0] else 1.0
        first, last = series[0], series[-1]

        # Inflasi adalah akumulasi, bukan besaran bergerak: perubahannya diukur
        # dalam poin persentase.
        if p.get("measure") == "pp":
            change_pct = last - first
        else:
            change_pct = (last / first - 1.0) * 100 if first else 0.0

        # Sumbu grafik: perubahan sejak Januari 2026 untuk SEMUA parameter.
        #
        # Sebelumnya BI Rate dinormalisasi rasio ke indeks 100, sehingga kenaikan
        # 4,75% -> 6,00% tampil sebagai "indeks 126,3" dan melampaui kurs yang
        # cuma 109,5. Padahal kartu legenda menulis "+26,3%" -- itulah sebabnya
        # garisnya tidak cocok dengan angka di kartu. Inflasi pun sebelumnya
        # berada di satuan pp sementara yang lain di indeks 100-an, jadi
        # garisnya menempel di dasar grafik.
        if p.get("measure") == "pp":
            # Inflasi kumulatif: 0,42% -> 2,41% artinya +1,99 pp. Kalau dihitung
            # relatif, hasilnya "+474%" dan menyesatkan (bukan berarti harga
            # naik 474%). Satuan pp inilah yang dicetak di kartu legenda.
            index = [round(v - first, 2) for v in series]
        else:
            index = [round((v / base - 1.0) * 100, 2) if base else 0.0 for v in series]

        # Parameter yang merugikan justru ketika TURUN (cadangan devisa).
        # Ukur seberapa jauh turun dari puncaknya, bukan dari titik awal.
        if p["direction"] == "down":
            peak = max(series)
            burdensome = (peak - last) / peak * 100 if peak else 0.0
        else:
            burdensome = change_pct

        params.append({
            "key": p["key"],
            "label": p["label"],
            "unit": p["unit"],
            "axis": p["axis"],
            "measure": p.get("measure", "pct"),
            "series": series,
            "index": index,
            "first": first,
            "peak": round(max(series), 2),
            "last": round(last, 2),
            "change_abs": round(last - first, 2),
            "change_pct": round(change_pct, 2),
            "burden_pct": round(burdensome, 2),
            "direction": p["direction"],
            "impact_weight": p["impact_weight"],
            "note": p["note"],
            "source": p["source"],
            "source_label": p["source_label"],
            "live": p["key"] in live_map and live_map.get(p["key"]) is not None,
        })

    # ---- skor tekanan gabungan: rata-rata tertimbang perubahan yang memberatkan
    total_weight = sum(p["impact_weight"] for p in params) or 1.0
    pressure = sum(p["burden_pct"] * p["impact_weight"] for p in params) / total_weight

    # ---- dampak rupiah: konversi skor tekanan ke beban biaya bulanan
    sim_now = _compute_minimum(live_kurs["kurs"], "normal", 1)
    sim_jan = _compute_minimum(kurs_series[0], "normal", 1)
    exposed = sum(
        pos["amount"] * pos["import_share"] for pos in MINIMUM_MONTHLY_BASELINE
    )
    kurs_delta = live_kurs["kurs"] / kurs_series[0] - 1.0

    # Dampak per parameter terhadap beban bulanan, dibagi menurut bobotnya
    impact_rows = []
    for p in params:
        share = p["impact_weight"] / total_weight
        rupiah = round(exposed * kurs_delta * share)
        impact_rows.append({
            "key": p["key"],
            "label": p["label"],
            "change_pct": p["change_pct"],
            "burden_pct": p["burden_pct"],
            "weight_pct": round(share * 100, 1),
            "rupiah_per_bulan": rupiah,
            "readable": p["unit"] == "%",
        })
    impact_rows.sort(key=lambda r: r["rupiah_per_bulan"], reverse=True)

    # Kurva akumulasi dampak: beban bulanan berjalan sepanjang tahun
    impact_curve = []
    prev_kurs = kurs_series[0]
    running = 0
    for i, m in enumerate(MONTHS):
        k = live_kurs["kurs"] if i == len(MONTHS) - 1 else kurs_series[i]
        step = exposed * (k / prev_kurs - 1.0)
        running += step
        prev_kurs = k
        impact_curve.append({
            "month": m,
            "extra_monthly": round(step),
            "extra_cumulative": round(running),
            "bi_rate": params[0]["series"][i],
        })

    return {
        "months": MONTHS,
        "params": params,
        "pressure_score": round(pressure, 2),
        "pressure_label": (
            "sangat menekan" if pressure >= 12
            else "menekan" if pressure >= 6
            else "waspada" if pressure >= 2
            else "relatif stabil"
        ),
        "impact": {
            "kurs_base": kurs_series[0],
            "kurs_now": live_kurs["kurs"],
            "kurs_change_pct": round(kurs_delta * 100, 2),
            "monthly_before": sim_jan["total"],
            "monthly_now": sim_now["total"],
            "monthly_extra": sim_now["total"] - sim_jan["total"],
            "yearly_extra": (sim_now["total"] - sim_jan["total"]) * 12,
            "exposed_basis": round(exposed),
            "rows": impact_rows,
            "curve": impact_curve,
        },
        "live_sources": {
            "kurs_usd": {"mode": live_kurs.get("mode"), "as_of": live_kurs.get("as_of")},
            "bi_rate": {"mode": live_bi.get("mode"), "period": live_bi.get("period")},
        },
        "history": {
            "mode": hist["meta"]["mode"],
            "stale": hist["meta"]["stale"],
            "fetched_at": hist["meta"]["fetched_at"],
            "bi_rate": hist["meta"]["bi_rate"],
            "kurs_usd": hist["meta"]["kurs_usd"],
        },
        "method": (
            "Indeks 100 = Januari 2026 (inflasi disajikan sebagai delta poin "
            "persentase karena sifatnya akumulatif). Skor tekanan = rata-rata "
            "perubahan tertimbang bobot paparan. Dampak rupiah = porsi biaya "
            "bulanan yang terpapar kurs dikali perubahan kurs, dibagi menurut "
            "bobot tiap parameter."
        ),
    }


@router.get("/imported-goods")
def get_imported_goods(kurs: Optional[float] = Query(None, ge=10000, le=30000)):
    """Katalog komoditas belanja yang bergantung pada dolar beserta porsi impornya."""
    kurs = _resolve_kurs(kurs)
    delta = _kurs_delta(kurs)
    items: List[Dict[str, Any]] = []

    for c in IMPORTED_COMMODITIES:
        exposure = delta * c["import_share"]
        items.append({
            **c,
            "cost_pull_pct": round(exposure * 100, 2),
            "direction": "naik" if exposure > 0 else ("turun" if exposure < 0 else "stabil"),
            "kurs_applied": kurs,
        })

    items.sort(key=lambda x: x["cost_pull_pct"], reverse=True)
    return {
        "kurs": kurs,
        "kurs_delta_pct": round(delta * 100, 2),
        "items": items,
        "count": len(items),
        "method": "Dampak harga = perubahan kurs x porsi impor komoditas.",
    }


@router.get("/food-anomaly")
def get_food_anomaly(force_refresh: bool = Query(False)):
    """Indeks anomali harga 13 pangan strategis dari Badan Pangan Nasional.

    Setiap komoditas dipetakan ke ``import_share`` (porsi harga yang terseret
    kurs USD), lalu dikelompokkan: sangat terpapar dolar, terpapar sebagian,
    atau murni domestik — supaya kenaikan karena kurs bisa dibedakan dari
    kenaikan karena panen, cuaca, atau distribusi.
    """
    kurs = _resolve_kurs(None)
    delta = _kurs_delta(kurs)
    bapanas.refresh(force=force_refresh)
    items = bapanas.summary()

    for item in items:
        s = item["import_share"]
        # Tarikan biaya bahan baku dari pergerakan kurs (bukan dari indeks Bapanas)
        item["kurs_pull_pct"] = round(delta * s * 100, 2)
        if item.get("change_ifpa") is not None:
            item["residual_ifpa"] = round(item["change_ifpa"] - item["kurs_pull_pct"] / 100, 4)

    items.sort(key=lambda i: (i["import_share"], i.get("change_ifpa") or 0), reverse=True)

    groups = {"impor": [], "campuran": [], "domestik": []}
    for item in items:
        groups.setdefault(item["group"], []).append(item["key"])

    naik = [i for i in items if i.get("change_ifpa") is not None and i["change_ifpa"] > 0]
    turun = [i for i in items if i.get("change_ifpa") is not None and i["change_ifpa"] < 0]

    return {
        "kurs": kurs,
        "kurs_delta_pct": round(delta * 100, 2),
        "items": items,
        "groups": groups,
        "group_labels": bapanas.GROUP_LABELS,
        "count": len(items),
        "rising": len(naik),
        "falling": len(turun),
        "status": bapanas.status(),
        "method": (
            "IFPA/QIPA/AIPA adalah INDEKS RELATIF terhadap harga acuan dari "
            "Badan Pangan Nasional, bukan harga rupiah. Nilai positif berarti "
            "harga lebih tinggi dari pola normalnya. Tarikan kurs dihitung "
            "terpisah: perubahan kurs x porsi impor. Selisih (residual) "
            "menunjukkan kenaikan yang TIDAK disebabkan kurs — panen, cuaca, "
            "atau distribusi."
        ),
        "source_url": bapanas.DATASET_URL,
    }


@router.get("/market-prices")
def get_market_prices(force_refresh: bool = Query(False)):
    """Harga pangan harian dalam RUPIAH per kg dari Kab. Semarang.

    Ini melengkapi /food-anomaly: Bapanas memberi indeks relatif, sedangkan
    sumber ini memberi harga nominal yang benar-benar dibayar warga di pasar
    Bandarjo & Projo.
    """
    kurs = _resolve_kurs(None)
    delta = _kurs_delta(kurs)
    semarang.refresh(force=force_refresh)
    data = semarang.summary()

    for item in data["items"]:
        # Tarikan kurs yang "seharusnya" masuk ke harga komoditas ini
        item["kurs_pull_pct"] = round(delta * item["import_share"] * 100, 2)
        # Selisih kenaikan riil vs tarikan kurs
        item["gap_pct"] = round(item["change_pct"] - item["kurs_pull_pct"], 2)

    return {
        "kurs": kurs,
        "kurs_delta_pct": round(delta * 100, 2),
        **data,
        "method": (
            "Harga rupiah/kg diambil dari tabel 'Riwayat Harga' tiap halaman "
            "komoditas: kolom Hari Ini (rata-rata pasar Bandarjo & Projo). "
            "change_pct dihitung dari titik pertama ke titik terakhir pada "
            "rentang data yang tersedia."
        ),
    }


@router.get("/commodity-benchmark")
def get_commodity_benchmark(force_refresh: bool = Query(False)):
    """Benchmark global: kedelai CBOT & telur DCE (Trading Economics)."""
    benchmark.refresh(force=force_refresh)
    return benchmark.summary()


@router.get("/market-prices/series")
def get_market_price_series(force_refresh: bool = Query(False)):
    """Rata-rata harga bulanan (rupiah/kg) untuk grafik berdampingan."""
    semarang.refresh(force=force_refresh)
    return {
        "monthly": semarang.monthly_average(),
        "series": semarang.get_series(),
        "status": semarang.status(),
    }


@router.get("/exchange-impact")
def get_exchange_impact(
    kurs_now: Optional[float] = Query(None, ge=10000, le=30000),
    kurs_prev: Optional[float] = Query(None, ge=10000, le=30000),
):
    """Simulasi pengaruh pelemahan/penguatan dolar terhadap biaya belanja bulanan.

    kurs_now  — default: kurs live terkini.
    kurs_prev — default: Rp 16.000 (kurs sebelum guncangan), sehingga selalu
                ada selisih yang bisa dianalisa.
    """
    if kurs_now is None:
        kurs_now = get_live_usd_idr()["kurs"]
    if kurs_prev is None:
        kurs_prev = 16000.0
    delta = kurs_now / kurs_prev - 1.0
    rows = []
    total_basis = 0.0
    total_new = 0.0

    for pos in MINIMUM_MONTHLY_BASELINE:
        exposed = pos["amount"] * pos["import_share"]
        new_amount = pos["amount"] + exposed * delta
        rows.append({
            "label": pos["label"],
            "before": round(pos["amount"]),
            "after": round(new_amount),
            "diff": round(new_amount - pos["amount"]),
            "exposure_share": pos["import_share"],
        })
        total_basis += pos["amount"]
        total_new += new_amount

    monthly_extra = round(total_new - total_basis)
    return {
        "kurs_prev": kurs_prev,
        "kurs_now": kurs_now,
        "kurs_change_pct": round(delta * 100, 2),
        "total_before": round(total_basis),
        "total_after": round(total_new),
        "monthly_extra": monthly_extra,
        "yearly_extra": monthly_extra * 12,
        "breakdown": rows,
    }


def _compute_minimum(monthly_kurs: float, scenario: str, household: int) -> Dict[str, Any]:
    sc = SCENARIOS.get(scenario, SCENARIOS["normal"])
    delta = _kurs_delta(monthly_kurs)
    positions = []
    total = 0.0

    for pos in MINIMUM_MONTHLY_BASELINE:
        base = pos["amount"] * sc["multiplier"] * household
        exposed = base * pos["import_share"] * delta
        amount = base + exposed
        positions.append({
            "key": pos["key"],
            "label": pos["label"],
            "base": round(base),
            "kurs_effect": round(exposed),
            "amount": round(amount),
            "share_pct": 0.0,  # diisi setelah total diketahui
            "essential": pos["ess"],
        })
        total += amount

    for p in positions:
        p["share_pct"] = round(p["amount"] / total * 100, 1) if total else 0.0

    return {
        "scenario": scenario,
        "scenario_label": sc["label"],
        "household": household,
        "kurs": monthly_kurs,
        "total": round(total),
        "positions": positions,
    }


@router.get("/simulation")
def get_simulation(
    kurs: Optional[float] = Query(None, ge=10000, le=30000),
    scenario: str = Query("normal"),
    household: int = Query(1, ge=1, le=8),
):
    """Simulasi biaya bulanan minimal penduduk Jateng, peka terhadap kurs & skenario."""
    kurs = _resolve_kurs(kurs)
    main = _compute_minimum(kurs, scenario, household)
    per_capita = round(main["total"] / household)

    comparisons = {
        "ump_jateng": UMP_REFERENCE,
        "poverty_line": POVERTY_LINE_JATENG,
        "vs_ump_pct": round(main["total"] / UMP_REFERENCE * 100, 1),
        "vs_poverty_pct": round(per_capita / POVERTY_LINE_JATENG * 100, 1),
        "surplus_vs_ump": UMP_REFERENCE - main["total"],
        "below_ump": main["total"] < UMP_REFERENCE,
    }

    return {**main, "per_capita": per_capita, "comparisons": comparisons}


@router.get("/simulation-curve")
def get_simulation_curve(
    scenario: str = Query("normal"),
    household: int = Query(1, ge=1, le=8),
):
    """Kurva biaya bulanan sebagai fungsi kurs — untuk grafik simulasi."""
    points = []
    for k in USD_SCENARIO_POINTS:
        res = _compute_minimum(k, scenario, household)
        points.append({"kurs": k, "total": res["total"]})

    return {
        "scenario": scenario,
        "scenario_label": SCENARIOS.get(scenario, SCENARIOS["normal"])["label"],
        "household": household,
        "points": points,
    }


@router.get("/scenario-detail")
def get_scenario_detail(
    kurs: Optional[float] = Query(None, ge=10000, le=30000),
    household: int = Query(1, ge=1, le=8),
):
    """Rincian pos belanja minimal untuk SEMUA skenario sekaligus.

    Dipakai dropdown skenario supaya warga bisa melihat apa saja yang
    dibeli di tiap skenario, bukan cuma angka totalnya.
    """
    kurs = _resolve_kurs(kurs)
    order = ["hemat", "normal", "pesimis"]
    keys = order + [k for k in SCENARIOS if k not in order]

    scenarios = []
    for key in keys:
        res = _compute_minimum(kurs, key, household)
        meta = SCENARIOS.get(key, SCENARIOS["normal"])
        positions = sorted(res["positions"], key=lambda p: p["amount"], reverse=True)
        scenarios.append({
            "key": key,
            "label": meta["label"],
            "desc": meta.get("desc", ""),
            "multiplier": meta.get("multiplier", 1.0),
            "total": res["total"],
            "kurs_effect": round(sum(p["kurs_effect"] for p in positions)),
            "essential_total": round(sum(p["amount"] for p in positions if p["essential"])),
            "nonessential_total": round(
                sum(p["amount"] for p in positions if not p["essential"])),
            "positions": positions,
        })

    by_key = {s["key"]: s for s in scenarios}
    base = by_key.get("normal") or scenarios[0]
    for s in scenarios:
        s["diff_vs_normal"] = s["total"] - base["total"]
        s["diff_vs_normal_pct"] = (
            round((s["total"] - base["total"]) / base["total"] * 100, 1)
            if base["total"] else 0.0
        )

    return {
        "kurs": kurs,
        "household": household,
        "scenarios": scenarios,
        "cheapest": min(scenarios, key=lambda s: s["total"])["key"],
        "priciest": max(scenarios, key=lambda s: s["total"])["key"],
    }


@router.get("/insights")
def get_insights(kurs: Optional[float] = Query(None, ge=10000, le=30000)):
    """Narasi analisa ekonomi berdasarkan kondisi kurs saat ini."""
    kurs = _resolve_kurs(kurs)
    delta = _kurs_delta(kurs)
    sim = _compute_minimum(kurs, "normal", 1)
    extra = round(sum(p["kurs_effect"] for p in sim["positions"]))
    top_import = sorted(IMPORTED_COMMODITIES, key=lambda c: c["import_share"], reverse=True)[:3]

    # Sensitivitas: kenaikan beban per Rp 1.000 pelemahan kurs (dihitung dari basis, bukan dari delta aktual)
    basis = sum(pos["amount"] for pos in MINIMUM_MONTHLY_BASELINE)
    exposed_basis = sum(pos["amount"] * pos["import_share"] for pos in MINIMUM_MONTHLY_BASELINE)
    per_1000 = round(exposed_basis * (1000 / BASE_USD))

    kondisi = "melemah" if delta > 0.005 else ("menguat" if delta < -0.005 else "stabil")
    insights = [
        {
            "type": "danger" if delta > 0.02 else ("warning" if delta > 0 else "info"),
            "badge": "Pengaruh Kurs Dolar",
            "message": (
                f"Rupiah {kondisi} {abs(delta) * 100:.1f}% terhadap acuan Rp {BASE_USD:,.0f}/USD. "
                f"Setiap Rp 1.000 pelemahan kurs menambah beban belanja bulanan sekitar "
                f"Rp {per_1000:,.0f}/bulan; pada kurs saat ini tambahan kursnya "
                f"Rp {extra:,.0f}/bulan."
            ).replace(",", "."),
        },
        {
            "type": "warning",
            "badge": "Komoditas Paling Terpapar",
            "message": (
                "Pos paling terpengaruh dolar: "
                + ", ".join(f"{c['name'].split(' (')[0]} ({int(c['import_share'] * 100)}%)" for c in top_import)
                + ". Lonjakan harga terasa lebih dulu di tempe/tahu, mie, dan roti."
            ),
        },
        {
            "type": "info",
            "badge": "Beban Biaya Minimal",
            "message": (
                f"Biaya hidup minimal wajar penduduk Jateng sekitar Rp {sim['total']:,}/bulan "
                f"({sim['total'] / UMP_REFERENCE * 100:.0f}% dari UMP Rp {UMP_REFERENCE:,})."
            ).replace(",", "."),
        },
        {
            "type": "success",
            "badge": "Strategi Bertahan",
            "message": (
                "Prioritaskan substitusi impor: masak sendiri (kedelai lokal tahu/tempe segar), "
                "kurangi BBM nonsubsidi, tunda belanja elektronik, dan kunci harga bahan pokok saat kurs turun."
            ),
        },
    ]

    return {"kurs": kurs, "kurs_delta_pct": round(delta * 100, 2), "insights": insights}
