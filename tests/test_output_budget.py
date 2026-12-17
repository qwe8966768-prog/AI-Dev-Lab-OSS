import unittest
from output_budget import OutputBudget, BudgetExceeded

class BudgetTests(unittest.TestCase):
    def test_reservation(self):
        b = OutputBudget(100)
        b.reserve(60)
        self.assertEqual(b.snapshot().remaining, 40)
        with self.assertRaises(BudgetExceeded):
            b.reserve(41)

    def test_settle_known(self):
        b = OutputBudget(100)
        key = b.reserve(60)
        self.assertEqual(b.settle(key, 20).remaining, 80)

    def test_unknown_charged(self):
        b = OutputBudget(100)
        self.assertEqual(b.settle(b.reserve(60)).charged, 60)

    def test_duplicate_settlement(self):
        b = OutputBudget(100)
        key = b.reserve(20)
        b.settle(key)
        with self.assertRaises(ValueError):
            b.settle(key)

    def test_overage(self):
        b = OutputBudget(100)
        self.assertEqual(b.settle(b.reserve(80), 120).remaining, -20)
        with self.assertRaises(BudgetExceeded):
            b.reserve(1)

    def test_invalid_usage_preserves_reservation(self):
        b = OutputBudget(100)
        key = b.reserve(20)
        with self.assertRaises(ValueError):
            b.settle(key, True)
        self.assertEqual(b.snapshot().reserved, 20)

    def test_invalid_limits(self):
        for n in (0, True, -1):
            with self.assertRaises(ValueError):
                OutputBudget(n)
