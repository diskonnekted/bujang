import time
import unittest
from unittest import mock
from fastapi.testclient import TestClient
from app.main import app
from app.database import init_db, get_db
from app.seed_data import seed_database

class TestBujangMultiUser(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        init_db()
        with get_db() as conn:
            conn.execute("DELETE FROM incomes;")
            conn.execute("DELETE FROM expenses;")
            conn.execute("DELETE FROM budgets;")
            conn.execute("DELETE FROM price_references WHERE is_custom = 1;")
            conn.execute("DELETE FROM users WHERE email != 'budi@jateng.id';")
            seed_database(conn)
        cls.client = TestClient(app)

    def test_health_check(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "healthy")
        self.assertEqual(data["service"], "Bujang - Budget Urip Jawa Tengah")

    def test_unauthorized_access_rejected(self):
        # Accessing protected endpoints without Bearer token should return 401
        res = self.client.get("/api/incomes")
        self.assertEqual(res.status_code, 401)

        res2 = self.client.get("/api/expenses")
        self.assertEqual(res2.status_code, 401)

        res3 = self.client.get("/api/analytics/summary")
        self.assertEqual(res3.status_code, 401)

    def test_multi_user_registration_and_isolation(self):
        # 1. Login as User A (Demo user Budi)
        res_a = self.client.post("/api/auth/demo")
        self.assertEqual(res_a.status_code, 200)
        token_a = res_a.json()["access_token"]
        headers_a = {"Authorization": f"Bearer {token_a}"}

        # User A checks incomes (has seeded sample data)
        res_inc_a = self.client.get("/api/incomes", headers=headers_a)
        self.assertEqual(res_inc_a.status_code, 200)
        incomes_a = res_inc_a.json()
        self.assertGreater(len(incomes_a), 0)

        # 2. Register User B (Siti Rahayu)
        user_b_payload = {
            "name": "Siti Rahayu (Solo)",
            "email": "siti.rahayu@gmail.com",
            "password": "passwordSiti123"
        }
        res_reg_b = self.client.post("/api/auth/register", json=user_b_payload)
        self.assertEqual(res_reg_b.status_code, 201)
        token_b = res_reg_b.json()["access_token"]
        headers_b = {"Authorization": f"Bearer {token_b}"}

        # 3. User B checks incomes -> MUST BE 0 (isolated from User A)
        res_inc_b = self.client.get("/api/incomes", headers=headers_b)
        self.assertEqual(res_inc_b.status_code, 200)
        incomes_b = res_inc_b.json()
        self.assertEqual(len(incomes_b), 0, "User B must have 0 incomes initially")

        # 4. User B checks expenses -> MUST BE 0
        res_exp_b = self.client.get("/api/expenses", headers=headers_b)
        self.assertEqual(res_exp_b.status_code, 200)
        self.assertEqual(len(res_exp_b.json()), 0, "User B must have 0 expenses initially")

        # 5. User B adds private income
        new_inc_b = {
            "title": "Gaji Guru Les Privat Solo",
            "category": "Pekerjaan Sampingan",
            "income_type": "side_income",
            "amount": 2500000.0,
            "date": "2026-11-20",
            "source_or_client": "Bimbel Cerdas",
            "notes": "Honor bulan November"
        }
        res_add_b = self.client.post("/api/incomes", json=new_inc_b, headers=headers_b)
        self.assertEqual(res_add_b.status_code, 201)

        # 6. User A checks incomes -> MUST NOT contain User B's income!
        res_check_a = self.client.get("/api/incomes", headers=headers_a)
        titles_a = [i["title"] for i in res_check_a.json()]
        self.assertNotIn("Gaji Guru Les Privat Solo", titles_a)

        # 7. User B checks analytics summary
        res_sum_b = self.client.get("/api/analytics/summary?month_year=2026-11", headers=headers_b)
        self.assertEqual(res_sum_b.status_code, 200)
        sum_b = res_sum_b.json()
        self.assertEqual(sum_b["total_income"], 2500000.0)
        self.assertEqual(sum_b["side_income"], 2500000.0)
        self.assertEqual(sum_b["total_expense"], 0.0)

    def test_shared_jateng_prices_with_private_custom_items(self):
        # User A login
        res_a = self.client.post("/api/auth/demo")
        headers_a = {"Authorization": f"Bearer {res_a.json()['access_token']}"}

        # User B login
        res_b = self.client.post("/api/auth/login", json={
            "email": "siti.rahayu@gmail.com",
            "password": "passwordSiti123"
        })
        headers_b = {"Authorization": f"Bearer {res_b.json()['access_token']}"}

        # Both users can see standard Central Java benchmark prices
        res_prices_a = self.client.get("/api/prices", headers=headers_a)
        res_prices_b = self.client.get("/api/prices", headers=headers_b)
        self.assertGreater(len(res_prices_a.json()), 20)
        self.assertGreater(len(res_prices_b.json()), 20)

        # User B adds a private custom price item
        custom_item = {
            "name": "Serabi Notosuman Solo Asli",
            "category": "Konsumsi & Jajan",
            "region": "Solo / Surakarta",
            "unit": "kotak (10 pcs)",
            "standard_price": 35000.0,
            "notes": "Serabi legendaris khas Solo"
        }
        res_add_price_b = self.client.post("/api/prices", json=custom_item, headers=headers_b)
        self.assertEqual(res_add_price_b.status_code, 201)
        item_id_b = res_add_price_b.json()["id"]

        # User B sees the custom item
        res_list_b = self.client.get("/api/prices", headers=headers_b)
        names_b = [p["name"] for p in res_list_b.json()]
        self.assertIn("Serabi Notosuman Solo Asli", names_b)

        # User A MUST NOT see User B's custom item!
        res_list_a = self.client.get("/api/prices", headers=headers_a)
        names_a = [p["name"] for p in res_list_a.json()]
        self.assertNotIn("Serabi Notosuman Solo Asli", names_a)

class TestEconomyAnalytics(unittest.TestCase):
    """Modul analisa ekonomi penduduk Jawa Tengah (kurs dolar, impor, simulasi biaya)."""

    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)

    def test_macro_indicators_present(self):
        res = self.client.get("/api/economy/macro")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        keys = [i["key"] for i in data["indicators"]]
        self.assertIn("kurs_usd", keys)
        self.assertIn("bi_rate", keys)
        self.assertIn("ump_jateng", keys)

    def test_imported_goods_exposure_scales_with_kurs(self):
        dasar = self.client.get("/api/economy/imported-goods?kurs=16650").json()
        lemah = self.client.get("/api/economy/imported-goods?kurs=18315").json()

        self.assertEqual(dasar["count"], lemah["count"])
        self.assertAlmostEqual(dasar["kurs_delta_pct"], 0.0, places=2)
        self.assertGreater(lemah["kurs_delta_pct"], 9.0)
        # Saat rupiah melemah, dampak harga komoditas impor harus positif
        self.assertTrue(all(i["cost_pull_pct"] > 0 for i in lemah["items"]))

    def test_simulation_higher_biaya_when_rupiah_weak(self):
        murah = self.client.get("/api/economy/simulation?kurs=16000").json()
        mahal = self.client.get("/api/economy/simulation?kurs=18000").json()

        self.assertGreater(mahal["total"], murah["total"])
        # Total per pos harus konsisten dengan total keseluruhan
        for sim in (murah, mahal):
            jumlah = sum(p["amount"] for p in sim["positions"])
            self.assertEqual(jumlah, sim["total"])

    def test_simulation_household_and_scenarios(self):
        satu = self.client.get("/api/economy/simulation?household=1").json()
        tiga = self.client.get("/api/economy/simulation?household=3").json()
        self.assertAlmostEqual(tiga["total"], satu["total"] * 3, delta=3)
        self.assertAlmostEqual(tiga["per_capita"], satu["per_capita"], delta=1)

        hemat = self.client.get("/api/economy/simulation?scenario=hemat").json()
        pesimis = self.client.get("/api/economy/simulation?scenario=pesimis").json()
        self.assertLess(hemat["total"], pesimis["total"])

    def test_simulation_curve_is_monotonic(self):
        res = self.client.get("/api/economy/simulation-curve?scenario=normal")
        self.assertEqual(res.status_code, 200)
        totals = [p["total"] for p in res.json()["points"]]
        self.assertEqual(totals, sorted(totals), "Biaya harus naik seiring kurs melemah")

    def test_exchange_impact_returns_breakdown(self):
        res = self.client.get("/api/economy/exchange-impact?kurs_now=17500&kurs_prev=16000")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertGreater(data["monthly_extra"], 0)
        self.assertEqual(data["yearly_extra"], data["monthly_extra"] * 12)
        self.assertGreater(len(data["breakdown"]), 0)

    def test_insights_wording_when_kurs_is_zero_delta(self):
        # Regresi: pernah membagi nol saat kurs == acuan
        res = self.client.get("/api/economy/insights?kurs=16650")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.json()["insights"]), 4)
        for item in res.json()["insights"]:
            self.assertTrue(item["message"].strip())

    def test_invalid_kurs_rejected(self):
        self.assertEqual(self.client.get("/api/economy/simulation?kurs=1").status_code, 422)


