import tempfile
import unittest
from pathlib import Path
from decimal import Decimal
from cost_estimate import Rate
from durable_usage import initialize,record,read_events,historical_estimates

class DurableUsageTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"usage.db"
        initialize(self.path)

    def test_duplicate(self):
        self.assertTrue(record(self.path,"a","local","succeeded",1,2))
        self.assertFalse(record(self.path,"a","local","succeeded",1,2))
        self.assertEqual(len(read_events(self.path)),1)

    def test_conflict(self):
        record(self.path,"a","local","succeeded",1,2)
        with self.assertRaises(ValueError):
            record(self.path,"a","local","succeeded",1,3)

    def test_historical_rates(self):
        record(self.path,"a","local","succeeded",1000000,0,rate=Rate("1","0"))
        record(self.path,"b","local","succeeded",1000000,0,rate=Rate("2","0"))
        rows=historical_estimates(self.path)
        self.assertEqual(rows["a"].known_usd,Decimal("1"))
        self.assertEqual(rows["b"].known_usd,Decimal("2"))

    def test_unknown(self):
        record(self.path,"a","local","failed")
        self.assertFalse(historical_estimates(self.path)["a"].complete)

    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):
            initialize(self.path)

    def test_missing(self):
        path=self.path.with_name("missing.db")
        with self.assertRaises(Exception):
            read_events(path)
        self.assertFalse(path.exists())
