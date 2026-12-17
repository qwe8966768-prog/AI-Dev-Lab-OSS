import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from durable_budget import DurableBudget
from output_budget import BudgetExceeded
from provider import complete,ScriptedProvider,Response,Request,Message

class DurableBudgetTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"budget.db"
        self.budget=DurableBudget.initialize(self.path,100)

    def test_restart(self):
        key=self.budget.reserve(80)
        reopened=DurableBudget(self.path)
        self.assertEqual(reopened.unresolved(),{key:80})
        with self.assertRaises(BudgetExceeded):
            reopened.reserve(21)

    def test_reconcile(self):
        key=self.budget.reserve(80)
        with self.assertRaises(ValueError):
            self.budget.reconcile(key)
        self.budget.reconcile(key,worker_stopped=True)
        self.assertEqual(DurableBudget(self.path).snapshot().charged,80)
        with self.assertRaises(ValueError):
            self.budget.settle(key,0)

    def test_provider(self):
        complete(ScriptedProvider([Response("draft",output_tokens=10)]),Request((Message("user","task"),),100),budget=self.budget)
        self.assertEqual(DurableBudget(self.path).snapshot().remaining,90)

    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):
            DurableBudget.initialize(self.path,200)

    def test_combined_rejected(self):
        from output_budget import OutputBudget
        with self.assertRaises(ValueError):
            complete(ScriptedProvider([Response("draft")]),Request((Message("user","task"),),100),budget=self.budget,provider_budget=OutputBudget(100))
        self.assertEqual(self.budget.snapshot().remaining,100)

    def test_invalid_stored_reservation(self):
        import sqlite3
        from contextlib import closing
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT INTO reservations VALUES ('bad',-1,NULL)")
        with self.assertRaises(ValueError):
            DurableBudget(self.path)
