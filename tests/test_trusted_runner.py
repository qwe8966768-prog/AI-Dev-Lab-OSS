import unittest
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from cli_provider import CLIConfig
from trusted_runner import TrustedRunner

class RunnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.exe=str(Path(sys.executable).resolve())
        self.cfg=CLIConfig(self.exe,self.tmp.name,timeout=2,enabled=True)
    def runner(self):
        return TrustedRunner(self.exe,self.tmp.name,approved=True)
    def test_approval(self):
        with self.assertRaises(ValueError):
            TrustedRunner(self.exe,self.tmp.name)
    def test_direct_child(self):
        status,body=self.runner().run(self.cfg,b'print("hello")\n')
        self.assertEqual(status,0)
        self.assertEqual(body.strip(),b"hello")
    def test_cancel_before_launch(self):
        runner=self.runner()
        runner.cancel()
        with patch("trusted_runner.subprocess.Popen") as launch:
            with self.assertRaises(RuntimeError):
                runner.run(self.cfg,b"")
            launch.assert_not_called()
    def test_timeout(self):
        cfg=CLIConfig(self.exe,self.tmp.name,timeout=1,enabled=True)
        with self.assertRaises(RuntimeError):
            self.runner().run(cfg,b"import time; time.sleep(10)\n")
    def test_output_limit(self):
        with self.assertRaises(RuntimeError):
            self.runner().run(self.cfg,b'print("x"*3000000)\n')
