import unittest
import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from contextlib import closing
from workflow_store import WorkflowStore
from workflow_guard import Conflict
from workflow_state import Workflow
from workflow_plan import Plan,Task
from development_goal import DevelopmentGoal,AcceptanceCriterion
from provider import Response,ScriptedProvider,ProviderUnavailable
from provider_registry import ProviderRegistry,ProviderSpec
from role_router import RoleRouter
import sqlite3

class MultiRoleTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"state.db"
        self.s=WorkflowStore.initialize(self.path,Workflow(Plan(DevelopmentGoal("g","Goal",(AcceptanceCriterion("c","Check"),)),(Task("a","Task"),))))
    def router(self,n=4):
        reg=ProviderRegistry()
        reg.register(ProviderSpec("local",frozenset({"code","review","test","planning"}),external=False),ScriptedProvider([Response("draft") for _ in range(n)]))
        return RoleRouter(reg)
    def test_roles(self):
        rev,stages=self.s.run_roles(0,"a",self.router())
        self.assertEqual(rev,2)
        self.assertEqual([s.role_id for s in stages],["developer","reviewer","tester","manager"])
        self.assertEqual(len(self.s.read_stages(1)),4)
        self.assertEqual(self.s.read()[2].reason,"manual")
    def test_partial(self):
        with self.assertRaises(ProviderUnavailable):
            self.s.run_roles(0,"a",self.router(1))
        self.assertEqual(len(self.s.read_stages(1)),1)
        self.assertEqual(self.s.read()[2].reason,"ambiguous")
    def test_competing_claims(self):
        barrier=Barrier(2)
        def claim():
            s=WorkflowStore(self.path)
            barrier.wait(timeout=10)
            try:
                s.run_roles(0,"a",self.router())
                return True
            except Conflict:
                return False
        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(lambda _:claim(),range(2))),[False,True])
    def test_publish_failure_keeps_owner(self):
        with closing(self.s._connect()) as db,db:
            db.execute("CREATE TABLE workflow_stages (bad INTEGER)")
        with self.assertRaises(sqlite3.Error):
            self.s.run_roles(0,"a",self.router())
        rev,occupied,w=self.s.read()
        self.assertTrue(occupied)
        self.assertEqual(w.reason,"interrupted")
        self.assertEqual(rev,1)
