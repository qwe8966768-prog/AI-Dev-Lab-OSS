import unittest
import tempfile
import os
import sys
import subprocess
import time
from pathlib import Path
from workflow_guard import WorkflowGuard,Conflict
from guarded_runner import GuardedRunner
from windows_job import WindowsJob

class Fake:
    def __init__(self,result):
        self.result=result
    def run(self,config,payload):
        if isinstance(self.result,Exception):
            raise self.result
        return self.result

class GuardedTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.guard=WorkflowGuard.initialize(Path(self.tmp.name)/"guard.sqlite")
    def test_success(self):
        self.assertEqual(GuardedRunner(self.guard,Fake((0,b"ok"))).run(None,b""),(0,b"ok"))
        self.assertEqual(self.guard.status(),(2,False))
    def test_failure_retains(self):
        with self.assertRaises(RuntimeError):
            GuardedRunner(self.guard,Fake(RuntimeError())).run(None,b"")
        self.assertEqual(self.guard.status(),(1,True))
        with self.assertRaises(Conflict):
            GuardedRunner(self.guard,Fake((0,b"ok"))).run(None,b"")
    def test_nonzero_retains(self):
        with self.assertRaises(RuntimeError):
            GuardedRunner(self.guard,Fake((1,b""))).run(None,b"")
        self.assertEqual(self.guard.status(),(1,True))

    @unittest.skipUnless(os.name=="nt","Windows only")
    def test_job_close(self):
        p=subprocess.Popen([sys.executable,"-c","import time; time.sleep(30)"])
        job=None
        try:
            job=WindowsJob()
            job.attach(p.pid)
            self.assertIsNone(p.poll())
            start=time.monotonic()
            job.close()
            p.wait(timeout=5)
            self.assertLess(time.monotonic()-start,5)
            self.assertIsNotNone(p.poll())
        finally:
            if job is not None:
                job.close()
            if p.poll() is None:
                p.kill()
            p.wait(timeout=5)
