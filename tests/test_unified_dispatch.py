import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unified_budget import UnifiedBudget
from output_budget import OutputBudget,BudgetExceeded
from provider import Request,Message,Response,ScriptedProvider,InvalidResponse,ProviderUnavailable
from provider_registry import ProviderRegistry,ProviderSpec
from role_router import RoleRouter

class UnifiedDispatchTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.b=UnifiedBudget.initialize(Path(tmp.name)/"b.db",100,{"local":80})
        self.req=Request((Message("user","task"),),50)

    def router(self,responses):
        registry=ProviderRegistry()
        registry.register(ProviderSpec("local",frozenset({"code"}),external=False),ScriptedProvider(responses))
        return RoleRouter(registry,unified_budget=self.b)

    def test_success(self):
        self.router([Response("draft",10,20)]).dispatch("developer",self.req)
        self.assertEqual(self.b.remaining("local"),(80,60))

    def test_denial(self):
        self.b.reserve("local",40)
        with self.assertRaises(BudgetExceeded):
            self.router([Response("draft")]).dispatch("developer",self.req)
        self.assertEqual(len(self.b.unresolved()),1)

    def test_overage(self):
        with self.assertRaises(InvalidResponse):
            self.router([Response("draft",output_tokens=60)]).dispatch("developer",self.req)
        self.assertEqual(self.b.remaining("local"),(40,20))

    def test_unavailable(self):
        with self.assertRaises(ProviderUnavailable):
            self.router([]).dispatch("developer",self.req)
        self.assertEqual(self.b.remaining("local"),(100,80))

    def test_mixed(self):
        with self.assertRaises(ValueError):
            RoleRouter(ProviderRegistry(),budget=OutputBudget(100),unified_budget=self.b)
