import tempfile
import unittest
from pathlib import Path

try:
    from bot import Store
except ImportError:  # pragma: no cover - contributors without bot deps
    Store = None


@unittest.skipUnless(Store is not None, "deltabot-cli/deltachat2 are not installed")
class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "state.json"
        self.store = Store(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_defaults_are_per_chat(self):
        self.assertEqual(len(self.store.targets(1)), 3)
        self.assertEqual(len(self.store.targets(2)), 3)

    def test_persists_targets(self):
        self.store.set_targets(7, ["https://example.com/"])
        reloaded = Store(self.path)
        self.assertEqual(reloaded.targets(7), ["https://example.com/"])

    def test_survives_corrupt_json(self):
        self.path.write_text("{not json", encoding="utf-8")
        store = Store(self.path)
        self.assertEqual(len(store.targets(3)), 3)


if __name__ == "__main__":
    unittest.main()
