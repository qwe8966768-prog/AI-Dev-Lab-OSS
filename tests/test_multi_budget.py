import unittest
from output_budget import OutputBudget, BudgetExceeded
from provider import Request, Message, Response, ScriptedProvider, complete, InvalidResponse
from provider_registry import ProviderRegistry, ProviderSpec
from role_router import RoleRouter

class MultiBudgetTests(unittest.TestCase):
    def setUp(self):
        self.request = Request((Message("user","task"),),100)
        self.global_budget = OutputBudget(200)
        self.local = OutputBudget(100)

    def test_both_charged(self):
        complete(ScriptedProvider([Response("draft",output_tokens=20)]),self.request,budget=self.global_budget,provider_budget=self.local)
        self.assertEqual(self.global_budget.snapshot().charged,20)
        self.assertEqual(self.local.snapshot().charged,20)

    def test_reservation_rollback(self):
        with self.assertRaises(BudgetExceeded):
            complete(ScriptedProvider([]),self.request,budget=self.global_budget,provider_budget=OutputBudget(1))
        self.assertEqual(self.global_budget.snapshot().remaining,200)

    def test_overage_both(self):
        with self.assertRaises(InvalidResponse):
            complete(ScriptedProvider([Response("draft",output_tokens=150)]),self.request,budget=self.global_budget,provider_budget=self.local)
        self.assertEqual(self.local.snapshot().remaining,-50)
        self.assertEqual(self.global_budget.snapshot().charged,150)

    def test_duplicate_budget(self):
        with self.assertRaises(ValueError):
            complete(ScriptedProvider([]),self.request,budget=self.local,provider_budget=self.local)

    def test_local_fallback(self):
        registry = ProviderRegistry()
        for key,priority in (("a",0),("b",1)):
            registry.register(ProviderSpec(key,frozenset({"code"}),priority,False),ScriptedProvider([Response("draft")]))
        router = RoleRouter(registry,budget=self.global_budget,provider_budgets={"a":OutputBudget(1),"b":self.local})
        self.assertEqual(router.dispatch("developer",self.request,max_attempts=2).provider_id,"b")
        self.assertEqual(self.global_budget.snapshot().charged,100)
        with self.assertRaises(BudgetExceeded):
            router.dispatch("developer",self.request,max_attempts=2)

    def test_global_denial(self):
        registry = ProviderRegistry()
        registry.register(ProviderSpec("a",frozenset({"code"}),external=False),ScriptedProvider([Response("draft")]))
        router = RoleRouter(registry,budget=OutputBudget(1),provider_budgets={"a":self.local})
        with self.assertRaises(BudgetExceeded):
            router.dispatch("developer",self.request)
        self.assertEqual(self.local.snapshot().charged,0)
