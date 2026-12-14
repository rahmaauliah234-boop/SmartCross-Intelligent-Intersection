import os
import tempfile
import unittest
from unittest.mock import patch
import main
from smart_computing.traffic_control import TrafficController

class ApiTests(unittest.TestCase):
    def setUp(self):
        main.traffic = TrafficController()
        main.last_history = None
        main.data_sistem["log_riwayat"] = []
        self.client = main.app.test_client()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        os.chdir(self.tmp.name)

    def test_both_payloads_dashboard_and_disconnect(self):
        with patch("main.time.monotonic", return_value=0):
            response = self.client.post("/api/readings", json={"sensor": [{"vehicle_count": 3}, {"vehicle_count": 8}]})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json["fase"], "MERAH_KEDUA")
            status = self.client.get("/api/live_data").json
            self.assertEqual(status["sensor"][1]["vehicle_count"], 8)
            self.assertTrue(status["esp32_online"])
        with patch("main.time.monotonic", return_value=2):
            response = self.client.post("/api/readings", json={"lane_a":{"count":5,"ir_raw":0},"lane_b":{"count":2,"ir_raw":1},"fase_aktual":"MERAH_KEDUA"})
            self.assertEqual(response.json["fase"], "HIJAU_A")
            status = self.client.get("/api/live_data").json
            self.assertEqual(status["sensor"][0]["vehicle_count"], 5)
            self.assertEqual(status["sensor"][0]["ir_raw"], 0)
            self.assertEqual(status["fase_esp32"], "MERAH_KEDUA")
        with patch("main.time.monotonic", return_value=7):
            status = self.client.get("/api/live_data").json
            self.assertFalse(status["esp32_online"])
            self.assertIsNone(status["fase"])
        self.assertEqual(self.client.post("/api/readings", json={}).status_code,400)
        self.assertEqual(self.client.get("/").status_code,200)
        csv = self.client.get("/api/history?export=csv")
        self.assertEqual(csv.status_code, 200)
        self.assertIn(b"count_a", csv.data)
        self.assertTrue(os.path.isfile("log_sensor_revisi.csv"))

if __name__ == "__main__":
    unittest.main()
