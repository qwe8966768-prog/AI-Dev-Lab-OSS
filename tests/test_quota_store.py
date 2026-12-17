import tempfile
import unittest
from pathlib import Path
from quota_store import QuotaStore
from quota_observation import QuotaObservation,quota_state

class QuotaStoreTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"quota.sqlite"
        self.store=QuotaStore.initialize(self.path)
    def test_restart(self):
        o=QuotaObservation("a",100,70)
        self.assertTrue(self.store.put(o))
        self.assertEqual(QuotaStore(self.path).get("a"),o)
        self.assertEqual(quota_state(QuotaStore(self.path).get("a"),now=401),"stale")
    def test_stale_and_conflict(self):
        o=QuotaObservation("a",100,70)
        self.store.put(o)
        self.assertFalse(self.store.put(o))
        for bad in (QuotaObservation("a",99,99),QuotaObservation("a",100,99)):
            with self.assertRaises(ValueError):
                self.store.put(bad)
        self.assertEqual(self.store.get("a"),o)
    def test_unknown_replaces(self):
        self.store.put(QuotaObservation("a",100,70))
        self.store.put(QuotaObservation("a",101,None))
        self.assertIsNone(self.store.get("a").remaining_percent)
        self.assertIsNone(self.store.get("b"))
    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):
            QuotaStore.initialize(self.path)
    def test_missing(self):
        p=self.path.with_name("missing.sqlite")
        with self.assertRaises(FileNotFoundError):
            QuotaStore(p)
        self.assertFalse(p.exists())