class TestLiveExchangeRate(unittest.TestCase):
    """Modul kurs live: cache, fallback, dan toleransi saat internet mati."""

    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)

    def setUp(self):
        import app.exchange_rate as er
        self.er = er
        er._cache.update(kurs=None, source=None, as_of=None, fetched_at=0.0, stale=True)

    def test_uses_remote_when_available(self):
        fake = {"kurs": 18413.0, "source": "open.er-api.com", "as_of": "test"}
        with mock.patch.object(self.er, "_fetch_remote", return_value=fake):
            res = self.er.get_live_usd_idr()
        self.assertEqual(res["kurs"], 18413.0)
        self.assertEqual(res["mode"], "live")
        self.assertFalse(res["stale"])

    def test_cache_prevents_repeat_fetch(self):
        fake = {"kurs": 18000.0, "source": "open.er-api.com", "as_of": "test"}
        with mock.patch.object(self.er, "_fetch_remote", return_value=fake) as m:
            self.er.get_live_usd_idr()
            self.er.get_live_usd_idr()
            self.er.get_live_usd_idr()
        self.assertEqual(m.call_count, 1, "Sumber tidak boleh dipanggil berulang dalam TTL")

    def test_force_refresh_bypasses_cache(self):
        fake = {"kurs": 18000.0, "source": "s", "as_of": "t"}
        with mock.patch.object(self.er, "_fetch_remote", return_value=fake) as m:
            self.er.get_live_usd_idr()
            self.er.get_live_usd_idr(force_refresh=True)
        self.assertEqual(m.call_count, 2)

    def test_falls_back_to_base_when_offline_and_no_cache(self):
        with mock.patch.object(self.er, "_fetch_remote", return_value=None):
            res = self.er.get_live_usd_idr()
        self.assertEqual(res["kurs"], self.er.BASE_USD)
        self.assertEqual(res["mode"], "fallback")
        self.assertTrue(res["stale"])

    def test_keeps_last_value_when_offline_with_cache(self):
        fake = {"kurs": 17500.0, "source": "open.er-api.com", "as_of": "t"}
        with mock.patch.object(self.er, "_fetch_remote", return_value=fake):
            self.er.get_live_usd_idr()
        # Internet mati, cache kedaluwarsa
        self.er._cache["fetched_at"] = 0.0
        with mock.patch.object(self.er, "_fetch_remote", return_value=None):
            res = self.er.get_live_usd_idr()
        self.assertEqual(res["kurs"], 17500.0, "Harus mempertahankan kurs terakhir")
        self.assertEqual(res["mode"], "cache")
        self.assertTrue(res["stale"])

    def test_rejects_absurd_rate(self):
        # Sumber balas nilai tidak masuk akal → harus diskip
        def fake_get(*a, **k):
            r = mock.Mock()
            r.status_code = 200
            r.json.return_value = {"rates": {"IDR": 1.0}}
            return r
        with mock.patch.object(self.er.httpx, "get", side_effect=fake_get):
            self.assertIsNone(self.er._fetch_remote())

    def test_endpoint_uses_live_rate_by_default(self):
        fake = {"kurs": 18413.0, "source": "open.er-api.com", "as_of": "test"}
        with mock.patch.object(self.er, "_fetch_remote", return_value=fake):
            self.er.get_live_usd_idr(force_refresh=True)
            res = self.client.get("/api/economy/simulation")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["kurs"], 18413.0)


class TestLiveBIRate(unittest.TestCase):
    """BI Rate: parsing deret historis, cache, dan fallback."""

    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)

    def setUp(self):
        import app.bi_rate as br
        self.br = br
        br._cache.update(value=None, period=None, history=[], previous=None,
                         fetched_at=0.0, stale=True, source_live_once=False)

    def _fake_html(self):
        # Dua titik data: 5,75% lalu 6,00%, seperti HTML BI yang di-escape
        return (
            'x=[1734480000000,5.75,"5,75 %"],[1795142400000,6,"6,00 %"]'
        )

    def test_parses_latest_rate_from_html(self):
        with mock.patch.object(self.br, "_curl_get", return_value=self._fake_html()):
            res = self.br.get_bi_rate()
        self.assertEqual(res["value"], 6.0)
        self.assertEqual(res["previous"], 5.75)
        self.assertEqual(res["change_bps"], 25)
        self.assertEqual(res["trend"], "naik")
        self.assertEqual(res["mode"], "live")

    def test_handles_html_entities(self):
        raw = 'x=[1795142400000,6,&quot;6,00 %&quot;]'
        hist = self.br._parse_rate_series(raw)
        self.assertIsNotNone(hist)
        self.assertEqual(hist[-1]["value"], 6.0)

    def test_cache_prevents_repeat_fetch(self):
        with mock.patch.object(self.br, "_curl_get", return_value=self._fake_html()) as m:
            self.br.get_bi_rate()
            self.br.get_bi_rate()
            self.br.get_bi_rate()
        self.assertEqual(m.call_count, 1)

    def test_force_refresh_bypasses_cache(self):
        with mock.patch.object(self.br, "_curl_get", return_value=self._fake_html()) as m:
            self.br.get_bi_rate()
            self.br.get_bi_rate(force_refresh=True)
        self.assertEqual(m.call_count, 2)

    def test_fallback_when_offline_and_no_cache(self):
        with mock.patch.object(self.br, "_curl_get", return_value=None):
            res = self.br.get_bi_rate()
        self.assertEqual(res["value"], self.br.FALLBACK_BI_RATE)
        self.assertEqual(res["mode"], "fallback")
        self.assertTrue(res["stale"])

    def test_keeps_last_value_when_offline_with_cache(self):
        with mock.patch.object(self.br, "_curl_get", return_value=self._fake_html()):
            self.br.get_bi_rate()
        self.br._cache["fetched_at"] = 0.0
        with mock.patch.object(self.br, "_curl_get", return_value=None):
            res = self.br.get_bi_rate()
        self.assertEqual(res["value"], 6.0)
        self.assertEqual(res["mode"], "cache")
        self.assertTrue(res["stale"])

    def test_macro_exposes_live_bi_rate(self):
        with mock.patch.object(self.br, "_curl_get", return_value=self._fake_html()):
            res = self.client.get("/api/economy/macro")
        self.assertEqual(res.status_code, 200)
        bi = [i for i in res.json()["indicators"] if i["key"] == "bi_rate"][0]
        self.assertEqual(bi["value"], 6.0)
        self.assertTrue(bi["live"])


class TestBIHistory(unittest.TestCase):
    """Scraper seri historis BI (BI Rate + JISDOR) dari situs resmi."""

    def setUp(self):
        import app.bi_history as bh
        self.bh = bh
        bh._cache.update(bi_series=[], jisdor={}, fetched_at=0.0, live_once=False)

    def test_parse_bi_rate_history_sorts_and_dedupes(self):
        raw = ('x=[1795142400000,6,"6,00 %"],[1734480000000,5.75,"5,75 %"],'
               '[1795142400000,6,"6,00 %"]')
        series = self.bh.parse_bi_rate_history(raw)
        self.assertEqual([r["value"] for r in series], [5.75, 6.0])
        self.assertEqual(series[0]["date"], "2024-12-18")

    def test_parse_bi_rate_history_handles_entities(self):
        raw = 'x=[1795142400000,6,&quot;6,00 %&quot;]'
        self.assertEqual(self.bh.parse_bi_rate_history(raw)[0]["value"], 6.0)

    def test_parse_bi_rate_history_empty_when_no_match(self):
        self.assertEqual(self.bh.parse_bi_rate_history("<html></html>"), [])

    def test_jisdor_rate_parsing(self):
        self.assertEqual(self.bh.parse_jisdor_rate("Rp 16.831,90"), 16831.9)
        self.assertEqual(self.bh.parse_jisdor_rate("16.831"), 16831.0)
        self.assertEqual(self.bh.parse_jisdor_rate("16.725,00"), 16725.0)

    def test_jisdor_date_disambiguates_day_first(self):
        # 25/01 bukan 25 bulan -> hari di depan
        self.assertEqual(self.bh.parse_jisdor_date("25/01/2026"), "2026-01-25")
        # 01/25 -> bulan di depan (bentuk sel Excel)
        self.assertEqual(self.bh.parse_jisdor_date("01/25/2026"), "2026-01-25")
        self.assertEqual(self.bh.parse_jisdor_date("1/2/2026 12:00:00 AM"), "2026-01-02")

    def test_monthly_rate_uses_last_value_in_month(self):
        events = [
            {"date": "2026-01-15", "value": 4.75},
            {"date": "2026-02-20", "value": 5.25},
            {"date": "2026-03-02", "value": 5.5},
        ]
        months = ["2026-01", "2026-02", "2026-03"]
        self.assertEqual(self.bh.monthly_rate_from_events(events, months), [4.75, 5.25, 5.5])

    def test_monthly_from_daily_averages(self):
        daily = [
            {"date": "2026-01-02", "value": 16800.0},
            {"date": "2026-01-30", "value": 16900.0},
        ]
        self.assertEqual(self.bh.monthly_from_daily(daily, ["2026-01"]), [16850.0])

    def test_monthly_from_daily_leaves_missing_months_empty(self):
        daily = [{"date": "2026-01-02", "value": 16800.0}]
        out = self.bh.monthly_from_daily(daily, ["2026-01", "2026-02"])
        self.assertEqual(out, [16800.0, None])

    def test_refresh_keeps_cache_when_offline(self):
        with mock.patch.object(self.bh, "_fetch_bi_rate_history",
                               return_value=[{"date": "2026-01-01", "value": 4.75}]):
            self.bh.refresh(force=True)
        self.assertEqual(self.bh.status()["mode"], "live")

        self.bh._cache["fetched_at"] = 0.0
        with mock.patch.object(self.bh, "_fetch_bi_rate_history", return_value=[]), \
             mock.patch.object(self.bh, "_fetch_jisdor_history", return_value=[]):
            self.bh.refresh(force=True)
        st = self.bh.status()
        self.assertEqual(st["mode"], "cache")
        self.assertTrue(st["stale"])
        self.assertEqual(st["bi_rate"]["points"], 1)

    def test_status_fallback_when_nothing_fetched(self):
        st = self.bh.status()
        self.assertEqual(st["mode"], "fallback")
        self.assertFalse(st["bi_rate"]["available"])


