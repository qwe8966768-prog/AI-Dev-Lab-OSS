import unittest
import tempfile
from pathlib import Path
from development_goal import DevelopmentGoal,AcceptanceCriterion
from workflow_plan import Plan,Task
from workflow_state import Workflow
from workflow_acceptance import Evidence
from workflow_checkpoint import save,load
from workflow_report import report

class BatchBTests(unittest.TestCase):
    def setUp(self):
        self.w=Workflow(Plan(DevelopmentGoal("g","Goal",(AcceptanceCriterion("c","Check"),),2),(Task("a","Task"),)))
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"state.json"
    def test_retry_limit(self):
        self.w.claim("a")
        self.w.block("budget")
        with self.assertRaises(ValueError):
            self.w.retry(operator_confirmed=True)
        self.w.retry(operator_confirmed=True,worker_stopped=True)
        self.w.claim("a")
        self.w.block()
        with self.assertRaises(ValueError):
            self.w.retry(operator_confirmed=True,worker_stopped=True)
    def test_running_restore(self):
        self.w.claim("a")
        save(self.w,self.path)
        w=load(self.path)
        self.assertEqual((w.state,w.reason,w.active),("blocked","interrupted","a"))
        self.assertEqual(w.attempts,{"a":1})
    def test_no_overwrite(self):
        save(self.w,self.path)
        with self.assertRaises(FileExistsError):
            save(self.w,self.path)
    def test_done_restore(self):
        self.w.claim("a")
        self.w.finish("a",operator_confirmed=True)
        self.w.approve((Evidence("c",True,"log"),),operator_confirmed=True)
        save(self.w,self.path)
        self.assertTrue(report(load(self.path))["accepted"])
    def test_budget_restore(self):
        self.w.claim("a")
        self.w.block("budget")
        save(self.w,self.path)
        self.assertEqual(load(self.path).reason,"budget")
    def test_report(self):
        self.assertEqual(report(self.w)["ready_tasks"],1)
        self.w.claim("a")
        self.assertEqual(report(self.w)["attempts"],1)
        self.assertNotIn("Task",str(report(self.w)))
