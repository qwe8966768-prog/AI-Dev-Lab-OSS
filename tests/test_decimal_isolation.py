import unittest
from decimal import Decimal, localcontext
from usage_ledger import UsageLedger
from cost_estimate import Rate, estimate
from durable_usage import initialize, record
from resource_report import report
from tempfile import TemporaryDirectory
from pathlib import Path

class DecimalIsolationTests(unittest.TestCase):
    def test_estimate_context(self):
        ledger=UsageLedger()
        ledger.record("local","succeeded",1,0)
        with localcontext() as ctx:
            ctx.Emin=-2
            ctx.Emax=2
            self.assertEqual(estimate(ledger,{"local":Rate("0.000000001","0")}).known_usd,Decimal("0.000000000000001"))

    def test_report_context(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"usage.db"
            initialize(path)
            record(path,"a","local","succeeded",1000000,0,rate=Rate("999999999","0"))
            with localcontext() as ctx:
                ctx.Emax=2
                self.assertEqual(Decimal(report(path)["known_usd"]),Decimal("999999999"))