class TestEconomyHistorySeries(unittest.TestCase):
    """Seri bulanan yang dipakai grafik perbandingan."""

    def test_bi_and_kurs_series_come_from_bi(self):
        import app.economy_history as eh
        bi = [{"date": f"2026-{m:02d}-10", "value": 5.0 + m / 100} for m in range(1, 13)]
        daily = [
            {"date": f"2026-{m:02d}-{d:02d}", "value": 16800 + m * 10}
            for m in range(1, 13) for d in (2, 20)
        ]
        with mock.patch.object(eh.bi_history, "get_bi_rate_history", return_value=bi), \
             mock.patch.object(eh.bi_history, "get_jisdor_history", return_value=daily), \
             mock.patch.object(eh.bi_history, "refresh",
                               return_value={"mode": "live", "stale": False, "fetched_at": 1,
                                             "bi_rate": {"points": 12, "first": "a", "last": "b",
                                                         "source": "BI"},
                                             "jisdor": {"points": 24, "first": "a", "last": "b",
                                                        "source": "BI"}}):
            hist = eh.build_series()

        self.assertEqual(hist["meta"]["bi_rate"]["source"], "live")
        self.assertEqual(hist["meta"]["bi_rate"]["covered_months"], 12)
        self.assertEqual(hist["meta"]["kurs_usd"]["source"], "live")
        self.assertAlmostEqual(hist["bi_rate"][0], 5.01)
        self.assertAlmostEqual(hist["kurs_usd"][0], 16810.0)

    def test_falls_back_when_scraper_returns_nothing(self):
        import app.economy_history as eh
        with mock.patch.object(eh.bi_history, "get_bi_rate_history", return_value=[]), \
             mock.patch.object(eh.bi_history, "get_jisdor_history", return_value=[]), \
             mock.patch.object(eh.bi_history, "refresh",
                               return_value={"mode": "fallback", "stale": True, "fetched_at": 0,
                                             "bi_rate": {"points": 0, "first": None, "last": None,
                                                         "source": "BI"},
                                             "jisdor": {"points": 0, "first": None, "last": None,
                                                        "source": "BI"}}):
            hist = eh.build_series()

        self.assertEqual(hist["meta"]["bi_rate"]["source"], "fallback")
        self.assertEqual(hist["bi_rate"], eh.BI_RATE_FALLBACK)


class TestBapanas(unittest.TestCase):
    """Indeks anomali harga pangan Badan Pangan Nasional."""

    SAMPLE = (
        "Komoditas,Tahun,Bulan,QIPA,AIPA,IFPA,Status\r\n"
        "Tepung Terigu Curah,2026,Agustus,0.04,0.02,0.01,Normal\r\n"
        "Tepung Terigu Curah,2026,Oktober,0.18,0.20,0.2152,Normal\r\n"
        "Kedelai Biji Kering,2026,Agustus,0.79,0.81,0.90,Warning (High Price)\r\n"
        "Kedelai Biji Kering,2026,Oktober,0.86,0.87,0.8826,Warning (High Price)\r\n"
        "Cabai Merah,2026,Oktober,1.5,1.6,1.7,Alert\r\n"
    )

    def setUp(self):
        import app.bapanas as bp
        self.bp = bp
        bp._cache.update(rows=[], fetched_at=0.0, live_once=False)

    def test_parse_keeps_only_targets(self):
        rows = self.bp.parse_anomaly_csv(self.SAMPLE)
        self.assertEqual({r["key"] for r in rows}, {"tepung_terigu", "kedelai"})
        self.assertEqual(len(rows), 4)

    def test_parse_orders_chronologically(self):
        rows = self.bp.parse_anomaly_csv(self.SAMPLE)
        terigu = [r for r in rows if r["key"] == "tepung_terigu"]
        self.assertEqual([r["period"] for r in terigu], ["2026-08", "2026-10"])

    def test_parse_maps_trimmed_commodity_and_month(self):
        raw = ("Komoditas,Tahun,Bulan,QIPA,AIPA,IFPA,Status\r\n"
               "Kedelai Biji Kering,2026,Juni,0.1,0.2,0.3,Normal\r\n")
        rows = self.bp.parse_anomaly_csv(raw)
        self.assertEqual(rows[0]["month_num"], 6)
        self.assertEqual(rows[0]["period"], "2026-06")

    def test_parse_rejects_garbage(self):
        self.assertEqual(self.bp.parse_anomaly_csv("<html></html>"), [])
        self.assertEqual(self.bp.parse_anomaly_csv(""), [])

    def test_summary_latest_and_peak(self):
        with mock.patch.object(self.bp, "get_series",
                               return_value=self.bp.parse_anomaly_csv(self.SAMPLE)):
            out = {s["key"]: s for s in self.bp.summary()}

        ked = out["kedelai"]
        self.assertTrue(ked["available"])
        self.assertEqual(ked["latest_period"], "2026-10")
        self.assertAlmostEqual(ked["latest_ifpa"], 0.8826)
        # Puncak kedelai ada di Agustus (0.90 > 0.8826), bukan di bulan terakhir
        self.assertEqual(ked["peak_period"], "2026-08")
        self.assertAlmostEqual(ked["peak_ifpa"], 0.90)
        self.assertIn("Warning", ked["status"])
        self.assertEqual(out["tepung_terigu"]["latest_ifpa"], 0.2152)

    def test_summary_flags_missing_commodity(self):
        with mock.patch.object(self.bp, "get_series", return_value=[]):
            out = self.bp.summary()
        self.assertTrue(all(not s["available"] for s in out))

    def test_status_fallback_when_empty(self):
        self.assertEqual(self.bp.status()["mode"], "fallback")


class TestFoodAnomalyEndpoint(unittest.TestCase):
    """Indeks anomali 13 pangan strategis + kelompok paparan kurs."""

    ITEMS = [
        {"key": "tepung_terigu", "label": "Terigu Curah", "full_label": "Tepung Terigu Curah",
         "import_share": 1.0, "group": "impor", "available": True,
         "latest_ifpa": 0.2152, "latest_period": "2026-10", "change_ifpa": 0.556,
         "first_ifpa": -0.3408, "status": "Normal", "peak_ifpa": 0.2152,
         "peak_period": "2026-10", "min_ifpa": 0.1, "max_ifpa": 0.3, "points": 2, "series": []},
        {"key": "kedelai", "label": "Kedelai Biji", "full_label": "Kedelai Biji Kering",
         "import_share": 0.9, "group": "impor", "available": True,
         "latest_ifpa": 0.8826, "latest_period": "2026-10", "change_ifpa": 0.623,
         "first_ifpa": 0.26, "status": "Warning (High Price)", "peak_ifpa": 1.0486,
         "peak_period": "2026-09", "min_ifpa": 0.2, "max_ifpa": 1.0486,
         "points": 2, "series": []},
        {"key": "cabai_rawit", "label": "Cabai Rawit", "full_label": "Cabai Rawit Merah",
         "import_share": 0.02, "group": "domestik", "available": True,
         "latest_ifpa": 2.75, "latest_period": "2026-10", "change_ifpa": 4.04,
         "first_ifpa": -1.29, "status": "Alert (High Price)", "peak_ifpa": 2.75,
         "peak_period": "2026-10", "min_ifpa": -1.29, "max_ifpa": 2.75,
         "points": 2, "series": []},
        {"key": "telur_ayam", "label": "Telur Ayam", "full_label": "Telur Ayam Ras",
         "import_share": 0.35, "group": "campuran", "available": True,
         "latest_ifpa": -0.888, "latest_period": "2026-10", "change_ifpa": -0.437,
         "first_ifpa": -0.451, "status": "Warning (Low Price)", "peak_ifpa": 0.408,
         "peak_period": "2026-04", "min_ifpa": -0.888, "max_ifpa": 0.408,
         "points": 2, "series": []},
    ]

    def _call(self):
        from app.routers import economy as eco
        with mock.patch.object(eco.bapanas, "refresh", return_value={}), \
             mock.patch.object(eco.bapanas, "summary", return_value=[dict(i) for i in self.ITEMS]), \
             mock.patch.object(eco, "_resolve_kurs", return_value=18413.0), \
             mock.patch.object(eco, "_kurs_delta", return_value=0.1068), \
             mock.patch.object(eco.bapanas, "status", return_value={"mode": "live"}):
            return eco.get_food_anomaly(force_refresh=False)

    def test_endpoint_returns_all_thirteen_commodities(self):
        data = self._call()
        self.assertEqual(len(data["items"]), 4)
        self.assertEqual(data["count"], 4)

    def test_items_sorted_by_import_share_descending(self):
        shares = [i["import_share"] for i in self._call()["items"]]
        self.assertEqual(shares, sorted(shares, reverse=True))

    def test_kurs_pull_scales_with_import_share(self):
        items = {i["key"]: i for i in self._call()["items"]}
        self.assertAlmostEqual(items["tepung_terigu"]["kurs_pull_pct"], 10.68)
        self.assertAlmostEqual(items["kedelai"]["kurs_pull_pct"], 9.61)
        self.assertAlmostEqual(items["telur_ayam"]["kurs_pull_pct"], 3.74)
        self.assertAlmostEqual(items["cabai_rawit"]["kurs_pull_pct"], 0.21)

    def test_residual_is_change_minus_kurs_pull(self):
        items = {i["key"]: i for i in self._call()["items"]}
        # cabai rawit naik 4.04 poin indeks padahal kurs hanya menyumbang 0.0021
        self.assertAlmostEqual(items["cabai_rawit"]["residual_ifpa"], 4.0379, places=3)
        # telur turun -> residual negatif
        self.assertLess(items["telur_ayam"]["residual_ifpa"], 0)

    def test_groups_partition_every_commodity(self):
        data = self._call()
        grouped = sum(len(v) for v in data["groups"].values())
        self.assertEqual(grouped, len(data["items"]))
        self.assertIn("kedelai", data["groups"]["impor"])
        self.assertIn("cabai_rawit", data["groups"]["domestik"])

    def test_counts_rising_and_falling(self):
        data = self._call()
        self.assertEqual(data["rising"], 3)
        self.assertEqual(data["falling"], 1)


