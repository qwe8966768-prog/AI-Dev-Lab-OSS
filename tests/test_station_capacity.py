import multiprocessing
import tempfile
import unittest
from pathlib import Path
from workstation import Workstation
from workstation_store import WorkstationStore
from station_queue import StationQueue

def claim_worker(path,start,results):
    q=StationQueue(WorkstationStore(path))
    if not start.wait(15):
        raise RuntimeError("Start timeout")
    results.put(q.claim("a",now=101,authorized=True))

class CapacityTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"s.db"
        self.s=WorkstationStore.initialize(self.path)
        self.s.enroll(Workstation("a",("cad",),2),authorized=True)
        self.s.heartbeat("a",100,authorized=True)
        self.q=StationQueue(self.s)
        for i in range(6):
            self.q.submit("task"+str(i),"cad",authorized=True)
    def stop(self,p):
        if p.is_alive():
            p.terminate()
        p.join(10)
        p.close()
    def test_capacity_race(self):
        ctx=multiprocessing.get_context("spawn")
        start=ctx.Event()
        results=ctx.Queue()
        self.addCleanup(results.close)
        for _ in range(6):
            p=ctx.Process(target=claim_worker,args=(self.path,start,results))
            p.start()
            self.addCleanup(self.stop,p)
        start.set()
        claims=[v for v in (results.get(timeout=30) for _ in range(6)) if v is not None]
        self.assertEqual(len(claims),2)
        self.assertEqual(len({v[0] for v in claims}),2)
        self.assertEqual(self.q.report()["stations"][0]["reserved"],2)
    def test_clock_regression(self):
        task,token=self.q.claim("a",now=101,authorized=True)
        self.s.heartbeat("a",200,authorized=True)
        with self.assertRaises(ValueError):
            self.q.mark_stale(now=199,authorized=True)
        self.assertEqual(self.q.status(task),("running","a"))
    def test_uncertain_capacity(self):
        task,token=self.q.claim("a",now=101,authorized=True)
        self.q.finish(task,"a",token,outcome="uncertain",authorized=True)
        self.assertIsNotNone(self.q.claim("a",now=101,authorized=True))
        self.assertIsNone(self.q.claim("a",now=101,authorized=True))
