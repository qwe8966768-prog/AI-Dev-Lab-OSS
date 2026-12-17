import unittest
from decimal import Decimal
from usage_ledger import UsageLedger
from cost_estimate import Rate, estimate

class CostTests(unittest.TestCase):
    def setUp(self):
        self.ledger = UsageLedger()

    def test_exact(self):
        self.ledger.record("local", "succeeded", 1000, 2000)
        self.assertEqual(estimate(self.ledger, {"local":Rate("1.5","3")}).known_usd, Decimal("0.0075"))

    def test_missing(self):
        self.ledger.record("local", "succeeded", 1, 2)
        result = estimate(self.ledger, {})
        self.assertFalse(result.complete)
        self.assertEqual(result.missing_rates, ("local",))

    def test_unknown(self):
        self.ledger.record("local", "failed")
        self.assertFalse(estimate(self.ledger, {"local":Rate("1","2")}).complete)

    def test_free(self):
        self.ledger.record("local", "succeeded", 1, 2)
        result = estimate(self.ledger, {"local":Rate("0","0")})
        self.assertTrue(result.complete)
        self.assertEqual(result.known_usd, 0)

    def test_unavailable(self):
        self.ledger.record("local", "unavailable")
        self.assertTrue(estimate(self.ledger, {}).complete)

    def test_invalid_rates(self):
        for value in ("NaN","Infinity","-1","1e3",1.5):
            with self.assertRaises(ValueError):
                Rate(value,"0")

    def test_multiple(self):
        self.ledger.record("a","succeeded",1000000,0)
        self.ledger.record("b","succeeded",0,1000000)
        self.assertEqual(estimate(self.ledger, {"a":Rate("1","0"),"b":Rate("0","2")}).known_usd, 3)