class TestBapanasCommodityCatalogue(unittest.TestCase):
    def test_covers_all_strategic_commodities(self):
        from app import bapanas
        self.assertEqual(len(bapanas.TARGETS), 13)
        for key in ("bawang_putih", "gula_pasir", "beras_medium",
                    "telur_ayam", "cabai_rawit", "bawang_merah"):
            self.assertIn(key, bapanas.TARGETS)

    def test_every_target_has_short_label_and_share(self):
        from app import bapanas
        for key, (full, share) in bapanas.TARGETS.items():
            self.assertIn(key, bapanas.SHORT_LABELS)
            self.assertGreaterEqual(share, 0.0)
            self.assertLessEqual(share, 1.0)

    def test_import_shares_reflect_reality(self):
        from app import bapanas
        self.assertEqual(bapanas.TARGETS["tepung_terigu"][1], 1.0)   # gandum 100% impor
        self.assertGreater(bapanas.TARGETS["bawang_putih"][1], 0.9)  # hampir semua impor
        self.assertLess(bapanas.TARGETS["cabai_rawit"][1], 0.05)     # murni domestik



class TestSemarangPrices(unittest.TestCase):
    """Harga pangan harian rupiah/kg dari data.semarangkab.go.id."""

    PAGE = """
    <h3>Riwayat Harga</h3>
    <th>Nama Barang</th><td> Kedelai Impor </td>
    <th>Satuan</th><td> kg </td>
    <th>Jumlah Data</th><td> 3 </td>
    <table><thead><tr><th>Tanggal</th><th>Bandarjo</th><th>Projo</th>
    <th>Kemarin</th><th>Hari Ini</th><th>Perubahan</th><th>Persentase</th><th>Status</th></tr></thead>
    <tbody>
    <tr><td>02-03-2026</td><td>9.650</td><td>9.650</td><td>9.650</td><td>9.650</td>
        <td>0</td><td>0,00 %</td><td>Stabil</td></tr>
    <tr><td>10-11-2026</td><td>11.500</td><td>11.500</td><td>11.000</td><td>11.500</td>
        <td>500</td><td>4,55 %</td><td>Naik</td></tr>
    <tr><td>12-11-2026</td><td>11.500</td><td>11.667</td><td>11.500</td><td>11.583</td>
        <td>83</td><td>0,72 %</td><td>Naik</td></tr>
    </tbody></table>
    """

    def setUp(self):
        from app import semarang_prices as sp
        self.sp = sp
        sp.reset_cache()

    def test_parse_reads_rupiah_and_dates(self):
        doc = self.sp.parse_detail_page(self.PAGE)
        self.assertEqual(doc["name"], "Kedelai Impor")
        self.assertEqual(doc["unit"], "kg")
        self.assertEqual(doc["declared_count"], 3)
        self.assertEqual([p["date"] for p in doc["points"]],
                         ["2026-03-02", "2026-11-10", "2026-11-12"])
        self.assertEqual(doc["points"][-1]["price"], 11583)

    def test_parse_keeps_per_market_prices(self):
        doc = self.sp.parse_detail_page(self.PAGE)
        last = doc["points"][-1]
        self.assertEqual(last["bandarjo"], 11500)
        self.assertEqual(last["projo"], 11667)

    def test_parse_sorts_chronologically(self):
        doc = self.sp.parse_detail_page(self.PAGE)
        self.assertEqual([p["date"] for p in doc["points"]],
                         sorted(p["date"] for p in doc["points"]))

    def test_parse_rejects_page_without_history(self):
        with self.assertRaises(ValueError):
            self.sp.parse_detail_page("<html>maintenance</html>")

    def test_num_handles_thousand_separator(self):
        self.assertEqual(self.sp._num("12.333"), 12333)
        self.assertIsNone(self.sp._num(""))
        self.assertIsNone(self.sp._num("Naik"))

    def test_summary_computes_change_from_first_point(self):
        doc = self.sp.parse_detail_page(self.PAGE)
        self.sp._state["documents"] = {"kedelai_impor": doc}
        self.sp._state["fetched_at"] = 0.0
        summary = self.sp.summary()
        ked = next(i for i in summary["items"] if i["key"] == "kedelai_impor")
        self.assertEqual(ked["price"], 11583)
        self.assertEqual(ked["first_price"], 9650)
        self.assertAlmostEqual(ked["change_pct"], 20.03, places=1)
        self.assertEqual(ked["points"], 3)

    def test_summary_marks_fallback_when_no_points(self):
        self.sp._state["documents"] = {}
        summary = self.sp.summary()
        terigu = next(i for i in summary["items"] if i["key"] == "tepung_terigu")
        self.assertEqual(terigu["source"], "fallback")
        self.assertEqual(terigu["price"], self.sp.FALLBACK["tepung_terigu"])

    def test_monthly_average_buckets_by_month(self):
        doc = self.sp.parse_detail_page(self.PAGE)
        self.sp._state["documents"] = {"kedelai_impor": doc}
        rows = self.sp.monthly_average()
        self.assertEqual([r["month"] for r in rows], ["2026-03", "2026-11"])
        self.assertEqual(rows[1]["kedelai_impor"], 11542)  # (11500 + 11583) / 2

    def test_refresh_falls_back_when_transport_fails(self):
        with mock.patch.object(self.sp, "_fetch_html", side_effect=RuntimeError("offline")):
            self.sp.refresh(force=True)
        self.assertEqual(self.sp.status()["status"], "fallback")
        self.assertIn("offline", self.sp.status()["error"])

    def test_market_prices_endpoint_adds_kurs_pull(self):
        from app.routers import economy as eco
        payload = {
            "status": {"status": "live"},
            "items": [{"key": "kedelai_impor", "label": "Kedelai Impor",
                       "price": 11500, "change_pct": 19.2, "import_share": 1.0,
                       "source": "live"}],
        }
        with mock.patch.object(eco.semarang, "refresh", return_value={}), \
             mock.patch.object(eco.semarang, "summary", return_value=payload), \
             mock.patch.object(eco, "_resolve_kurs", return_value=18413.0), \
             mock.patch.object(eco, "_kurs_delta", return_value=0.1068):
            data = eco.get_market_prices(force_refresh=False)

        item = data["items"][0]
        self.assertAlmostEqual(item["kurs_pull_pct"], 10.68)
        self.assertAlmostEqual(item["gap_pct"], 8.52, places=1)
        self.assertEqual(data["kurs"], 18413.0)


