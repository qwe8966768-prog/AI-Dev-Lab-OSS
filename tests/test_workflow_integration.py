import unittest
import tempfile
import json
from pathlib import Path
from development_goal import DevelopmentGoal,AcceptanceCriterion
from workflow_plan import Plan,Task
from workflow_state import Workflow
from workflow_dispatch import propose
from workflow_checkpoint import save,load
from provider import Response,ScriptedProvider
from provider_registry import ProviderRegistry,ProviderSpec
from role_router import RoleRouter
from unified_budget import UnifiedBudget
from output_budget import BudgetExceeded

class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.w=Workflow(Plan(DevelopmentGoal("g","Goal",(AcceptanceCriterion("c","Check"),)),(Task("a","Task"),)))
        self.w.claim("a")
    def router(self,budget):
        reg=ProviderRegistry()
        reg.register(ProviderSpec("local",frozenset({"code","review"}),external=False),ScriptedProvider([Response("draft",5,10),Response("review",5,10)]))
        return RoleRouter(reg,unified_budget=budget)
    def test_role_bound_and_budget(self):
        b=UnifiedBudget.initialize(self.root/"budget.db",100,{"local":100})
        r=self.router(b)
        propose(self.w,r,"developer",max_output_tokens=20)
        with self.assertRaises(ValueError):
            propose(self.w,r,"developer",max_output_tokens=20)
        self.assertEqual(b.remaining("local"),(90,90))
        propose(self.w,r,"reviewer",max_output_tokens=20)
        self.assertEqual(b.remaining("local"),(80,80))
    def test_budget_pause(self):
        b=UnifiedBudget.initialize(self.root/"budget.db",10,{"local":10})
        with self.assertRaises(BudgetExceeded):
            propose(self.w,self.router(b),"developer",max_output_tokens=20)
        self.assertEqual(self.w.reason,"budget")
        self.assertEqual(b.unresolved(),())
    def test_duplicate_snapshot(self):
        p=self.root/"s.json"
        p.write_text('{"version":1,"version":1}',encoding="utf-8")
        with self.assertRaises(ValueError):
            load(p)
    def test_missing_snapshot(self):
        p=self.root/"s.json"
        p.write_text('{}',encoding="utf-8")
        with self.assertRaises(ValueError):
            load(p)
    def test_restore_blocks_proposal(self):
        p=self.root/"s.json"
        save(self.w,p)
        b=UnifiedBudget.initialize(self.root/"budget.db",100,{"local":100})
        with self.assertRaises(ValueError):
            propose(load(p),self.router(b),"developer",max_output_tokens=20)
        self.assertEqual(b.remaining("local"),(100,100))
