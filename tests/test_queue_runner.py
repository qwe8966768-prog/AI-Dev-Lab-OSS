import tempfile
import unittest
from pathlib import Path
from task_queue import initialize, add_task, list_tasks, transition
from provider import Response, ScriptedProvider
from provider_registry import ProviderRegistry, ProviderSpec
from role_router import RoleRouter
from queue_runner import run_pending

class QueueRunnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "queue.db"
        initialize(self.path)
        self.task = add_task(self.path, "draft feature", "review")
        self.registry = ProviderRegistry()
        self.adapter = ScriptedProvider([Response("draft")] * 3)
        self.registry.register(ProviderSpec("local", frozenset({"code", "review", "test"}), external=False), self.adapter)
        self.router = RoleRouter(self.registry)

    def test_completed_drafts_require_review(self):
        result = run_pending(self.path, self.task, self.router, expected_revision=0)
        self.assertEqual(result.status, "completed")
        row = list_tasks(self.path)[0]
        self.assertEqual((row["state"], row["revision"], row["next_step"]), ("blocked", 2, "review"))

    def test_stale_claim_rejected(self):
        with self.assertRaises(ValueError):
            run_pending(self.path, self.task, self.router, expected_revision=1)
        self.assertEqual(list_tasks(self.path)[0]["state"], "pending")

    def test_duplicate_claim_rejected(self):
        transition(self.path, self.task, "pending", "in_progress", expected_revision=0)
        with self.assertRaises(ValueError):
            run_pending(self.path, self.task, self.router, expected_revision=0)

    def test_unavailable_provider_blocks(self):
        self.registry.set_enabled("local", False)
        result = run_pending(self.path, self.task, self.router, expected_revision=0)
        self.assertEqual(result.error_code, "provider_unavailable")
        self.assertEqual(list_tasks(self.path)[0]["state"], "blocked")

    def test_invalid_budget_does_not_claim(self):
        with self.assertRaises(ValueError):
            run_pending(self.path, self.task, self.router, expected_revision=0, max_output_tokens=0)
        self.assertEqual(list_tasks(self.path)[0]["revision"], 0)

    def test_missing_task_rejected(self):
        with self.assertRaises(ValueError):
            run_pending(self.path, "missing", self.router, expected_revision=0)
