import json
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path
from combined_handoff import combined
from checkpoint import create_checkpoint
from task_queue import initialize, add_task
from handoff import render


class CombinedTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.repo = root / "repo"
        self.repo.mkdir()
        for args in [("init",), ("config", "user.name", "Test"),
                     ("config", "user.email", "test@example.invalid"),
                     ("commit", "--allow-empty", "-m", "initial")]:
            subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True)
        self.db = root / "tasks.sqlite3"
        self.cp = root / "task.checkpoint.json"
        initialize(self.db)
        add_task(self.db, "PRIVATE_TITLE", "PRIVATE_NEXT")
        create_checkpoint(self.repo, self.cp, "PRIVATE_CHECKPOINT", "pending", "PRIVATE_STEP")

    def test_default_redaction(self):
        report = combined(self.repo, self.db, self.cp)
        self.assertEqual(report["queue"]["counts"]["pending"], 1)
        self.assertTrue(report["checkpoint"]["baseline_matches"])
        self.assertNotIn("PRIVATE_", json.dumps(report))
        self.assertNotIn(str(self.repo), json.dumps(report))
        self.assertNotIn("commit", report["git"])

    def test_explicit_text(self):
        report = combined(self.repo, self.db, self.cp, include_task_text=True)
        self.assertEqual(report["queue"]["tasks"][0]["title"], "PRIVATE_TITLE")
        self.assertEqual(report["checkpoint"]["task"], "PRIVATE_CHECKPOINT")
        self.assertNotIn("commit", report["git"])

    def test_identifiers_independent(self):
        report = combined(self.repo, self.db, self.cp, include_identifiers=True)
        self.assertIn("commit", report["git"])
        self.assertNotIn("PRIVATE_", json.dumps(report))

    def test_optional_sources(self):
        report = combined(self.repo)
        self.assertNotIn("queue", report)
        self.assertNotIn("checkpoint", report)

    def test_missing_queue(self):
        with self.assertRaises(sqlite3.Error):
            combined(self.repo, self.db.with_name("missing.sqlite3"))

    def test_malformed_checkpoint(self):
        self.cp.write_text("{", encoding="utf-8")
        with self.assertRaises(ValueError):
            combined(self.repo, checkpoint=self.cp)

    def test_dirty_baseline(self):
        (self.repo / "new.txt").touch()
        report = combined(self.repo, checkpoint=self.cp)
        self.assertFalse(report["checkpoint"]["baseline_matches"])

    def test_markdown(self):
        report = combined(self.repo, self.db, self.cp)
        self.assertIn("開發交接報告", render(report, "markdown", "zh-TW"))
