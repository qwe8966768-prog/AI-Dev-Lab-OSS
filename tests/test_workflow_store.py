import unittest
import tempfile
from pathlib import Path
from workflow_store import WorkflowStore
from workflow_guard import Conflict
from workflow_state import Workflow
from workflow_plan import Plan,Task
from development_goal import DevelopmentGoal,AcceptanceCriterion
from workflow_acceptance import Evidence
from provider import Response,ScriptedProvider
from provider_registry import ProviderRegistry,ProviderSpec
from role_router import RoleRouter

class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"state.db"
        w=Workflow(Plan(DevelopmentGoal("g","Goal",(AcceptanceCriterion("c","Check"),)),(Task("a","Task"),)))
        self.s=WorkflowStore.initialize(self.path,w)
    def router(self):
        reg=ProviderRegistry()
        reg.register(ProviderSpec("local",frozenset({"code"}),external=False),ScriptedProvider([Response("draft")]))
        return RoleRouter(reg)
    def test_run_and_approve(self):
        rev,result=self.s.run(0,"a",self.router(),"developer")
        self.assertEqual(result.response.text,"draft")
        self.assertEqual(self.s.read()[2].reason,"manual")
        rev=self.s.change(rev,"finish",operator_confirmed=True)
        rev=self.s.change(rev,"approve",operator_confirmed=True,evidence=(Evidence("c",True,"log"),))
        self.assertEqual(self.s.read()[2].state,"done")
    def test_stale_revision(self):
        self.s.run(0,"a",self.router(),"developer")
        with self.assertRaises(Conflict):
            WorkflowStore(self.path).run(0,"a",self.router(),"developer")
    def test_interrupted(self):
        token,rev,w=self.s._start(0,lambda w:w.claim("a"))
        self.assertEqual(self.s.read()[2].reason,"interrupted")
        with self.assertRaises(Conflict):
            self.s.run(rev,"a",self.router(),"developer")
        rev=self.s.recover(rev,worker_stopped=True)
        with self.assertRaises(Conflict):
            self.s._publish(token,rev-1,w)
        self.assertEqual(self.s.read()[2].reason,"interrupted")
    def test_no_unauthorized_finish(self):
        with self.assertRaises(ValueError):
            self.s.change(0,"finish",operator_confirmed=True)
        self.assertEqual(self.s.read()[0],0)
