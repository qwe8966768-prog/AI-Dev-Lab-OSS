"""Persistent latest quota observations; caller supplies trusted observation times."""
import sqlite3
from pathlib import Path
from contextlib import closing
from quota_observation import QuotaObservation
from provider_registry import _identifier

class QuotaStore:
    def __init__(self,path):
        self._path=Path(path).resolve(strict=True)
        with closing(self._connect()) as db:
            db.execute("SELECT account, observed, remaining, reset FROM quota LIMIT 0")
    @classmethod
    def initialize(cls,path):
        p=Path(path).resolve()
        with p.open("xb"):
            pass
        try:
            with closing(sqlite3.connect(p)) as db, db:
                db.execute("CREATE TABLE quota(account TEXT PRIMARY KEY, observed INTEGER NOT NULL, remaining INTEGER, reset INTEGER)")
                db.execute("PRAGMA user_version=1")
            return cls(p)
        except BaseException:
            p.unlink()
            raise
    def _connect(self):
        db=sqlite3.connect(self._path.as_uri()+"?mode=rw",uri=True)
        try:
            if db.execute("PRAGMA user_version").fetchone()!=(1,):
                raise ValueError("Invalid quota schema")
            return db
        except BaseException:
            db.close()
            raise
    def put(self,observation):
        if not isinstance(observation,QuotaObservation):
            raise ValueError("Invalid observation")
        o=observation
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT observed,remaining,reset FROM quota WHERE account=?",(o.account_id,)).fetchone()
            values=(o.observed_at,o.remaining_percent,o.reset_at)
            if row is not None and row[0]>=o.observed_at:
                if row==values:
                    return False
                raise ValueError("Stale or conflicting observation")
            db.execute("INSERT INTO quota VALUES(?,?,?,?) ON CONFLICT(account) DO UPDATE SET observed=excluded.observed,remaining=excluded.remaining,reset=excluded.reset",(o.account_id,*values))
            return True
    def get(self,account_id):
        _identifier(account_id)
        with closing(self._connect()) as db:
            row=db.execute("SELECT observed,remaining,reset FROM quota WHERE account=?",(account_id,)).fetchone()
        return QuotaObservation(account_id,*row) if row is not None else None
