import unittest
import tempfile
from pathlib import Path
from workflow_store import WorkflowStore
from workflow_state import Workflow
from workflow_plan import Plan,Task
from development_goal import DevelopmentGoal,AcceptanceCriterion
from provider import Response,ScriptedProvider
from provider_registry import ProviderRegistry,ProviderSpec
from role_router import RoleRouter
from output_budget import OutputBudget,BudgetExceeded

class BudgetResumeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.s=WorkflowStore.initialize(Path(self.tmp.name)/"state.db",Workflow(Plan(DevelopmentGoal("g","Goal",(AcceptanceCriterion("c","Check"),),1),(Task("a","Task"),))))
    def router(self,limit):
        reg=ProviderRegistry()
        reg.register(ProviderSpec("local",frozenset({"code","review","test","planning"}),external=False),ScriptedProvider([Response("draft",1,10) for _ in range(4)]))
        return RoleRouter(reg,budget=OutputBudget(limit))
    def pause(self):
        with self.assertRaises(BudgetExceeded):
            self.s.run_roles(0,"a",self.router(20),max_output_tokens=20,config_id="local-v1")
        self.assertEqual(self.s.read()[2].reason,"budget")
        self.assertEqual(len(self.s.read_stages(1)),1)
    def resume(self,limit,config="local-v1"):
        return self.s.resume_roles(2,self.router(limit),operator_confirmed=True,worker_stopped=True,allow_uncertain_repeat=True,max_output_tokens=20,config_id=config)
    def test_budget_resume(self):
        self.pause()
        rev,stages=self.resume(100)
        self.assertEqual(rev,4)
        self.assertEqual(len(stages),4)
        self.assertEqual(self.s.read()[2].reason,"manual")
    def test_config_mismatch(self):
        self.pause()
        with self.assertRaises(ValueError):
            self.resume(100,"other")
        self.assertEqual(self.s.read()[:2],(2,False))
    def test_resume_limit(self):
        self.pause()
        with self.assertRaises(BudgetExceeded):
            self.resume(1)
        with self.assertRaises(ValueError):
            self.s.resume_roles(4,self.router(100),operator_confirmed=True,worker_stopped=True,allow_uncertain_repeat=True,max_output_tokens=20,config_id="local-v1")
