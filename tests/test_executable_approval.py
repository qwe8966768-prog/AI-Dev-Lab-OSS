import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from executable_approval import ExecutableApproval,fingerprint
from profile_environment import profile_environment
from account_profiles import AccountProfile

class ApprovalTests(unittest.TestCase):
    def test_changed_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp).resolve()/"fixture.exe"
            p.write_bytes(b"first")
            a=ExecutableApproval(str(p),hashlib.sha256(b"first").hexdigest())
            self.assertEqual(a.verify(),str(p))
            p.write_bytes(b"second")
            with self.assertRaises(ValueError):
                a.verify()
    def test_bad_digest(self):
        with self.assertRaises(ValueError):
            ExecutableApproval(str(Path.cwd()/"fixture.exe"),"bad")
    def test_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp).resolve()
            (p/"work").mkdir()
            (p/"creds").mkdir()
            profile=AccountProfile("seat",str(p/"work"),str(p/"creds"))
            with patch.dict("os.environ",{"OPENAI_API_KEY":"secret","CODEX_HOME":"wrong"},clear=True):
                self.assertEqual(profile_environment(profile,home_variable="CODEX_HOME"),{"CODEX_HOME":profile.credential_dir})
    def test_unknown_binding(self):
        with self.assertRaises(ValueError):
            profile_environment(None,home_variable="PATH")
