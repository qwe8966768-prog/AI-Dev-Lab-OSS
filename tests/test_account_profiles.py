import unittest
import tempfile
from pathlib import Path
from account_profiles import AccountProfile,validate_profiles
from trusted_runner import TrustedRunner
from cli_provider import CLIConfig
from unittest.mock import patch

class IsolationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        for name in ("a","b","c","d"):
            (self.root/name).mkdir()
    def profile(self,name,w,c):
        return AccountProfile(name,str(self.root/w),str(self.root/c))
    def test_distinct(self):
        p=(self.profile("one","a","b"),self.profile("two","c","d"))
        self.assertEqual(validate_profiles(p),p)
    def test_overlap(self):
        with self.assertRaises(ValueError):
            validate_profiles((self.profile("one","a","b"),self.profile("two","c","b")))
    def test_nested(self):
        (self.root/"a"/"nested").mkdir()
        with self.assertRaises(ValueError):
            validate_profiles((self.profile("one","a","a/nested"),))
    def test_changed_executable(self):
        exe=self.root/"fixture.exe"
        exe.write_bytes(b"original")
        runner=TrustedRunner(str(exe),str(self.root/"a"),approved=True)
        exe.write_bytes(b"changed")
        with patch("trusted_runner.subprocess.Popen") as launch:
            with self.assertRaises(RuntimeError):
                runner.run(CLIConfig(str(exe),str(self.root/"a"),enabled=True),b"")
            launch.assert_not_called()
