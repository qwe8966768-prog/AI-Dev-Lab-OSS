import tempfile
import unittest
from pathlib import Path
from workstation import Workstation
from workstation_store import WorkstationStore
from station_queue import StationQueue

class StationQueueTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.s=WorkstationStore.initialize(Path(tmp.name)/"s.db")
        for ident in ("a","b"):
            self.s.enroll(Workstation(ident,("cad",),1),authorized=True)
            self.s.heartbeat(ident,100,authorized=True)
        self.q=StationQueue(self.s)
    def submit(self,task,cap="cad",priority=0):
        self.q.submit(task,cap,priority=priority,authorized=True)
    def claim(self,station="a",now=101):
        return self.q.claim(station,now=now,authorized=True)
    def test_priority_capability(self):
        self.submit("a",priority=1)
        self.submit("b",priority=2)
        self.submit("c","other",100)
        self.assertEqual(self.claim()[0],"b")
    def test_capacity_and_unique(self):
        self.submit("a")
        self.submit("b")
        self.assertEqual(self.claim()[0],"a")
        self.assertIsNone(self.claim())
        self.assertEqual(self.claim("b")[0],"b")
    def test_finish_releases(self):
        self.submit("a")
        self.submit("b")
        task,token=self.claim()
        with self.assertRaises(ValueError):
            self.q.finish(task,"b",token,outcome="done",authorized=True)
        self.q.finish(task,"a",token,outcome="done",authorized=True)
        self.assertEqual(self.claim()[0],"b")
    def test_uncertain_retains(self):
        self.submit("a")
        self.submit("b")
        task,token=self.claim()
        self.q.finish(task,"a",token,outcome="uncertain",authorized=True)
        self.assertIsNone(self.claim())
        self.assertEqual(StationQueue(self.s).status(task),("uncertain","a"))
    def test_stale(self):
        self.submit("a")
        self.assertIsNone(self.claim(now=161))
    def test_authorization(self):
        with self.assertRaises(ValueError):
            self.q.submit("a","cad")
        with self.assertRaises(ValueError):
            self.q.claim("a",now=101)
