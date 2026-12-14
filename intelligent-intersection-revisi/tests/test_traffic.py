import unittest
from smart_computing.traffic_control import TrafficController, parse_readings

class TrafficTests(unittest.TestCase):
    def test_both_json_formats(self):
        a = parse_readings({"lane_a": {"count": 7, "ir_raw": 0}, "lane_b": {"count": 4}})
        b = parse_readings({"sensor": [{"vehicle_count": 7, "ir_raw": 0}, {"vehicle_count": 4}]})
        self.assertEqual(a, b)
        self.assertEqual(a[0]["vehicle_count"], 7)
    def test_invalid_not_silent_zero(self):
        for data in ({}, {"lane_a": {"count": 1}}, {"sensor": [{"vehicle_count": 1}, {}]}, {"lane_a": {"count": -1}, "lane_b": {"count": 0}}):
            with self.assertRaises(ValueError):
                parse_readings(data)
    def test_sequence_and_duration(self):
        c = TrafficController()
        observed = []
        for t in range(51):
            p = c.update(t, 10, 15)
            if not observed or p != observed[-1][1]:
                observed.append((t, p))
        self.assertEqual(observed[:7], [(0,"MERAH_KEDUA"), (2,"HIJAU_A"), (12,"KUNING_A"), (15,"MERAH_KEDUA"), (17,"HIJAU_B"), (32,"KUNING_B"), (35,"MERAH_KEDUA")])
    def test_online_and_resync(self):
        c = TrafficController()
        c.update(0, 10, 10)
        self.assertEqual(c.update(2, 10, 10), "HIJAU_A")
        self.assertFalse(c.online(7))
        self.assertEqual(c.update(7, 10, 10), "MERAH_KEDUA")
        self.assertEqual(c.update(9, 10, 10), "HIJAU_A")
        self.assertEqual(c.update(10, 10, 10, resync=True), "MERAH_KEDUA")

if __name__ == "__main__":
    unittest.main()
