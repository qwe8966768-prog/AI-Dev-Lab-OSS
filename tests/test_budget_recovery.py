import unittest
import tempfile
from pathlib import Path
from task_queue import initialize, add_task, transition, list_tasks
from claim_outcomes import finish_claim
from collaboration import CollaborationResult
from output_budget import OutputBudget, BudgetExceeded
from budget_recovery import requeue_budget_pause

class RecoveryBudgetTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"queue.db"
        initialize(self.path)
        self.task = add_task(self.path,"task")
        transition(self.path,self.task,"pending","in_progress",expected_revision=0)

    def finish(self, reason="budget_exceeded", role="developer"):
        finish_claim(self.path,self.task,1,CollaborationResult("blocked",(),role,reason))

    def requeue(self, **kwargs):
        options = dict(expected_revision=2,budget=OutputBudget(1024),authorize=True)
        options.update(kwargs)
        requeue_budget_pause(self.path,self.task,**options)

    def test_requeue_once(self):
        self.finish()
        self.requeue()
        self.assertEqual(list_tasks(self.path)[0]["state"],"pending")
        with self.assertRaises(ValueError):
            self.requeue()

    def test_insufficient(self):
        self.finish()
        with self.assertRaises(BudgetExceeded):
            self.requeue(budget=OutputBudget(1))

    def test_requires_authorization(self):
        self.finish()
        with self.assertRaises(ValueError):
            self.requeue(authorize=False)

    def test_later_stage_denied(self):
        self.finish(role="reviewer")
        with self.assertRaises(ValueError):
            self.requeue()

    def test_other_reason_denied(self):
        self.finish(reason="provider_error")
        with self.assertRaises(ValueError):
            self.requeue()
