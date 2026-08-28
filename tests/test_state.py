import json
import tempfile
import unittest
from pathlib import Path

from state import BotState, StateStore


class StateStoreTests(unittest.TestCase):
    def test_state_is_saved_and_loaded(self):
        with tempfile.TemporaryDirectory() as tmp_dir:
            path = Path(tmp_dir) / "state.json"
            store = StateStore(path)
            state = BotState(subscribers={123}, previous_slots={"2026-09-15 18:30"})

            store.save(state)
            loaded = store.load()

            self.assertEqual(loaded.subscribers, {123})
            self.assertEqual(loaded.previous_slots, {"2026-09-15 18:30"})

            payload = json.loads(path.read_text(encoding="utf-8"))
            self.assertIn("subscribers", payload)
            self.assertIn("previous_slots", payload)


if __name__ == "__main__":
    unittest.main()