class TestCommodityBenchmark(unittest.TestCase):
    """Benchmark global kedelai CBOT & telur DCE (Trading Economics)."""

    PAGE = """
    <script>
    TEChartsMeta = [{"ticker":"SOYBEANS","name":"Soybeans",
      "last":1260.25,"first_date":"\\/Date(243734400000)\\/"}];
    TEForecast = [1200.00, 1250.50];
    TELastUpdate = '20261203090000';
    </script>
    """

    def setUp(self):
        from app import commodity_benchmark as cb
        self.cb = cb
        cb.reset_cache()

    def test_parse_reads_last_value(self):
        doc = self.cb.parse_commodity_page(self.PAGE)
        self.assertEqual(doc["last"], 1260.25)
        self.assertEqual(doc["name"], "Soybeans")
        self.assertEqual(doc["ticker"], "SOYBEANS")

    def test_parse_converts_ms_epoch_date(self):
        doc = self.cb.parse_commodity_page(self.PAGE)
        self.assertEqual(doc["first_date"], "1977-09-22")

    def test_parse_extracts_forecast(self):
        doc = self.cb.parse_commodity_page(self.PAGE)
        self.assertEqual(doc["forecast"], [1200.0, 1250.5])

    def test_parse_formats_last_update(self):
        doc = self.cb.parse_commodity_page(self.PAGE)
        self.assertEqual(doc["updated"], "2026-12-03")

    def test_parse_rejects_page_without_meta(self):
        with self.assertRaises(ValueError):
            self.cb.parse_commodity_page("<html></html>")

    def test_eggs_traded_in_cny_not_usd(self):
        self.assertEqual(self.cb.COMMODITIES["eggs-ch"]["unit"], "CNY/500kg")
        self.assertEqual(self.cb.COMMODITIES["soybeans"]["unit"], "USD/bushel")

    def test_refresh_marks_fallback_when_all_fail(self):
        with mock.patch.object(self.cb, "_fetch_html", side_effect=RuntimeError("blocked")):
            self.cb.refresh(force=True)
        self.assertEqual(self.cb.status()["status"], "fallback")
        items = self.cb.summary()["items"]
        self.assertTrue(all(i["ok"] is False for i in items))

    def test_one_failing_commodity_keeps_the_other(self):
        def fake(slug):
            if slug == "soybeans":
                return self.PAGE
            raise RuntimeError("blocked")
        with mock.patch.object(self.cb, "_fetch_html", side_effect=fake):
            self.cb.refresh(force=True)
        items = {i["key"]: i for i in self.cb.summary()["items"]}
        self.assertTrue(items["soybeans"]["ok"])
        self.assertFalse(items["eggs-ch"]["ok"])


class TestTrendCompare(unittest.TestCase):
    """Grafik perbandingan parameter makro + hitungan dampaknya."""

    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)
        cls.data = cls.client.get("/api/economy/trend-compare").json()

    def test_returns_all_compare_params(self):
        keys = [p["key"] for p in self.data["params"]]
        self.assertEqual(keys, ["bi_rate", "inflasi_jateng", "kurs_usd", "cadangan_devisa"])

    def test_series_length_matches_months(self):
        n = len(self.data["months"])
        self.assertEqual(n, 12)
        for p in self.data["params"]:
            self.assertEqual(len(p["series"]), n, p["key"])
            self.assertEqual(len(p["index"]), n, p["key"])

    def test_inflasi_diukur_dalam_poin_persentase(self):
        inf = [p for p in self.data["params"] if p["key"] == "inflasi_jateng"][0]
        self.assertEqual(inf["measure"], "pp")
        # 0,42% -> 2,41% berarti +1,99 pp, bukan +473%
        self.assertAlmostEqual(inf["change_pct"], 1.99, places=2)

    def test_line_ends_exactly_at_card_number(self):
        """Garis per bulan wajib cocok dengan angka di kartu legenda.

        Dulu BI Rate digambar sebagai indeks (100 -> 126,3) sementara kartu
        menulis +26,3%, sehingga pengguna melihat dua angka berbeda untuk
        hal yang sama. Sekarang semua param digambar sebagai perubahan
        sejak Januari, dan ujung garisnya = angka kartu.
        """
        for p in self.data["params"]:
            with self.subTest(param=p["key"]):
                self.assertAlmostEqual(p["index"][0], 0.0, places=2,
                                       msg="Januari = titik nol perubahan")
                self.assertAlmostEqual(p["index"][-1], p["change_pct"], places=2)

    def test_bi_rate_not_inflated_by_index_normalisation(self):
        bi = [p for p in self.data["params"] if p["key"] == "bi_rate"][0]
        # 4,75% -> 6,00% = +26,3% relatif; indeks 126,3 yang lama menyesatkan
        self.assertAlmostEqual(bi["index"][-1], 26.32, places=1)

    def test_inflasi_line_in_pp_not_relative_pct(self):
        inf = [p for p in self.data["params"] if p["key"] == "inflasi_jateng"][0]
        # +1,99 pp, bukan +474% relatif yang membuat garisnya meledak
        self.assertAlmostEqual(inf["index"][-1], 1.99, places=2)

    def test_cadangan_devisa_burden_uses_peak_drawdown(self):
        cd = [p for p in self.data["params"] if p["key"] == "cadangan_devisa"][0]
        self.assertLess(cd["change_pct"], 0)
        # Turun dari puncak 153,1 ke 149,2 berarti tekanan positif
        self.assertAlmostEqual(cd["burden_pct"], (153.1 - 149.2) / 153.1 * 100, places=1)

    def test_pressure_score_within_plausible_range(self):
        self.assertGreater(self.data["pressure_score"], 0)
        self.assertLess(self.data["pressure_score"], 60)
        self.assertIn("pressure_label", self.data)

    def test_impact_rows_weights_sum_to_100(self):
        total = sum(r["weight_pct"] for r in self.data["impact"]["rows"])
        self.assertAlmostEqual(total, 100.0, places=1)

    def test_impact_curve_cumulative_matches_running_sum(self):
        """Kumulatif wajib sama dengan penjumlahan delta tiap bulan.

        Bukan monoton: kurs JISDOR sungguhan juga menguat beberapa bulan,
        sehingga biaya tambahan bisa turun lalu naik lagi.
        """
        curve = self.data["impact"]["curve"]
        self.assertEqual(len(curve), 12)
        running = 0.0
        for row in curve:
            running += row["extra_monthly"]
            # toleransi kecil: tiap baris sudah dibulatkan sebelum dikirim
            self.assertAlmostEqual(row["extra_cumulative"], running, delta=len(curve))

    def test_yearly_extra_matches_monthly(self):
        imp = self.data["impact"]
        self.assertEqual(imp["yearly_extra"], imp["monthly_extra"] * 12)

    def test_live_kurs_overrides_last_point(self):
        kurs = [p for p in self.data["params"] if p["key"] == "kurs_usd"][0]
        self.assertTrue(kurs["live"])
        self.assertGreater(kurs["last"], 15000)

    def test_bad_method_flag_does_not_break(self):
        res = self.client.get("/api/economy/trend-compare?force_refresh=true")
        self.assertEqual(res.status_code, 200)


class TestReportBuilder(unittest.TestCase):
    """Perhitungan laporan pemasukan/pengeluaran (cetak & unduh)."""

    @classmethod
    def setUpClass(cls):
        init_db()
        from app import report as rp
        cls.rp = rp
        with get_db() as conn:
            cls.user_id = conn.execute(
                "SELECT id FROM users ORDER BY id LIMIT 1").fetchone()[0]
            cls.month = conn.execute(
                "SELECT strftime('%Y-%m', date) m FROM expenses WHERE user_id = ? "
                "ORDER BY date DESC LIMIT 1", (cls.user_id,)).fetchone()[0]
        cls.rep = rp.build_report(cls.user_id, [cls.month], "Pemilik Tes")

    def test_summary_matches_raw_sql(self):
        with get_db() as conn:
            inc = conn.execute(
                "SELECT COALESCE(SUM(amount),0) FROM incomes WHERE user_id = ? "
                "AND strftime('%Y-%m', date) = ?", (self.user_id, self.month)).fetchone()[0]
            exp = conn.execute(
                "SELECT COALESCE(SUM(amount),0) FROM expenses WHERE user_id = ? "
                "AND strftime('%Y-%m', date) = ?",
                (self.user_id, self.month)).fetchone()[0]
        self.assertAlmostEqual(self.rep["summary"]["total_income"], inc)
        self.assertAlmostEqual(self.rep["summary"]["total_expense"], exp)

    def test_balance_is_income_minus_expense(self):
        s = self.rep["summary"]
        self.assertAlmostEqual(s["balance"], s["total_income"] - s["total_expense"])

    def test_savings_rate_matches_balance_ratio(self):
        s = self.rep["summary"]
        if s["total_income"] > 0:
            expected = s["balance"] / s["total_income"] * 100
            self.assertAlmostEqual(s["savings_rate"], expected, delta=0.5)
        else:
            self.assertEqual(s["savings_rate"], 0)

    def test_category_totals_sum_to_expense(self):
        total = sum(c["total"] for c in self.rep["categories"])
        self.assertAlmostEqual(total, self.rep["summary"]["total_expense"], delta=1)

    def test_category_shares_sum_to_100(self):
        if not self.rep["categories"]:
            self.skipTest("belum ada pengeluaran")
        total = sum(c["share_pct"] for c in self.rep["categories"])
        self.assertAlmostEqual(total, 100.0, delta=0.5)

    def test_income_sources_sum_to_income(self):
        total = sum(i["total"] for i in self.rep["income_sources"])
        self.assertAlmostEqual(total, self.rep["summary"]["total_income"], delta=1)

    def test_categories_are_labelled_in_indonesian(self):
        for c in self.rep["categories"]:
            self.assertIn(c["category"], self.rp.CATEGORY_LABELS)
            self.assertEqual(c["label"], self.rp.CATEGORY_LABELS[c["category"]])

    def test_raw_rows_carry_period(self):
        for row in self.rep["expenses"]:
            self.assertTrue(row["date"].startswith(self.month))
        for row in self.rep["incomes"]:
            self.assertTrue(row["date"].startswith(self.month))

    def test_other_user_data_is_not_included(self):
        with get_db() as conn:
            other = conn.execute(
                "SELECT id FROM users WHERE id != ? LIMIT 1", (self.user_id,)).fetchone()
        if not other:
            self.skipTest("hanya ada satu user")
        leaked = self.rp.build_report(other[0], [self.month])
        ids_self = {e["id"] for e in self.rep["expenses"]}
        ids_other = {e["id"] for e in leaked["expenses"]}
        self.assertFalse(ids_self & ids_other)

    def test_empty_period_does_not_crash(self):
        rep = self.rp.build_report(self.user_id, ["1999-01"])
        self.assertEqual(rep["summary"]["expense_count"], 0)
        self.assertEqual(rep["categories"], [])
        self.assertEqual(rep["summary"]["savings_rate"], 0)
        # tetap bisa dicetak walau kosong
        self.assertTrue(self.rp.render_csv(rep))
        self.assertTrue(self.rp.render_html(rep))
        self.assertTrue(self.rp.render_xlsx(rep))


