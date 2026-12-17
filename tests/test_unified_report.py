import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from decimal import Decimal
from unified_budget import UnifiedBudget
from unified_report import report
from cost_estimate import Rate

class UnifiedReportTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.b=UnifiedBudget.initialize(Path(tmp.name)/"b.db",100,{"local":100})

    def test_historical_rates(self):
        for rate in ("1","2"):
            key=self.b.reserve("local",10,rate=Rate(rate,rate))
            self.b.settle(key,5,status="succeeded",input_tokens=5)
        r=report(self.b)
        self.assertEqual(Decimal(r["known_usd"]),Decimal("0.00003"))
        self.assertTrue(r["complete"])

    def test_unknown_and_pending(self):
        key=self.b.reserve("local",10,rate=Rate("1","1"))
        self.b.settle(key,status="succeeded",input_tokens=5)
        self.b.reserve("local",10)
        r=report(self.b)
        self.assertEqual((r["charged_output"],r["reported_output"],r["incomplete"],r["unresolved"]),(10,0,2,1))
        self.assertEqual(Decimal(r["known_usd"]),Decimal("0.000005"))

    def test_manual_not_billing(self):
        key=self.b.reserve("local",10,rate=Rate("1","1"))
        self.b.reconcile(key,worker_stopped=True)
        self.assertFalse(report(self.b)["complete"])

    def test_unavailable(self):
        key=self.b.reserve("local",10)
        self.b.settle(key,0,status="unavailable",input_tokens=0)
        self.assertTrue(report(self.b)["complete"])
