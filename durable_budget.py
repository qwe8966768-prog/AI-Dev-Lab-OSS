"""Durable single-budget reservations; unresolved requests remain reserved."""
import sqlite3
import os
from pathlib import Path
from contextlib import closing
from uuid import uuid4
from output_budget import OutputBudget, BudgetSnapshot, BudgetExceeded

class DurableBudget(OutputBudget):
    @classmethod
    def initialize(cls,path,limit):
        OutputBudget(limit)
        path=Path(path)
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        os.close(fd)
        try:
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("CREATE TABLE budget (cap INTEGER NOT NULL)")
                db.execute("INSERT INTO budget VALUES (?)",(limit,))
                db.execute("CREATE TABLE reservations (id TEXT PRIMARY KEY, amount INTEGER NOT NULL, charged INTEGER)")
                db.execute("PRAGMA user_version=1")
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return cls(path)

    def __init__(self,path):
        self.path=Path(path).resolve()
        with closing(self._connect()) as db:
            if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)]:
                raise ValueError('Budget database integrity failure')
        self.snapshot()

    def _connect(self):
        db=sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True)
        if db.execute("PRAGMA user_version").fetchone()[0]!=1:
            db.close()
            raise ValueError("Unsupported budget schema")
        return db

    def _snapshot(self,db):
        rows=db.execute("SELECT cap FROM budget").fetchall()
        if len(rows)!=1 or type(rows[0][0]) is not int or not 1<=rows[0][0]<=10**12:
            raise ValueError("Invalid stored budget")
        limit=rows[0][0]
        charged=reserved=0
        for amount,used in db.execute("SELECT amount,charged FROM reservations"):
            if type(amount) is not int or not 1<=amount<=32768 or (used is not None and (type(used) is not int or used<0)):
                raise ValueError('Invalid stored reservation')
            if used is None:
                reserved+=amount
            else:
                charged+=used
        return BudgetSnapshot(limit,charged,reserved,limit-charged-reserved)

    def snapshot(self):
        with closing(self._connect()) as db, db:
            db.execute("BEGIN")
            return self._snapshot(db)

    def reserve(self,amount):
        if type(amount) is not int or not 1<=amount<=32768:
            raise ValueError("Invalid reservation")
        key=uuid4().hex
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if amount>self._snapshot(db).remaining:
                raise BudgetExceeded("Insufficient output budget")
            db.execute("INSERT INTO reservations VALUES (?,?,NULL)",(key,amount))
        return key

    def settle(self,key,reported=None):
        if reported is not None and (type(reported) is not int or not 0<=reported<2**63):
            raise ValueError("Invalid durable usage")
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            changed=db.execute("UPDATE reservations SET charged=COALESCE(?,amount) WHERE id=? AND charged IS NULL",(reported,key))
            if changed.rowcount!=1:
                raise ValueError("Unknown or settled reservation")
            return self._snapshot(db)

    def unresolved(self):
        with closing(self._connect()) as db:
            return dict(db.execute("SELECT id,amount FROM reservations WHERE charged IS NULL"))

    def reconcile(self,key,*,worker_stopped=False):
        if worker_stopped is not True:
            raise ValueError("Confirm previous worker stopped")
        return self.settle(key)
