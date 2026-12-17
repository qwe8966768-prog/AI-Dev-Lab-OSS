import tempfile
import unittest
from pathlib import Path
from quota_store import QuotaStore
from quota_observation import QuotaObservation
from dispatch_store import DispatchStore

class DispatchTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.q=QuotaStore.initialize(Path(tmp.name)/"q.sqlite")
        self.q.put(QuotaObservation("a",100,90))
        self.q.put(QuotaObservation("b",100,80))
        self.d=DispatchStore(self.q)
    def claim(self,task="t",account="a",now=101):
        return self.d.claim(task,account,now=now,authorized=True)
    def test_exclusion(self):
        token=self.claim()
        self.assertTrue(token)
        self.assertIsNone(self.claim("other"))
        self.assertIsNone(self.claim("t","b"))
        self.assertTrue(self.claim("other","b"))
    def test_restart_and_done(self):
        token=self.claim()
        self.d=DispatchStore(self.q)
        self.assertIsNone(self.claim())
        self.d.finish("t",token,outcome="done")
        self.assertIsNone(self.claim())
        self.assertTrue(self.claim("other"))
    def test_pause_refresh(self):
        token=self.claim()
        self.d.finish("t",token,outcome="paused")
        self.q.put(QuotaObservation("a",102,0))
        self.assertIsNone(self.claim(now=103))
        self.q.put(QuotaObservation("a",104,90))
        new=self.claim(now=105)
        self.assertTrue(new)
        self.assertNotEqual(token,new)
        with self.assertRaises(RuntimeError):
            self.d.finish("t",token,outcome="done")
    def test_uncertain(self):
        token=self.claim()
        self.d.finish("t",token,outcome="uncertain")
        self.assertIsNone(self.claim("other"))
        with self.assertRaises(ValueError):
            self.d.recover("t",token,worker_stopped=True)
        self.d.recover("t",token,worker_stopped=True,allow_repeat=True)
        self.assertTrue(self.claim())
    def test_stale_and_unauthorized(self):
        self.assertIsNone(self.claim(now=401))
        with self.assertRaises(ValueError):
            self.d.claim("t","a",now=101)
