import tempfile
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock
from account_profiles import AccountProfile
from account_guard import account_guard
from cli_provider import CLIConfig
from profile_runner import ProfileRunner

class ProfileRunnerTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name).resolve()
        for name in ("work","creds","locks","other"):
            (root/name).mkdir()
        self.root=root
        self.profile=AccountProfile("seat",str(root/"work"),str(root/"creds"))
        self.config=CLIConfig(sys.executable,self.profile.workspace,enabled=True)
        self.guard=account_guard(root/"locks",self.profile,initialize=True)
        self.runner=Mock()
        self.runner.run.return_value=(0,b"ok")
    def bound(self):
        return ProfileRunner(self.root/"locks",self.profile,self.config,self.runner)
    def test_bound(self):
        self.assertEqual(self.bound().run(self.config,b"x"),(0,b"ok"))
        self.assertFalse(self.guard.status()[1])
    def test_wrong_workspace(self):
        wrong=CLIConfig(sys.executable,str(self.root/"other"),enabled=True)
        with self.assertRaises(ValueError):
            self.bound().run(wrong,b"x")
        self.runner.run.assert_not_called()
    def test_uncertain_retains_claim(self):
        self.runner.run.side_effect=RuntimeError("unknown")
        with self.assertRaises(RuntimeError):
            self.bound().run(self.config,b"x")
        self.assertTrue(self.guard.status()[1])
    def test_disabled(self):
        config=CLIConfig(sys.executable,self.profile.workspace)
        with self.assertRaises(ValueError):
            self.bound().run(config,b"x")
        self.runner.run.assert_not_called()
