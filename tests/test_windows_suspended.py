import os
import sys
import tempfile
import unittest
from windows_suspended import run_fixture

class SuspendedTests(unittest.TestCase):
    @unittest.skipUnless(os.name=="nt","Windows only")
    def test_python_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(run_fixture(sys.executable,tmp,approved=True,timeout=10),0)
    @unittest.skipUnless(os.name=="nt","Windows only")
    def test_approval(self):
        with self.assertRaises(ValueError):
            run_fixture(sys.executable,os.getcwd())
    @unittest.skipIf(os.name=="nt","Non-Windows only")
    def test_unsupported(self):
        with self.assertRaises(OSError):
            run_fixture(sys.executable,os.getcwd(),approved=True)