class TestReportRenderers(unittest.TestCase):
    """Format cetak: HTML, CSV (Excel Indonesia), dan XLSX tanpa dependensi."""

    @classmethod
    def setUpClass(cls):
        cls.rp = __import__("app.report", fromlist=["report"])
        init_db()
        with get_db() as conn:
            uid = conn.execute(
                "SELECT id FROM users ORDER BY id LIMIT 1").fetchone()[0]
            months = [r[0] for r in conn.execute(
                "SELECT DISTINCT strftime('%Y-%m', date) m FROM expenses WHERE user_id = ? "
                "ORDER BY m DESC LIMIT 3", (uid,)).fetchall()]
        cls.months = months or ["2026-12"]
        cls.rep = cls.rp.build_report(uid, cls.months, "Pemilik Tes")

    def test_html_is_printable_a4(self):
        html = self.rp.render_html(self.rep)
        self.assertIn("@page", html)
        self.assertIn("A4", html)
        self.assertIn("page-break-inside", html)
        self.assertIn("Pemilik Tes", html)
        self.assertNotIn("None", html)

    def test_csv_has_bom_and_semicolon(self):
        data = self.rp.render_csv(self.rep)
        self.assertTrue(data.startswith("\ufeff"), "Excel butuh BOM UTF-8")
        self.assertIn(";", data)
        self.assertIn("Total Pemasukan;", data)
        self.assertIn("LAPORAN KEUANGAN RUMAH TANGGA", data)

    def test_multimonth_csv_lists_each_month(self):
        text = self.rp.render_csv(self.rep)
        for m in self.months:
            self.assertIn(m, text)
        if len(self.months) > 1:
            self.assertIn("RINCIAN PER BULAN", text)

    def test_xlsx_is_valid_zip_with_four_sheets(self):
        import io
        import zipfile
        raw = self.rp.render_xlsx(self.rep)
        self.assertTrue(raw.startswith(b"PK"))
        zf = zipfile.ZipFile(io.BytesIO(raw))
        self.assertIsNone(zf.testzip())
        names = zf.namelist()
        for part in ("[Content_Types].xml", "xl/workbook.xml", "xl/worksheets/sheet1.xml"):
            self.assertIn(part, names)
        book = zf.read("xl/workbook.xml").decode("utf-8")
        self.assertEqual(book.count("<sheet "), 4)
        for label in ("Ringkasan", "Per Kategori", "Pemasukan", "Pengeluaran"):
            self.assertIn(label, book)

    def test_xlsx_all_parts_are_wellformed_xml(self):
        import io
        import zipfile
        from xml.etree import ElementTree
        zf = zipfile.ZipFile(io.BytesIO(self.rp.render_xlsx(self.rep)))
        for name in zf.namelist():
            if name.endswith(".xml") or name.endswith(".rels"):
                with self.subTest(part=name):
                    ElementTree.fromstring(zf.read(name))

    def test_xlsx_escapes_special_characters(self):
        import io
        import zipfile
        rep = dict(self.rep)
        rep["expenses"] = [{
            "id": 1, "date": "2026-12-01", "title": 'Beli <sabun> & "pasta"',
            "category": "belanja", "amount": 15000, "quantity": 1,
            "unit": "pcs", "unit_price": 15000,
            "payment_method": "cash", "notes": "tes",
        }]
        rep["summary"] = dict(self.rep["summary"], expense_count=1, total_expense=15000)
        raw = self.rp.render_xlsx(rep)
        sheet = io.BytesIO(raw)
        zf = zipfile.ZipFile(sheet)
        xml = zf.read("xl/worksheets/sheet4.xml").decode("utf-8")
        self.assertIn("&lt;sabun&gt;", xml)
        self.assertIn("&amp;", xml)
        self.assertIn('"pasta"', xml)

    def test_csv_uses_comma_decimal(self):
        rep = dict(self.rep)
        rep["summary"] = dict(self.rep["summary"], savings_rate=12.5)
        text = self.rp.render_csv(rep)
        self.assertIn("12,5", text)


class TestReportEndpoints(unittest.TestCase):
    """Endpoint /api/reports harus butuh login dan menolak periode ngawur."""

    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)

    def _token(self):
        res = self.client.post("/api/auth/demo", json={})
        if res.status_code != 200:
            self.skipTest("login demo tidak tersedia")
        return res.json()["access_token"]

    def _auth(self):
        return {"Authorization": f"Bearer {self._token()}"}

    def test_preview_requires_auth(self):
        res = self.client.get("/api/reports/preview?months=2026-12")
        self.assertEqual(res.status_code, 401)

    def test_export_requires_auth(self):
        res = self.client.get("/api/reports/export?format=csv&months=2026-12")
        self.assertEqual(res.status_code, 401)

    def test_preview_returns_period_and_summary(self):
        res = self.client.get("/api/reports/preview?months=2026-12", headers=self._auth())
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["period"]["months"], ["2026-12"])
        for key in ("total_income", "total_expense", "balance", "savings_rate"):
            self.assertIn(key, body["summary"])

    def test_export_sets_attachment_filename(self):
        for fmt in ("csv", "xlsx"):
            with self.subTest(fmt=fmt):
                res = self.client.get(
                    f"/api/reports/export?format={fmt}&months=2026-12", headers=self._auth())
                self.assertEqual(res.status_code, 200)
                disp = res.headers["content-disposition"]
                self.assertTrue(disp.startswith("attachment;"))
                self.assertIn(f".{fmt}", disp)
                self.assertIn("filename*=UTF-8''", disp)

    def test_export_xlsx_media_type(self):
        res = self.client.get(
            "/api/reports/export?format=xlsx&months=2026-12", headers=self._auth())
        self.assertIn("spreadsheetml", res.headers["content-type"])

    def test_export_html_inline_for_printing(self):
        res = self.client.get(
            "/api/reports/export?format=html&inline=true&months=2026-12", headers=self._auth())
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.headers["content-disposition"].startswith("inline;"))
        self.assertIn("@page", res.text)

    def test_multimonth_export(self):
        res = self.client.get(
            "/api/reports/export?format=csv&months=2026-10,2026-11,2026-12",
            headers=self._auth())
        self.assertEqual(res.status_code, 200)
        self.assertIn("Okt", res.text + res.content.decode("utf-8-sig", "ignore"))

    def test_unknown_format_is_rejected(self):
        # format divalidasi oleh Query(pattern=...) sebelum handler jalan
        res = self.client.get(
            "/api/reports/export?format=pdf&months=2026-12", headers=self._auth())
        self.assertIn(res.status_code, (400, 422))
        self.assertNotEqual(res.status_code, 200)

    def test_month_thirteen_is_rejected(self):
        res = self.client.get("/api/reports/preview?months=2026-13", headers=self._auth())
        self.assertEqual(res.status_code, 400)

    def test_garbage_month_is_rejected(self):
        res = self.client.get("/api/reports/preview?months=abc", headers=self._auth())
        self.assertEqual(res.status_code, 400)

    def test_too_many_months_is_rejected(self):
        months = ",".join(f"{2020 + i // 12}-{i % 12 + 1:02d}" for i in range(30))
        res = self.client.get(f"/api/reports/preview?months={months}", headers=self._auth())
        self.assertEqual(res.status_code, 400)


