import tempfile
import unittest
from pathlib import Path
from task_queue import initialize, add_task, list_tasks, transition
from claim_outcomes import read_outcome, finish_claim
from collaboration import CollaborationResult
from output_budget import OutputBudget
from provider import Response, ScriptedProvider
from provider_registry import ProviderRegistry, ProviderSpec
from role_router import RoleRouter
from queue_runner import run_pending
from stage_journal import read_stages

class PauseTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"queue.db"
        initialize(self.path)
        self.task = add_task(self.path,"task")

    def test_budget_pause(self):
        registry = ProviderRegistry()
        registry.register(ProviderSpec("local",frozenset({"code","review","test"}),external=False),ScriptedProvider([Response("draft")]))
        result = run_pending(self.path,self.task,RoleRouter(registry,budget=OutputBudget(100)),expected_revision=0,max_output_tokens=100,persist_stages=True)
        self.assertEqual(result.error_code,"budget_exceeded")
        self.assertEqual(list_tasks(self.path)[0]["state"],"blocked")
        self.assertEqual(read_outcome(self.path,self.task,1)["reason"],"budget_exceeded")
        self.assertEqual(len(read_stages(self.path,self.task,1)),1)

    def test_missing_outcome(self):
        self.assertIsNone(read_outcome(self.path,self.task,0))

    def test_stale_claim(self):
        with self.assertRaises(ValueError):
            finish_claim(self.path,self.task,0,CollaborationResult("completed",()))
        self.assertIsNone(read_outcome(self.path,self.task,0))

    def test_duplicate(self):
        transition(self.path,self.task,"pending","in_progress",expected_revision=0)
        result = CollaborationResult("blocked",(),"developer","provider_unavailable")
        finish_claim(self.path,self.task,1,result)
        with self.assertRaises(ValueError):
            finish_claim(self.path,self.task,1,result)
        self.assertEqual(read_outcome(self.path,self.task,1)["reason"],"provider_unavailable")
