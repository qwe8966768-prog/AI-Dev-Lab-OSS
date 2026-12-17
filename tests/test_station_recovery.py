import tempfile
import unittest
import multiprocessing
from pathlib import Path
from workstation import Workstation
from workstation_store import WorkstationStore
from station_queue import StationQueue

def compete(path,station,start,results):
    q=StationQueue(WorkstationStore(path))
    if not start.wait(15):
        raise RuntimeError("Start timeout")
    results.put(bool(q.claim(station,now=101,authorized=True)))

class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"s.db"
        self.s=WorkstationStore.initialize(self.path)
        for ident in ("a","b"):
            self.s.enroll(Workstation(ident,("cad",),1),authorized=True)
            self.s.heartbeat(ident,100,authorized=True)
        self.q=StationQueue(self.s)
        self.q.submit("task","cad",authorized=True)
    def claim(self,station="a",now=101):
        return self.q.claim(station,now=now,authorized=True)
    def test_stale_boundary(self):
        self.claim()
        self.assertEqual(self.q.mark_stale(now=160,authorized=True),0)
        self.assertEqual(self.q.mark_stale(now=161,authorized=True),1)
        self.assertEqual(self.q.status("task"),("uncertain","a"))
        self.s.heartbeat("a",162,authorized=True)
        self.assertIsNone(self.claim(now=162))
    def test_recovery_fences_old_token(self):
        task,old=self.claim()
        self.q.mark_stale(now=161,authorized=True)
        with self.assertRaises(ValueError):
            self.q.recover(task,"a",old,authorized=True)
        self.q.recover(task,"a",old,authorized=True,worker_stopped=True,allow_repeat=True)
        self.s.heartbeat("b",162,authorized=True)
        _,new=self.claim("b",162)
        self.assertNotEqual(old,new)
        with self.assertRaises(ValueError):
            self.q.finish(task,"a",old,outcome="done",authorized=True)
        self.q.finish(task,"b",new,outcome="done",authorized=True)
    def test_report(self):
        self.claim()
        self.q.mark_stale(now=161,authorized=True)
        report=self.q.report()
        self.assertEqual(report["tasks"],{"pending":0,"running":0,"done":0,"uncertain":1})
        self.assertEqual(report["stations"][0]["reserved"],1)
    def stop(self,p):
        if p.is_alive():
            p.terminate()
        p.join(10)
        p.close()
    def test_process_race(self):
        ctx=multiprocessing.get_context("spawn")
        start=ctx.Event()
        results=ctx.Queue()
        self.addCleanup(results.close)
        for station in ("a","b"):
            p=ctx.Process(target=compete,args=(self.path,station,start,results))
            p.start()
            self.addCleanup(self.stop,p)
        start.set()
        self.assertEqual(sorted(results.get(timeout=30) for _ in range(2)),[False,True])