class TestScenarioDetailEndpoint(unittest.TestCase):
    """Rincian pos belanja minimal per skenario (dropdown 'ekonomi & dollar')."""

    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)
        res = cls.client.post("/api/auth/demo")
        if res.status_code != 200:
            raise RuntimeError("login demo gagal")
        cls.headers = {"Authorization": f"Bearer {res.json()['access_token']}"}

    def _detail(self, **params):
        res = self.client.get("/api/economy/scenario-detail", headers=self.headers,
                              params=params or {})
        self.assertEqual(res.status_code, 200)
        return res.json()

    def test_public_like_other_economy_endpoints(self):
        """Data makro tidak mengandung data pribadi -> router ekonomi publik."""
        res = self.client.get("/api/economy/scenario-detail")
        self.assertEqual(res.status_code, 200)

    def test_three_scenarios_with_labels(self):
        data = self._detail()
        self.assertEqual([s["key"] for s in data["scenarios"]],
                         ["hemat", "normal", "pesimis"])
        for s in data["scenarios"]:
            self.assertTrue(s["label"])
            self.assertTrue(s["desc"])
            self.assertGreater(s["total"], 0)

    def test_positions_are_detailed_and_sorted(self):
        """Inti fiturnya: warga bisa lihat APA SAJA yang dibeli per skenario."""
        for s in self._detail()["scenarios"]:
            with self.subTest(skenario=s["key"]):
                self.assertGreaterEqual(len(s["positions"]), 5)
                amounts = [p["amount"] for p in s["positions"]]
                self.assertEqual(amounts, sorted(amounts, reverse=True))
                for p in s["positions"]:
                    self.assertTrue(p["label"])
                    self.assertGreater(p["amount"], 0)
                    self.assertIn("essential", p)
                    self.assertIn("kurs_effect", p)
                    self.assertIn("share_pct", p)

    def test_positions_sum_to_scenario_total(self):
        for s in self._detail()["scenarios"]:
            with self.subTest(skenario=s["key"]):
                self.assertAlmostEqual(
                    sum(p["amount"] for p in s["positions"]), s["total"], delta=1)
                self.assertAlmostEqual(
                    s["essential_total"] + s["nonessential_total"], s["total"], delta=1)

    def test_hemat_lebih_murah_dari_pesimis(self):
        data = self._detail()
        by = {s["key"]: s["total"] for s in data["scenarios"]}
        self.assertLess(by["hemat"], by["normal"])
        self.assertLess(by["normal"], by["pesimis"])
        self.assertEqual(data["cheapest"], "hemat")
        self.assertEqual(data["priciest"], "pesimis")

    def test_normal_is_the_reference(self):
        data = self._detail()
        normal = [s for s in data["scenarios"] if s["key"] == "normal"][0]
        self.assertEqual(normal["diff_vs_normal"], 0)
        hemat = [s for s in data["scenarios"] if s["key"] == "hemat"][0]
        self.assertLess(hemat["diff_vs_normal"], 0)
        pesimis = [s for s in data["scenarios"] if s["key"] == "pesimis"][0]
        self.assertGreater(pesimis["diff_vs_normal"], 0)

    def test_more_mouths_cost_more(self):
        total1 = self._detail(household=1)
        total2 = self._detail(household=2)
        for a, b in zip(total1["scenarios"], total2["scenarios"]):
            with self.subTest(skenario=a["key"]):
                self.assertGreater(b["total"], a["total"])

    def test_weaker_rupiah_costs_more(self):
        k20 = self._detail(kurs=20000)
        k16 = self._detail(kurs=16000)
        for a, b in zip(k16["scenarios"], k20["scenarios"]):
            with self.subTest(skenario=a["key"]):
                self.assertGreater(b["total"], a["total"])
                self.assertGreater(b["kurs_effect"], a["kurs_effect"])

    def test_household_out_of_range_rejected(self):
        res = self.client.get("/api/economy/scenario-detail?household=99",
                              headers=self.headers)
        self.assertEqual(res.status_code, 422)


class TestCustomExpenseCategory(unittest.TestCase):
    """Pengeluaran kategori buatan sendiri (iuran, cicilan, dst)."""

    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)
        res = cls.client.post("/api/auth/demo")
        if res.status_code != 200:
            raise RuntimeError("login demo gagal")
        cls.headers = {"Authorization": f"Bearer {res.json()['access_token']}"}

    def test_custom_category_persists_and_reports_verbatim(self):
        payload = {
            "title": "Iuran RT bulan ini",
            "category": "Iuran RT",
            "amount": 50000,
            "date": "2026-12-05",
            "payment_method": "cash",
        }
        res = self.client.post("/api/expenses", json=payload, headers=self.headers)
        self.assertEqual(res.status_code, 201, res.text)
        exp_id = res.json()["id"]
        self.addCleanup(self.client.delete, f"/api/expenses/{exp_id}",
                        headers=self.headers)

        listed = self.client.get("/api/expenses", headers=self.headers).json()
        match = [e for e in listed if e["id"] == exp_id]
        self.assertTrue(match, "pengeluaran iuran tidak tersimpan")
        self.assertEqual(match[0]["category"], "Iuran RT")

        # Laporan harus menampilkan kategori buatan sendiri apa adanya
        from app import report as rp
        rep = rp.build_report(match[0]["user_id"], ["2026-12"])
        cats = {c["label"]: c["total"] for c in rep["categories"]}
        self.assertIn("Iuran RT", cats)
        self.assertEqual(cats["Iuran RT"], 50000)

    def test_unknown_category_still_accepted_by_api(self):
        """API menerima string kategori apa pun -- batasannya hanya di UI lama."""
        payload = {"title": "Cicilan motor", "category": "Cicilan Motor",
                   "amount": 350000, "date": "2026-12-05"}
        res = self.client.post("/api/expenses", json=payload, headers=self.headers)
        self.assertEqual(res.status_code, 201, res.text)
        exp_id = res.json()["id"]
        self.addCleanup(self.client.delete, f"/api/expenses/{exp_id}",
                        headers=self.headers)
        listed = self.client.get("/api/expenses", headers=self.headers).json()
        self.assertTrue(any(e["id"] == exp_id and e["category"] == "Cicilan Motor"
                            for e in listed))


class TestBudgetSave(unittest.TestCase):
    """Halaman 'Alokasi Anggaran Bulanan per Kategori' harus bisa disimpan.

    Bug lama: tabel budgets versi pra-multi-user punya UNIQUE(category,
    month_year) tanpa user_id, sehingga upsert ON CONFLICT(user_id, ...)
    tidak cocok dan setiap POST /api/budgets gagal 500 -- tombol simpan
    terlihat mati.
    """

    @classmethod
    def setUpClass(cls):
        init_db()
        cls.client = TestClient(app)
        cls.h = {"Authorization": f"Bearer {cls.client.post('/api/auth/demo').json()['access_token']}"}

    def _month(self):
        from datetime import date
        return date.today().strftime("%Y-%m")

    def _ids(self, category):
        return [b["id"] for b in self.client.get(
            f"/api/budgets?month={self._month()}", headers=self.h).json()
            if b["category"] == category]

    def test_save_budget_persists(self):
        res = self.client.post("/api/budgets", headers=self.h, json={
            "category": "Kesehatan", "monthly_limit": 300000,
            "month_year": self._month()})
        self.assertEqual(res.status_code, 201, res.text)
        self.addCleanup(self.client.delete, f"/api/budgets/{res.json()['id']}",
                        headers=self.h)
        saved = [b for b in self.client.get(
            f"/api/budgets?month={self._month()}", headers=self.h).json()
            if b["category"] == "Kesehatan"]
        self.assertTrue(saved, "anggaran tidak muncul setelah disimpan")

    def test_upsert_updates_instead_of_duplicating(self):
        payload = {"category": "Transportasi", "monthly_limit": 600000,
                   "month_year": self._month()}
        self.client.post("/api/budgets", headers=self.h, json=payload)
        payload["monthly_limit"] = 750000
        res = self.client.post("/api/budgets", headers=self.h, json=payload)
        self.assertEqual(res.status_code, 201, res.text)
        ids = self._ids("Transportasi")
        self.addCleanup(self.client.delete, f"/api/budgets/{ids[0]}", headers=self.h)
        self.assertEqual(len(ids), 1, "upsert menduplikasi baris")
        row = [b for b in self.client.get(
            f"/api/budgets?month={self._month()}", headers=self.h).json()
            if b["id"] == ids[0]][0]
        self.assertEqual(row["monthly_limit"], 750000)

    def test_users_do_not_clobber_each_others_budget(self):
        """UNIQUE lama (tanpa user_id) membuat anggaran user lain tertimpa."""
        month = self._month()
        res1 = self.client.post("/api/budgets", headers=self.h, json={
            "category": "Kesehatan", "monthly_limit": 250000, "month_year": month})
        self.addCleanup(self.client.delete,
                        f"/api/budgets/{res1.json()['id']}", headers=self.h)

        reg = self.client.post("/api/auth/register", json={
            "name": "Penguji Dua", "email": f"tes{int(time.time())}@contoh.id",
            "username": f"tesanggaran{int(time.time())}", "password": "rahasia123"})
        if reg.status_code not in (200, 201):
            self.skipTest(f"registrasi tidak tersedia ({reg.status_code})")
        h2 = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        res2 = self.client.post("/api/budgets", headers=h2, json={
            "category": "Kesehatan", "monthly_limit": 900000, "month_year": month})
        self.assertEqual(res2.status_code, 201, res2.text)
        self.addCleanup(self.client.delete,
                        f"/api/budgets/{res2.json()['id']}", headers=h2)

        mine = [b for b in self.client.get(
            f"/api/budgets?month={month}", headers=self.h).json()
            if b["category"] == "Kesehatan"]
        self.assertEqual(len(mine), 1, "anggaran user lain menimpa punya sendiri")
        self.assertEqual(mine[0]["monthly_limit"], 250000)

    def test_invalid_month_rejected(self):
        for bad in ("2026-13", "2026-00", "abc", "2026"):
            with self.subTest(month=bad):
                res = self.client.post("/api/budgets", headers=self.h, json={
                    "category": "Kesehatan", "monthly_limit": 100000,
                    "month_year": bad})
                self.assertEqual(res.status_code, 422)

    def test_non_positive_limit_rejected(self):
        for bad in (0, -5000):
            with self.subTest(limit=bad):
                res = self.client.post("/api/budgets", headers=self.h, json={
                    "category": "Kesehatan", "monthly_limit": bad,
                    "month_year": self._month()})
                self.assertEqual(res.status_code, 422)


