import tempfile
import unittest
from pathlib import Path
from quota_store import QuotaStore
from quota_observation import QuotaObservation
from dispatch_store import DispatchStore
from dispatch_acceptance import DispatchAcceptance
from development_goal import DevelopmentGoal,AcceptanceCriterion
from workflow_acceptance import Evidence

class DispatchAcceptanceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.q=QuotaStore.initialize(Path(tmp.name)/"q.sqlite")
        self.q.put(QuotaObservation("a",100,90))
        self.d=DispatchStore(self.q)
        self.a=DispatchAcceptance(self.d)
        self.goal=DevelopmentGoal("g","Goal",(AcceptanceCriterion("c","Check"),))
        self.e=(Evidence("c",True,"test log"),)
        self.token=self.d.claim("task","a",now=101,authorized=True,goal=self.goal)
    def approve(self,**kwargs):
        return self.a.approve("task",self.goal,self.e,**kwargs)
    def test_running_denied(self):
        with self.assertRaises(ValueError):
            self.approve(operator_confirmed=True)
    def test_done_not_accepted(self):
        self.d.finish("task",self.token,outcome="done")
        self.assertFalse(self.a.is_accepted("task"))
        with self.assertRaises(ValueError):
            self.approve()
    def test_persistent_approval(self):
        self.d.finish("task",self.token,outcome="done")
        self.assertTrue(self.approve(operator_confirmed=True))
        self.assertFalse(self.approve(operator_confirmed=True))
        self.assertTrue(DispatchAcceptance(DispatchStore(self.q)).is_accepted("task"))
    def test_conflict(self):
        self.d.finish("task",self.token,outcome="done")
        self.approve(operator_confirmed=True)
        with self.assertRaises(ValueError):
            self.a.approve("task",self.goal,(Evidence("c",True,"other"),),operator_confirmed=True)

    def test_wrong_goal(self):
        self.d.finish("task",self.token,outcome="done")
        wrong=DevelopmentGoal("g","Different objective",self.goal.criteria)
        with self.assertRaises(ValueError):
            self.a.approve("task",wrong,self.e,operator_confirmed=True)
    def test_unbound_denied(self):
        self.d.finish("task",self.token,outcome="done")
        token=self.d.claim("other","a",now=101,authorized=True)
        self.d.finish("other",token,outcome="done")
        with self.assertRaises(ValueError):
            self.a.approve("other",self.goal,self.e,operator_confirmed=True)
    def test_retry_binding(self):
        self.d.finish("task",self.token,outcome="paused")
        with self.assertRaises(ValueError):
            self.d.claim("task","a",now=101,authorized=True)
        self.assertTrue(self.d.claim("task","a",now=101,authorized=True,goal=self.goal))
