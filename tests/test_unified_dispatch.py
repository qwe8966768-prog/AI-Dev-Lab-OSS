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

    def test_atomic_outcome(self):
        self.router([Response("draft",10,20)]).dispatch("developer",self.req)
        row,=self.b.outcomes()
        self.assertEqual(row[1:],("local","succeeded",10,20,20))
        with self.assertRaises(ValueError):
            self.b.settle(row[0],0)
        self.assertEqual(self.b.outcomes(),(row,))

    def test_outcome_failure_rolls_back(self):
        import sqlite3
        from contextlib import closing
        key=self.b.reserve("local",50)
        with closing(sqlite3.connect(self.b.path)) as db, db:
            db.execute("CREATE TABLE outcomes (bad INTEGER)")
        with self.assertRaises(sqlite3.Error):
            self.b.settle(key,10)
        self.assertEqual(self.b.unresolved(),((key,"local",50),))

    def test_unknown_outcome(self):
        self.router([Response("draft")]).dispatch("developer",self.req)
        row,=self.b.outcomes()
        self.assertEqual(row[1:],("local","succeeded",None,None,50))

    def test_settlement_failure_not_retried(self):
        import sqlite3
        from contextlib import closing
        from provider import ProviderError
        with closing(sqlite3.connect(self.b.path)) as db, db:
            db.execute("CREATE TABLE outcomes (bad INTEGER)")
        with self.assertRaises(ProviderError):
            self.router([Response("draft",10,20)]).dispatch("developer",self.req)
        self.assertEqual(len(self.b.unresolved()),1)