class TestBudgetsMigration(unittest.TestCase):
    """Migrasi tabel budgets lama: constraint unik harus ikut diperbaiki."""

    def test_old_table_rebuilt_with_user_in_unique_key(self):
        import sqlite3
        import tempfile
        from pathlib import Path
        from app.database import _budgets_has_user_unique, _migrate_budgets_unique

        # Windows kadang menahan pegangan file DB baru-detik ini (pemindaian
        # antivirus), jadi pembersihan temp tidak boleh menggagalkan tes.
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            db = Path(tmp) / "old.db"
            conn = sqlite3.connect(db)
            cur = conn.cursor()
            cur.execute("""
                CREATE TABLE budgets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    category TEXT NOT NULL,
                    monthly_limit REAL NOT NULL,
                    month_year TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(category, month_year)
                );""")
            cur.execute("INSERT INTO budgets (category, monthly_limit, month_year) "
                        "VALUES ('Transportasi', 500000, '2026-12')")
            conn.commit()

            self.assertFalse(_budgets_has_user_unique(cur))
            _migrate_budgets_unique(cur)
            conn.commit()

            self.assertTrue(_budgets_has_user_unique(cur))
            rows = cur.execute(
                "SELECT user_id, category, monthly_limit, month_year FROM budgets"
            ).fetchall()
            self.assertEqual(rows, [(1, "Transportasi", 500000.0, "2026-12")])
            cur.close()
            conn.close()

    def test_migrate_skips_new_schema(self):
        import sqlite3
        import tempfile
        from pathlib import Path
        from app.database import _migrate_budgets_unique, _budgets_has_user_unique

        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            conn = sqlite3.connect(Path(tmp) / "new.db")
            cur = conn.cursor()
            cur.execute("""
                CREATE TABLE budgets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL DEFAULT 1,
                    category TEXT NOT NULL,
                    monthly_limit REAL NOT NULL,
                    month_year TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(user_id, category, month_year)
                );""")
            self.assertTrue(_budgets_has_user_unique(cur))
            _migrate_budgets_unique(cur)  # tidak boleh mengubah apa pun
            self.assertTrue(_budgets_has_user_unique(cur))
            cur.close()
            conn.close()


class TestFuelPrices(unittest.TestCase):
    """Harga BBM live dari API resmi MyPertamina (tanpa jaringan di tes)."""

    @classmethod
    def setUpClass(cls):
        from app import fuel_prices as fp
        cls.fp = fp

    def test_parse_price_variants(self):
        self.assertEqual(self.fp._parse_price("Rp 10.000"), 10000)
        self.assertEqual(self.fp._parse_price("15950"), 15950)
        self.assertIsNone(self.fp._parse_price("0"))
        self.assertIsNone(self.fp._parse_price(None))
        self.assertIsNone(self.fp._parse_price(""))

    def test_parse_payload_extracts_provinces(self):
        payload = {"status": "success", "data": {"total": 2, "data": [
            {"province": "Prov. Aceh", "list_price": [
                {"product": "PERTALITE", "price": "Rp 10.000",
                 "updatedDate": "2026-09-02T00:01:00.000Z"}]},
            {"province": "Prov. Jawa Tengah", "list_price": [
                {"product": "PERTAMAX", "price": "15950",
                 "updatedDate": "2026-12-04T00:01:00.000Z"},
                {"product": "DEXLITE", "price": "0", "updatedDate": None}]},
        ]}}
        regions = self.fp.parse_price_payload(payload)
        self.assertEqual(set(regions), {"Prov. Aceh", "Prov. Jawa Tengah"})
        self.assertEqual(regions["Prov. Jawa Tengah"]["PERTAMAX"]["price"], 15950)
        # harga nol berarti belum tersedia, bukan gratis
        self.assertIsNone(regions["Prov. Jawa Tengah"]["DEXLITE"]["price"])
        self.assertEqual(regions["Prov. Aceh"]["PERTALITE"]["updated"], "2026-09-02")

    def test_overlay_maps_catalog_names_and_skips_empty(self):
        self.fp._state.update({
            "ok": True,
            "data": {"Prov. Jawa Tengah": {
                "PERTALITE": {"price": 10000, "updated": "2026-12-04"},
                "PERTAMAX": {"price": 15950, "updated": "2026-12-04"},
                "DEXLITE": {"price": None, "updated": "2026-12-04"},
            }},
            "fetched_at": 1.0,  # sudah basi -> ditandai stale
        })
        self.addCleanup(self.fp.reset_cache)
        out = self.fp.overlay()
        self.assertEqual(out["BBM Pertamax (RON 92)"]["price"], 15950)
        self.assertEqual(out["BBM Pertalite (RON 90)"]["price"], 10000)
        self.assertNotIn("BBM Dexlite (CN 51)", out)
        self.assertTrue(out["BBM Pertamax (RON 92)"]["stale"])

    def test_overlay_is_empty_when_cache_cold(self):
        self.fp.reset_cache()
        self.addCleanup(self.fp.reset_cache)
        self.assertEqual(self.fp.overlay(), {})

    def test_fallback_when_api_unreachable(self):
        """Jaringan gagal -> angka terverifikasi, tapi jujur ditandai stale."""
        self.fp.reset_cache()
        self.addCleanup(self.fp.reset_cache)
        dead = "http://127.0.0.1:1/tidak-ada"
        with mock.patch.object(self.fp, "CHECK_URL", dead), \
             mock.patch.object(self.fp, "PRICE_URL", dead), \
             mock.patch.object(self.fp, "PRICE_V2_URL", dead):
            res = self.fp.get_province("Jawa Tengah", force=True)
        self.assertFalse(res["ok"])
        self.assertTrue(res["stale"])
        self.assertEqual(res["fuels"]["PERTAMAX"]["price"], 15950)
        self.assertEqual(res["fuels"]["PERTALITE"]["price"], 10000)

    def test_province_match_is_fuzzy(self):
        """'Jawa Tengah' harus menemukan 'Prov. Jawa Tengah' di API."""
        self.fp._state.update({
            "ok": True,
            "data": {"Prov. Jawa Tengah": {"PERTAMAX": {"price": 15950, "updated": "2026-12-04"}}},
            "fetched_at": 10.0,
        })
        self.addCleanup(self.fp.reset_cache)
        res = self.fp.get_province("Jawa Tengah")
        self.assertEqual(res["province"], "Prov. Jawa Tengah")
        self.assertFalse(res["stale"])  # fetched_at 10.0 < TTL 21600
        self.assertEqual(res["fuels"]["PERTAMAX"]["price"], 15950)

    def test_fuel_endpoint_returns_live_shape(self):
        client = TestClient(app)
        self.fp._state.update({
            "ok": True,
            "data": {"Prov. Jawa Tengah": {"PERTALITE": {"price": 10000, "updated": "2026-12-04"}}},
            "fetched_at": 10.0,
        })
        self.addCleanup(self.fp.reset_cache)
        res = client.get("/api/prices/fuel")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["ok"])
        self.assertEqual(body["fuels"]["PERTALITE"]["price"], 10000)

    def test_prices_catalog_overlaid_with_live_fuel(self):
        """GET /api/prices harus menimpa baris BBM dengan harga live."""
        client = TestClient(app)
        tok = client.post("/api/auth/demo").json()["access_token"]
        self.fp._state.update({
            "ok": True,
            "data": {"Prov. Jawa Tengah": {
                "PERTALITE": {"price": 10000, "updated": "2026-12-04"},
                "PERTAMAX": {"price": 15950, "updated": "2026-12-04"},
            }},
            "fetched_at": 10.0,
        })
        self.addCleanup(self.fp.reset_cache)
        rows = client.get("/api/prices",
                          headers={"Authorization": f"Bearer {tok}"}).json()
        by_name = {r["name"]: r for r in rows}
        pertamax = by_name.get("BBM Pertamax (RON 92)")
        self.assertIsNotNone(pertamax)
        self.assertEqual(pertamax["standard_price"], 15950.0)
        self.assertTrue(pertamax["fuel_live"])
        self.assertIn("MyPertamina", pertamax["notes"])
        # baris buatan pengguna tidak boleh ikut tertimpa
        custom = [r for r in rows if r.get("is_custom")]
        for row in custom:
            self.assertNotIn("fuel_live", row)


if __name__ == "__main__":
    unittest.main()
