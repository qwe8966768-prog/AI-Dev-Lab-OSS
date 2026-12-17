import unittest
from output_budget import OutputBudget, BudgetExceeded
from provider import Message, Request, Response, complete, ProviderUnavailable, ProviderError, InvalidResponse
from provider_registry import ProviderRegistry, ProviderSpec
from role_router import RoleRouter
from collaboration import collaborate

class Adapter:
    def __init__(self, result):
        self.result = result
        self.calls = 0

    def complete(self, request):
        self.calls += 1
        if isinstance(self.result, Exception):
            raise self.result
        return self.result

class BudgetDispatchTests(unittest.TestCase):
    def setUp(self):
        self.request = Request((Message("user", "task"),), 100)
        self.budget = OutputBudget(150)

    def test_reject_before_call(self):
        adapter = Adapter(Response("draft"))
        self.budget.reserve(100)
        with self.assertRaises(BudgetExceeded):
            complete(adapter, self.request, budget=self.budget)
        self.assertEqual(adapter.calls, 0)

    def test_known_usage(self):
        complete(Adapter(Response("draft", output_tokens=30)), self.request, budget=self.budget)
        self.assertEqual(self.budget.snapshot().charged, 30)

    def test_unknown_usage(self):
        complete(Adapter(Response("draft")), self.request, budget=self.budget)
        self.assertEqual(self.budget.snapshot().charged, 100)

    def test_unavailable(self):
        with self.assertRaises(ProviderUnavailable):
            complete(Adapter(ProviderUnavailable()), self.request, budget=self.budget)
        self.assertEqual(self.budget.snapshot().remaining, 150)

    def test_ambiguous_failure(self):
        with self.assertRaises(ProviderError):
            complete(Adapter(RuntimeError()), self.request, budget=self.budget)
        self.assertEqual(self.budget.snapshot().charged, 100)

    def test_overage(self):
        with self.assertRaises(InvalidResponse):
            complete(Adapter(Response("draft", output_tokens=200)), self.request, budget=self.budget)
        self.assertEqual(self.budget.snapshot().remaining, -50)

    def test_collaboration_stops(self):
        registry = ProviderRegistry()
        adapter = Adapter(Response("draft"))
        registry.register(ProviderSpec("local", frozenset({"code","review","test"}), external=False), adapter)
        result = collaborate(RoleRouter(registry, budget=self.budget), "task", max_output_tokens=100)
        self.assertEqual(result.error_code, "budget_exceeded")
        self.assertEqual(result.stopped_role, "reviewer")
        self.assertEqual(adapter.calls, 1)
