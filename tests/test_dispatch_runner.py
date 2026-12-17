import tempfile
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock
from account_profiles import AccountProfile
from account_guard import account_guard
from cli_provider import CLIConfig
from profile_runner import ProfileRunner
from quota_store import QuotaStore
from quota_observation import QuotaObservation
from dispatch_store import DispatchStore
from dispatch_runner import DispatchRunner

class DispatchRunnerTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name).resolve()
        for name in ("work","creds","locks"):
            (root/name).mkdir()
        profile=AccountProfile("seat",str(root/"work"),str(root/"creds"))
        self.config=CLIConfig(sys.executable,profile.workspace,enabled=True)
        self.guard=account_guard(root/"locks",profile,initialize=True)
        self.q=QuotaStore.initialize(root/"quota.sqlite")
        self.q.put(QuotaObservation("seat",100,90))
        self.store=DispatchStore(self.q)
        self.raw=Mock()
        self.raw.run.return_value=(0,b"ok")
        self.runner=DispatchRunner(self.store,ProfileRunner(root/"locks",profile,self.config,self.raw))
    def run_task(self,task="task"):
        return self.runner.run(task,self.config,b"x",now=101,authorized=True)
    def test_success_no_repeat(self):
        self.assertEqual(self.run_task(),(0,b"ok"))
        self.assertIsNone(self.run_task())
        self.raw.run.assert_called_once()
        self.assertFalse(self.guard.status()[1])
    def test_low_quota(self):
        self.q.put(QuotaObservation("seat",101,0))
        self.assertIsNone(self.run_task())
        self.raw.run.assert_not_called()
    def test_uncertain_blocks(self):
        self.raw.run.side_effect=RuntimeError("unknown")
        with self.assertRaises(RuntimeError):
            self.run_task()
        self.assertTrue(self.guard.status()[1])
        self.assertIsNone(self.run_task("other"))
        self.raw.run.assert_called_once()
    def test_existing_guard(self):
        self.guard.acquire(0)
        with self.assertRaises(RuntimeError):
            self.run_task()
        self.raw.run.assert_not_called()
        self.assertIsNone(self.run_task("other"))
