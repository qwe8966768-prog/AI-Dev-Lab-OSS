import os
import sys
import subprocess
import tempfile
import unittest
from pathlib import Path
from windows_job import WindowsJob
from account_profiles import AccountProfile
from account_guard import account_guard
from workflow_guard import Conflict

class AccountGuardTests(unittest.TestCase):
    def test_exclusive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for n in ("work","cred","guards"):
                (root/n).mkdir()
            p=AccountProfile("one",str(root/"work"),str(root/"cred"))
            a=account_guard(root/"guards",p,initialize=True)
            b=account_guard(root/"guards",p)
            token,rev=a.acquire(0)
            with self.assertRaises(Conflict):
                b.acquire(rev)
            a.release(token,rev)
            self.assertEqual(b.status(),(2,False))
    def test_overlap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"work").mkdir()
            (root/"cred").mkdir()
            p=AccountProfile("one",str(root/"work"),str(root/"cred"))
            with self.assertRaises(ValueError):
                account_guard(root,p,initialize=True)

class JobTests(unittest.TestCase):
    @unittest.skipUnless(os.name=="nt","Windows only")
    def test_terminate_fixture(self):
        p=subprocess.Popen([sys.executable,"-c","import time; time.sleep(30)"])
        try:
            with WindowsJob() as job:
                job.attach(p.pid)
                job.terminate()
                p.wait(timeout=5)
                self.assertNotEqual(p.returncode,0)
        finally:
            if p.poll() is None:
                p.kill()
            p.wait(timeout=5)
    @unittest.skipIf(os.name=="nt","Non-Windows only")
    def test_unsupported(self):
        with self.assertRaises(OSError):
            WindowsJob()
