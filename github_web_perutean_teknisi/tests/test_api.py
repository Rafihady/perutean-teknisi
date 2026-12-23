import csv
import io
import unittest

from fastapi.testclient import TestClient

from main import app


class FullStackWebTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.client.post("/api/tickets/load-sample")

    def test_frontend_and_health(self):
        r_home = self.client.get("/")
        self.assertEqual(r_home.status_code, 200)
        self.assertIn("Pembagian Tugas", r_home.text)

        r_css = self.client.get("/static/styles.css")
        self.assertEqual(r_css.status_code, 200)

        r_js = self.client.get("/static/app.js")
        self.assertEqual(r_js.status_code, 200)

        r_eng = self.client.get("/static/browser_engine.js")
        self.assertEqual(r_eng.status_code, 200)

        r_health = self.client.get("/health")
        self.assertEqual(r_health.status_code, 200)
        self.assertEqual(r_health.json()["tickets_loaded"], 15)

    def test_manual_and_bulk_input(self):
        r_clr = self.client.post("/api/tickets/clear")
        self.assertEqual(r_clr.status_code, 200)
        self.assertEqual(r_clr.json()["total_tickets"], 0)

        r_add = self.client.post(
            "/api/tickets/add",
            json={
                "id_tiket": "WO-UJI-01",
                "titik_distribusi": "ODP-UJI-01",
                "alamat": "Jl. Simulasi No. 1 Bandung",
                "latitude": -6.912,
                "longitude": 107.651,
            },
        )
        self.assertEqual(r_add.status_code, 200)
        self.assertEqual(r_add.json()["total_tickets"], 1)

        r_bulk = self.client.post(
            "/api/tickets/bulk",
            json={
                "raw_text": (
                    "WO-UJI-02;ODP-UJI-02;Jl. Simulasi No. 2;-6.918;107.661\n"
                    "WO-UJI-03;ODP-UJI-03;Jl. Simulasi No. 3;-6.925;107.648"
                )
            },
        )
        self.assertEqual(r_bulk.status_code, 200)
        self.assertEqual(r_bulk.json()["added_count"], 2)
        self.assertEqual(r_bulk.json()["total_tickets"], 3)

    def test_routing_and_export(self):
        r_route = self.client.post(
            "/api/route",
            json={
                "k": 5,
                "depot_lat": -6.9140,
                "depot_lon": 107.6550,
                "tech_names": ["Andi", "Budi", "Candra", "Dedi", "Eka"],
            },
        )
        self.assertEqual(r_route.status_code, 200)
        body = r_route.json()
        self.assertEqual(body["summary"]["total_tickets"], 15)
        self.assertEqual(body["summary"]["k"], 5)
        for route in body["routes"]:
            self.assertEqual(route["ticket_count"], 3)
            self.assertIn("https://www.google.com/maps?q=", route["wa_message"])

        r_csv = self.client.get("/api/export/csv")
        self.assertEqual(r_csv.status_code, 200)
        rows = list(csv.reader(io.StringIO(r_csv.text)))
        self.assertEqual(len(rows), 16)

        r_json = self.client.get("/api/export/json?tech_id=1")
        self.assertEqual(r_json.status_code, 200)
        self.assertEqual(r_json.json()["routes"][0]["tech_name"], "Andi")


if __name__ == "__main__":
    unittest.main()
