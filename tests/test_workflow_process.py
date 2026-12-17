import unittest
import tempfile
import multiprocessing
from pathlib import Path
from workflow_store import WorkflowStore
from workflow_guard import Conflict
from workflow_state import Workflow
from workflow_plan import Plan,Task
from development_goal import DevelopmentGoal,AcceptanceCriterion
from provider import Response
from role_router import RouteResult

def compete(path,start,queue):
    store=WorkflowStore(path)
    start.wait(15)
    try:
        store._start(0,lambda w:w.claim("a"))
        queue.put("claimed")
    except Conflict:
        queue.put("conflict")

def interrupted(path):
    store=WorkflowStore(path)
    token,rev,w=store._start(0,lambda w:w.claim("a"))
    store._record_stage(token,rev,0,RouteResult("developer","local",Response("draft")))
    import os
    os._exit(17)

class ProcessTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"state.db"
        self.s=WorkflowStore.initialize(self.path,Workflow(Plan(DevelopmentGoal("g","Goal",(AcceptanceCriterion("c","Check"),)),(Task("a","Task"),))))
        self.ctx=multiprocessing.get_context("spawn")
    def stop(self,p):
        if p.is_alive():
            p.terminate()
        p.join(10)
        p.close()
    def test_process_race(self):
        event=self.ctx.Event()
        q=self.ctx.Queue()
        self.addCleanup(q.close)
        for _ in range(2):
            p=self.ctx.Process(target=compete,args=(self.path,event,q))
            p.start()
            self.addCleanup(self.stop,p)
        event.set()
        self.assertEqual(sorted([q.get(timeout=30),q.get(timeout=30)]),["claimed","conflict"])
        self.assertEqual(self.s.read()[:2],(1,True))
    def test_abrupt_exit(self):
        p=self.ctx.Process(target=interrupted,args=(self.path,))
        p.start()
        self.addCleanup(self.stop,p)
        p.join(30)
        self.assertEqual(p.exitcode,17)
        self.assertEqual(self.s.read()[2].reason,"interrupted")
        self.assertEqual(self.s.read_stages(1)[0]["response"]["text"],"draft")
        self.s.recover(1,worker_stopped=True)
        self.assertEqual(len(self.s.read_stages(1)),1)
