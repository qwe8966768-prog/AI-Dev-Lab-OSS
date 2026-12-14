"""Regression tests for local task checkpoints."""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from checkpoint import create_checkpoint, load_checkpoint, compare_checkpoint

class CheckpointTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "repo"
        self.root.mkdir()
        self.path = Path(self.tmp.name) / "task.checkpoint.json"
        self.git("init")
        self.git("config", "user.name", "Test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "core.autocrlf", "false")
        (self.root / "a.txt").write_text("one", encoding="utf-8")
        self.git("add", ".")
        self.git("commit", "-m", "initial")
    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), *args], check=True, capture_output=True)
    def save(self):
        return create_checkpoint(self.root, self.path, "測試任務", "in_progress", "Run tests")
    def test_roundtrip(self):
        self.assertEqual(self.save(), load_checkpoint(self.path))
    def test_clean_match(self):
        self.save()
        self.assertTrue(compare_checkpoint(self.root, self.path)["baseline_matches"])
    def test_no_overwrite(self):
        original = self.save()
        with self.assertRaises(FileExistsError):
            self.save()
        self.assertEqual(load_checkpoint(self.path), original)
    def test_dirty_worktree(self):
        self.save()
        (self.root / "a.txt").write_text("two", encoding="utf-8")
        result = compare_checkpoint(self.root, self.path)
        self.assertTrue(result["current_dirty"])
        self.assertFalse(result["baseline_matches"])
    def test_untracked_file(self):
        self.save()
        (self.root / "new.txt").touch()
        self.assertFalse(compare_checkpoint(self.root, self.path)["baseline_matches"])
    def test_branch_changed(self):
        self.save()
        self.git("checkout", "-b", "other-branch")
        result = compare_checkpoint(self.root, self.path)
        self.assertFalse(result["same_branch"])
        self.assertFalse(result["baseline_matches"])
    def test_commit_changed(self):
        self.save()
        self.git("commit", "--allow-empty", "-m", "second")
        self.assertFalse(compare_checkpoint(self.root, self.path)["same_commit"])
    def test_saved_dirty(self):
        (self.root / "a.txt").write_text("two", encoding="utf-8")
        self.save()
        self.git("checkout", "--", "a.txt")
        self.assertFalse(compare_checkpoint(self.root, self.path)["baseline_matches"])
    def test_invalid_json(self):
        self.path.write_text("{", encoding="utf-8")
        with self.assertRaises(ValueError):
            load_checkpoint(self.path)
    def test_invalid_schema(self):
        self.path.write_text(json.dumps({"schema_version": 99}), encoding="utf-8")
        with self.assertRaises(ValueError):
            load_checkpoint(self.path)
    def test_oversize(self):
        self.path.write_bytes(b"x" * (1024 * 1024 + 1))
        with self.assertRaises(ValueError):
            load_checkpoint(self.path)
    def test_invalid_task(self):
        with self.assertRaises(ValueError):
            create_checkpoint(self.root, self.path, "", "pending", "")
        self.assertFalse(self.path.exists())
    def test_invalid_state(self):
        with self.assertRaises(ValueError):
            create_checkpoint(self.root, self.path, "task", "unknown", "")
    def test_invalid_commit(self):
        record = self.save()
        record["git"]["commit"] = "bad"
        self.path.write_text(json.dumps(record), encoding="utf-8")
        with self.assertRaises(ValueError):
            load_checkpoint(self.path)
    def test_other_worktree(self):
        self.save()
        other = Path(self.tmp.name) / "other"
        subprocess.run(["git", "clone", str(self.root), str(other)], check=True, capture_output=True)
        result = compare_checkpoint(other, self.path)
        self.assertTrue(result["same_commit"])
        self.assertFalse(result["same_root"])
        self.assertFalse(result["baseline_matches"])
    def test_task_size_limit(self):
        with self.assertRaises(ValueError):
            create_checkpoint(self.root, self.path, "x" * 100001, "pending", "")

    def test_sync_failure_does_not_publish(self):
        from unittest.mock import patch
        with patch("checkpoint.os.fsync", side_effect=OSError("simulated sync failure")):
            with self.assertRaises(OSError):
                self.save()
        self.assertFalse(self.path.exists())
        self.assertEqual(list(self.path.parent.glob(".checkpoint-*.tmp")), [])

    def test_link_failure_does_not_publish(self):
        from unittest.mock import patch
        with patch("checkpoint.os.link", side_effect=OSError("unsupported filesystem")):
            with self.assertRaises(OSError):
                self.save()
        self.assertFalse(self.path.exists())
        self.assertEqual(list(self.path.parent.glob(".checkpoint-*.tmp")), [])

    def test_publish_only_complete_payload(self):
        from unittest.mock import patch
        import os
        original_link = os.link
        def verify(source, target):
            self.assertFalse(Path(target).exists())
            data = json.loads(Path(source).read_text(encoding="utf-8"))
            self.assertEqual(data["task"], "測試任務")
            return original_link(source, target)
        with patch("checkpoint.os.link", side_effect=verify):
            saved = self.save()
        self.assertEqual(load_checkpoint(self.path), saved)
        self.assertEqual(list(self.path.parent.glob(".checkpoint-*.tmp")), [])

    def test_existing_target_leaves_no_temporary_file(self):
        self.path.write_text("keep", encoding="utf-8")
        with self.assertRaises(FileExistsError):
            self.save()
        self.assertEqual(self.path.read_text(encoding="utf-8"), "keep")
        self.assertEqual(list(self.path.parent.glob(".checkpoint-*.tmp")), [])
