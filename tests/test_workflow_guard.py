import unittest
import tempfile
from pathlib import Path
from workflow_guard import WorkflowGuard,Conflict

class GuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"guard.db"
        self.g=WorkflowGuard.initialize(self.path)
    def test_exclusive(self):
        token,rev=self.g.acquire(0)
        other=WorkflowGuard(self.path)
        with self.assertRaises(Conflict):
            other.acquire(rev)
        self.assertEqual(other.status(),(1,True))
        self.assertEqual(self.g.release(token,rev),2)
        with self.assertRaises(Conflict):
            other.acquire(0)
    def test_recovery(self):
        token,rev=self.g.acquire(0)
        with self.assertRaises(ValueError):
            self.g.recover(rev)
        self.assertEqual(self.g.recover(rev,worker_stopped=True),2)
        with self.assertRaises(Conflict):
            self.g.release(token,rev)
    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):
            WorkflowGuard.initialize(self.path)
    def test_wrong_owner(self):
        token,rev=self.g.acquire(0)
        with self.assertRaises(Conflict):
            self.g.release("wrong",rev)
        self.assertEqual(self.g.status(),(rev,True))
