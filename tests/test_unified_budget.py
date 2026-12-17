import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unified_budget import UnifiedBudget
from output_budget import BudgetExceeded

class UnifiedBudgetTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"unified.db"
        self.b=UnifiedBudget.initialize(self.path,100,{"a":80,"b":80})

    def test_atomic_reservation(self):
        key=self.b.reserve("a",70)
        self.assertEqual(self.b.remaining("a"),(30,10))
        self.assertEqual(self.b.remaining("b"),(30,80))
        self.b.settle(key,20)
        self.assertEqual(self.b.remaining("a"),(80,60))

    def test_denial_no_mutation(self):
        self.b.reserve("a",70)
        with self.assertRaises(BudgetExceeded):
            self.b.reserve("b",31)
        with self.assertRaises(BudgetExceeded):
            self.b.reserve("a",11)
        self.assertEqual(len(self.b.unresolved()),1)

    def test_restart(self):
        key=self.b.reserve("a",70)
        reopened=UnifiedBudget(self.path)
        self.assertEqual(reopened.unresolved(),((key,"a",70),))
        reopened.reconcile(key,worker_stopped=True)
        self.assertEqual(reopened.remaining("a"),(30,10))
        with self.assertRaises(ValueError):
            reopened.settle(key,0)

    def test_unknown_provider(self):
        with self.assertRaises(ValueError):
            self.b.reserve("unknown",1)
        self.assertEqual(self.b.unresolved(),())

    def test_overage(self):
        key=self.b.reserve("a",20)
        self.b.settle(key,110)
        self.assertEqual(self.b.remaining("b"),(-10,80))
