import unittest
from development_goal import DevelopmentGoal,AcceptanceCriterion
from workflow_plan import Task,Plan
from workflow_state import Workflow
from workflow_acceptance import Evidence,accepted
from workflow_dispatch import propose
from provider import Response,ScriptedProvider,ProviderUnavailable
from provider_registry import ProviderRegistry,ProviderSpec
from role_router import RoleRouter
from output_budget import OutputBudget,BudgetExceeded

class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.g=DevelopmentGoal("goal","Fix bug",(AcceptanceCriterion("tests","Pass tests"),))
        self.p=Plan(self.g,(Task("a","Implement"),Task("b","Review",("a",))))
    def test_order(self):
        self.assertEqual([t.task_id for t in self.p.ready(set())],["a"])
        self.assertEqual([t.task_id for t in self.p.ready({"a"})],["b"])
    def test_cycle(self):
        with self.assertRaises(ValueError):
            Plan(self.g,(Task("a","A",("b",)),Task("b","B",("a",))))
    def test_missing(self):
        with self.assertRaises(ValueError):
            Plan(self.g,(Task("a","A",("b",)),))
    def test_duplicate(self):
        with self.assertRaises(ValueError):
            Plan(self.g,(Task("a","A"),Task("a","B")))
    def test_inconsistent(self):
        with self.assertRaises(ValueError):
            self.p.ready({"b"})
    def test_claim_order(self):
        w=Workflow(self.p)
        with self.assertRaises(ValueError):
            w.claim("b")
        w.claim("a")
        with self.assertRaises(ValueError):
            w.claim("a")
    def test_completion_gate(self):
        w=Workflow(self.p)
        w.claim("a")
        with self.assertRaises(ValueError):
            w.finish("a")
        w.finish("a",operator_confirmed=True)
        w.claim("b")
        w.finish("b",operator_confirmed=True)
        self.assertEqual(w.state,"review")
        with self.assertRaises(ValueError):
            w.approve(())
        w.approve((Evidence("tests",True,"CI log"),),operator_confirmed=True)
        self.assertEqual(w.state,"done")
    def test_evidence(self):
        self.assertFalse(accepted(self.g,(Evidence("tests",True,"log"),)))
        self.assertFalse(accepted(self.g,(Evidence("tests",False,"log"),),operator_confirmed=True))
        with self.assertRaises(ValueError):
            accepted(self.g,(Evidence("other",True,"log"),))
    def router(self,responses,**kw):
        reg=ProviderRegistry()
        reg.register(ProviderSpec("local",frozenset({"code"}),external=False),ScriptedProvider(responses))
        return RoleRouter(reg,**kw)
    def test_proposal_not_completion(self):
        w=Workflow(self.p)
        w.claim("a")
        result=propose(w,self.router([Response("Done")]),"developer")
        self.assertEqual(result.response.text,"Done")
        self.assertEqual(w.state,"running")
        self.assertFalse(w.completed)
    def test_unavailable_blocks(self):
        w=Workflow(self.p)
        w.claim("a")
        with self.assertRaises(ProviderUnavailable):
            propose(w,self.router([]),"developer")
        self.assertEqual(w.state,"blocked")
    def test_budget_blocks(self):
        w=Workflow(self.p)
        w.claim("a")
        with self.assertRaises(BudgetExceeded):
            propose(w,self.router([Response("draft")],budget=OutputBudget(1)),"developer")
        self.assertEqual(w.state,"blocked")
