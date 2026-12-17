import unittest
from usage_ledger import UsageLedger
from output_budget import OutputBudget, BudgetExceeded
from provider import Request, Message, Response, ScriptedProvider, ProviderUnavailable
from provider_registry import ProviderRegistry, ProviderSpec
from role_router import RoleRouter

class UsageTests(unittest.TestCase):
    def test_known_and_unknown(self):
        ledger = UsageLedger()
        ledger.record("local", "succeeded", 12, 0)
        ledger.record("local", "succeeded", None, 5)
        row = ledger.snapshot()["local"]
        self.assertEqual((row.attempts, row.input_tokens, row.output_tokens, row.unknown_input, row.unknown_output), (2,12,5,1,0))

    def test_failure(self):
        ledger = UsageLedger()
        ledger.record("local", "failed")
        ledger.record("local", "unavailable")
        row = ledger.snapshot()["local"]
        self.assertEqual((row.failed,row.unavailable,row.unknown_input,row.unknown_output),(1,1,1,1))

    def test_invalid(self):
        ledger = UsageLedger()
        with self.assertRaises(ValueError):
            ledger.record("local", "succeeded", True)
        self.assertEqual(ledger.snapshot(), {})

    def test_snapshot_isolated(self):
        ledger = UsageLedger()
        ledger.record("local", "succeeded", 1, 2)
        ledger.snapshot().clear()
        self.assertEqual(ledger.snapshot()["local"].attempts, 1)

    def test_router(self):
        ledger = UsageLedger()
        registry = ProviderRegistry()
        registry.register(ProviderSpec("local", frozenset({"code"}), external=False), ScriptedProvider([Response("draft", 12, 5)]))
        router = RoleRouter(registry, usage=ledger, budget=OutputBudget(100))
        request = Request((Message("user","task"),), 100)
        router.dispatch("developer", request)
        with self.assertRaises(BudgetExceeded):
            router.dispatch("developer", request)
        self.assertEqual(ledger.snapshot()["local"].attempts, 1)

    def test_fallback_counted(self):
        ledger = UsageLedger()
        registry = ProviderRegistry()
        registry.register(ProviderSpec("first", frozenset({"code"}), 0, False), ScriptedProvider([]))
        registry.register(ProviderSpec("second", frozenset({"code"}), 1, False), ScriptedProvider([Response("draft", 1, 2)]))
        RoleRouter(registry, usage=ledger).dispatch("developer", Request((Message("user","task"),)), max_attempts=2)
        self.assertEqual(ledger.snapshot()["first"].unavailable, 1)
        self.assertEqual(ledger.snapshot()["second"].succeeded, 1)
