import tempfile
import unittest
from pathlib import Path
from task_queue import initialize, add_task, transition, list_tasks, connect
from contextlib import closing
from stage_journal import initialize_journal, record_stage
from collaboration import StageResult
from provider import Response
from recovery import inspect_interrupted, reconcile_interrupted

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "queue.db"
        initialize(self.path)
        self.task = add_task(self.path, "task")
        transition(self.path, self.task, "pending", "in_progress", expected_revision=0)

    def test_no_journal(self):
        report = inspect_interrupted(self.path, self.task, expected_revision=1)
        self.assertEqual(report["next_role"], "developer")

    def test_partial(self):
        initialize_journal(self.path)
        record_stage(self.path, self.task, 1, StageResult("developer", "local", Response("draft")))
        report = inspect_interrupted(self.path, self.task, expected_revision=1)
        self.assertEqual(report["saved_roles"], ("developer",))
        self.assertEqual(report["next_role"], "reviewer")

    def test_requires_confirmation(self):
        with self.assertRaises(ValueError):
            reconcile_interrupted(self.path, self.task, expected_revision=1)
        self.assertEqual(list_tasks(self.path)[0]["state"], "in_progress")

    def test_reconcile(self):
        reconcile_interrupted(self.path, self.task, expected_revision=1, worker_stopped=True)
        self.assertEqual(list_tasks(self.path)[0]["state"], "blocked")
        with self.assertRaises(ValueError):
            reconcile_interrupted(self.path, self.task, expected_revision=1, worker_stopped=True)

    def test_corrupt_stage_rejected(self):
        initialize_journal(self.path)
        with closing(connect(self.path)) as db, db:
            db.execute("INSERT INTO stage_journal VALUES (?,1,0,?)", (self.task, "null"))
        with self.assertRaises(ValueError):
            inspect_interrupted(self.path, self.task, expected_revision=1)

    def test_stale_revision(self):
        with self.assertRaises(ValueError):
            inspect_interrupted(self.path, self.task, expected_revision=0)
