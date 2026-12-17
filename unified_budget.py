"""Atomic global and provider budget accounting in one SQLite database."""
import os
import sqlite3
from pathlib import Path
from contextlib import closing
from uuid import uuid4
from output_budget import OutputBudget, BudgetExceeded
from provider_registry import _identifier
from cost_estimate import Rate

class UnifiedBudget:
    @classmethod
    def initialize(cls,path,global_limit,provider_limits):
        OutputBudget(global_limit)
        if not isinstance(provider_limits,dict):
            raise ValueError("Invalid provider limits")
        for key,cap in provider_limits.items():
            _identifier(key)
            OutputBudget(cap)
        path=Path(path)
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        os.close(fd)
        try:
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("CREATE TABLE global_cap (cap INTEGER NOT NULL)")
                db.execute("INSERT INTO global_cap VALUES (?)",(global_limit,))
                db.execute("CREATE TABLE provider_caps (provider TEXT PRIMARY KEY, cap INTEGER NOT NULL)")
                db.executemany("INSERT INTO provider_caps VALUES (?,?)",provider_limits.items())
                db.execute("CREATE TABLE requests (id TEXT PRIMARY KEY, provider TEXT NOT NULL REFERENCES provider_caps(provider), amount INTEGER NOT NULL, charged INTEGER)")
                db.execute("PRAGMA user_version=1")
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return cls(path)

    def __init__(self,path):
        self.path=Path(path).resolve()
        with closing(self._connect()) as db:
            if db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)] or db.execute("PRAGMA foreign_key_check").fetchall():
                raise ValueError("Invalid budget database")

    def _connect(self):
        db=sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True)
        try:
            db.execute("PRAGMA foreign_keys=ON")
            if db.execute("PRAGMA user_version").fetchone()[0]!=1:
                raise ValueError("Unsupported schema")
        except BaseException:
            db.close()
            raise
        return db

    def _remaining(self,db,provider):
        _identifier(provider)
        caps=db.execute("SELECT cap FROM global_cap").fetchall()
        local=db.execute("SELECT cap FROM provider_caps WHERE provider=?",(provider,)).fetchone()
        if len(caps)!=1 or local is None:
            raise ValueError("Missing budget")
        g,p=caps[0][0],local[0]
        OutputBudget(g)
        OutputBudget(p)
        for owner,amount,charged in db.execute("SELECT provider,amount,charged FROM requests"):
            if type(amount) is not int or not 1<=amount<=32768 or (charged is not None and (type(charged) is not int or charged<0)):
                raise ValueError("Invalid stored usage")
            used=amount if charged is None else charged
            g-=used
            if owner==provider:
                p-=used
        return g,p

    def remaining(self,provider):
        with closing(self._connect()) as db, db:
            db.execute("BEGIN")
            return self._remaining(db,provider)

    def reserve(self,provider,amount,*,rate=None):
        if rate is not None and not isinstance(rate,Rate):
            raise ValueError('Invalid rate')
        if type(amount) is not int or not 1<=amount<=32768:
            raise ValueError("Invalid reservation")
        key=uuid4().hex
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            if min(self._remaining(db,provider))<amount:
                raise BudgetExceeded("Insufficient unified budget")
            db.execute("INSERT INTO requests VALUES (?,?,?,NULL)",(key,provider,amount))
            if rate is not None:
                db.execute("CREATE TABLE IF NOT EXISTS request_rates (id TEXT PRIMARY KEY REFERENCES requests(id), input_rate TEXT NOT NULL, output_rate TEXT NOT NULL)")
                db.execute("INSERT INTO request_rates VALUES (?,?,?)",(key,rate.input_per_million,rate.output_per_million))
        return key

    def settle(self,key,reported=None,*,status='manual',input_tokens=None):
        if reported is not None and (type(reported) is not int or not 0<=reported<2**63):
            raise ValueError("Invalid usage")
        if status not in ("manual","succeeded","unavailable","failed","overage"):
            raise ValueError("Invalid outcome")
        if input_tokens is not None and (type(input_tokens) is not int or not 0<=input_tokens<2**63):
            raise ValueError("Invalid input usage")
        if status=="unavailable" and (reported!=0 or input_tokens!=0):
            raise ValueError("Invalid unavailable usage")
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS outcomes (id TEXT PRIMARY KEY REFERENCES requests(id), status TEXT NOT NULL, input_tokens INTEGER, output_tokens INTEGER)")
            if db.execute("UPDATE requests SET charged=COALESCE(?,amount) WHERE id=? AND charged IS NULL",(reported,key)).rowcount!=1:
                raise ValueError("Unknown or settled reservation")
            db.execute("INSERT INTO outcomes VALUES (?,?,?,?)",(key,status,input_tokens,reported))

    def outcomes(self):
        with closing(self._connect()) as db, db:
            db.execute("BEGIN")
            exists=db.execute("SELECT 1 FROM sqlite_master WHERE type=\'table\' AND name=\'outcomes\'").fetchone()
            if not exists:
                return ()
            return tuple(db.execute("SELECT r.id,r.provider,o.status,o.input_tokens,o.output_tokens,r.charged FROM outcomes o JOIN requests r ON r.id=o.id ORDER BY r.id"))

    def unresolved(self):
        with closing(self._connect()) as db:
            return tuple(db.execute("SELECT id,provider,amount FROM requests WHERE charged IS NULL ORDER BY id"))

    def reconcile(self,key,*,worker_stopped=False):
        if worker_stopped is not True:
            raise ValueError("Confirm previous worker stopped")
        self.settle(key)
