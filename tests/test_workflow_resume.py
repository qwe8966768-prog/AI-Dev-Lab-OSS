import unittest
import tempfile
from pathlib import Path
from workflow_store import WorkflowStore
from workflow_guard import Conflict
from workflow_state import Workflow
from workflow_plan import Plan,Task
from development_goal import DevelopmentGoal,AcceptanceCriterion
from provider import Response,ScriptedProvider
from provider_registry import ProviderRegistry,ProviderSpec
from role_router import RoleRouter,RouteResult

class ResumeTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.s=WorkflowStore.initialize(Path(self.tmp.name)/"state.db",Workflow(Plan(DevelopmentGoal("g","Goal",(AcceptanceCriterion("c","Check"),)),(Task("a","Task"),))))
        self.token,self.rev,self.w=self.s._start(0,lambda w:w.claim("a"))
        self.s._record_stage(self.token,self.rev,0,RouteResult("developer","local",Response("original")))
    def router(self):
        reg=ProviderRegistry()
        reg.register(ProviderSpec("local",frozenset({"review","test","planning"}),external=False),ScriptedProvider([Response("next") for _ in range(3)]))
        return RoleRouter(reg)
    def test_resume(self):
        rev,stages=self.s.resume_roles(1,self.router(),operator_confirmed=True,worker_stopped=True,allow_uncertain_repeat=True)
        self.assertEqual(rev,3)
        self.assertEqual(len(stages),4)
        self.assertEqual(stages[0].response.text,"original")
        self.assertEqual(len(self.s.read_stages(2)),4)
        self.assertEqual(len(self.s.read_stages(1)),1)
        self.assertEqual(self.s.read()[2].attempts,{"a":1})
        with self.assertRaises(Conflict):
            self.s._publish(self.token,1,self.w)
    def test_no_consent(self):
        with self.assertRaises(ValueError):
            self.s.resume_roles(1,self.router(),operator_confirmed=True,worker_stopped=True)
        self.assertEqual(self.s.read()[:2],(1,True))
    def test_stale(self):
        with self.assertRaises(Conflict):
            self.s.resume_roles(0,self.router(),operator_confirmed=True,worker_stopped=True,allow_uncertain_repeat=True)
