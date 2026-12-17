import tempfile
import unittest
from pathlib import Path
from task_queue import initialize, add_task, transition, list_tasks
from stage_journal import initialize_journal, record_stage, read_stages
from collaboration import StageResult
from provider import Response, ScriptedProvider
from provider_registry import ProviderRegistry, ProviderSpec
from role_router import RoleRouter
from queue_runner import run_pending

class JournalTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "queue.db"
        initialize(self.path)
        self.task = add_task(self.path, "task")
        self.registry = ProviderRegistry()
        self.registry.register(ProviderSpec("local", frozenset({"code","review","test"}), external=False), ScriptedProvider([Response("draft")] * 3))
        self.router = RoleRouter(self.registry)

    def test_persist_all(self):
        run_pending(self.path, self.task, self.router, expected_revision=0, persist_stages=True)
        self.assertEqual([s["role_id"] for s in read_stages(self.path, self.task, 1)], ["developer","reviewer","tester"])

    def test_default_no_storage(self):
        initialize_journal(self.path)
        run_pending(self.path, self.task, self.router, expected_revision=0)
        self.assertEqual(read_stages(self.path, self.task, 1), ())

    def test_partial_survives(self):
        initialize_journal(self.path)
        transition(self.path, self.task, "pending", "in_progress", expected_revision=0)
        record_stage(self.path, self.task, 1, StageResult("developer","local",Response("draft")))
        self.assertEqual(len(read_stages(self.path, self.task, 1)), 1)
        self.assertEqual(list_tasks(self.path)[0]["state"], "in_progress")

    def test_stale_claim_rejected(self):
        initialize_journal(self.path)
        with self.assertRaises(ValueError):
            record_stage(self.path, self.task, 0, StageResult("developer","local",Response("draft")))

    def test_duplicate_and_out_of_order(self):
        initialize_journal(self.path)
        transition(self.path, self.task, "pending", "in_progress", expected_revision=0)
        stage = StageResult("developer","local",Response("draft"))
        with self.assertRaises(ValueError):
            record_stage(self.path, self.task, 1, StageResult("tester","local",Response("draft")))
        record_stage(self.path, self.task, 1, stage)
        with self.assertRaises(ValueError):
            record_stage(self.path, self.task, 1, stage)
