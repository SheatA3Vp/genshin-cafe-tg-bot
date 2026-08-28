import unittest

from monitor import GenshinCafeMonitor, calculate_new_slots


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.monitor = GenshinCafeMonitor("https://example.com", timeout_seconds=5)

    def test_extract_slots_from_json_uses_availability_flag(self):
        payload = {
            "slots": [
                {"date": "2026-09-15", "time": "18:30", "available": True},
                {"date": "2026-09-15", "time": "19:00", "available": False},
            ]
        }

        slots = self.monitor._extract_slots_from_json(payload)

        self.assertEqual({slot.key for slot in slots}, {"2026-09-15 18:30"})

    def test_calculate_new_slots_detects_reappeared_slot(self):
        previous = {"2026-09-15 18:30"}
        current = {
            self.monitor._build_slot("2026-09-15", "19:00"),
        }
        current = {slot for slot in current if slot is not None}

        first_new = calculate_new_slots(previous, current)
        self.assertEqual({slot.key for slot in first_new}, {"2026-09-15 19:00"})

        previous = set()
        reappeared = {
            self.monitor._build_slot("2026-09-15", "18:30"),
        }
        reappeared = {slot for slot in reappeared if slot is not None}

        second_new = calculate_new_slots(previous, reappeared)
        self.assertEqual({slot.key for slot in second_new}, {"2026-09-15 18:30"})


if __name__ == "__main__":
    unittest.main()
