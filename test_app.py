import unittest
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

if __name__ == "__main__":
    unittest.main()
