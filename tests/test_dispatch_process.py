import multiprocessing
import os
import tempfile
import unittest
from pathlib import Path
from quota_store import QuotaStore
from quota_observation import QuotaObservation
from dispatch_store import DispatchStore

def compete(path,task,account,start,queue):
    store=DispatchStore(QuotaStore(path))
    if not start.wait(15):
        raise RuntimeError("Start timeout")
    queue.put(bool(store.claim(task,account,now=101,authorized=True)))

def interrupted(path):
    store=DispatchStore(QuotaStore(path))
    if not store.claim("task","a",now=101,authorized=True):
        os._exit(18)
    os._exit(17)

class DispatchProcessTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"quota.sqlite"
        q=QuotaStore.initialize(self.path)
        for a in ("a","b"):
            q.put(QuotaObservation(a,100,90))
        self.store=DispatchStore(q)
        self.ctx=multiprocessing.get_context("spawn")
    def stop(self,p):
        if p.is_alive():
            p.terminate()
        p.join(10)
        p.close()
    def race(self,pairs):
        start=self.ctx.Event()
        queue=self.ctx.Queue()
        self.addCleanup(queue.close)
        for task,account in pairs:
            p=self.ctx.Process(target=compete,args=(self.path,task,account,start,queue))
            p.start()
            self.addCleanup(self.stop,p)
        start.set()
        self.assertEqual(sorted(queue.get(timeout=30) for _ in pairs),[False,True])
    def test_same_account(self):
        self.race((("one","a"),("two","a")))
    def test_same_task(self):
        self.race((("one","a"),("one","b")))
    def test_abrupt_exit(self):
        p=self.ctx.Process(target=interrupted,args=(self.path,))
        p.start()
        self.addCleanup(self.stop,p)
        p.join(30)
        self.assertEqual(p.exitcode,17)
        store=DispatchStore(QuotaStore(self.path))
        self.assertEqual(store.status("task"),("a","running"))
        self.assertIsNone(store.claim("other","a",now=101,authorized=True))
        self.assertIsNone(store.claim("task","b",now=101,authorized=True))
