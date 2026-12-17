"""Opt-in local workflow fencing. No automatic lease expiry or remote fencing."""
import os
import sqlite3
from pathlib import Path
from contextlib import closing
from uuid import uuid4

class Conflict(RuntimeError):
    pass

class WorkflowGuard:
    @classmethod
    def initialize(cls,path):
        path=Path(path)
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        os.close(fd)
        try:
            with closing(sqlite3.connect(path)) as db,db:
                db.execute("CREATE TABLE guard (id INTEGER PRIMARY KEY CHECK(id=1), revision INTEGER NOT NULL, owner TEXT)")
                db.execute("INSERT INTO guard VALUES (1,0,NULL)")
                db.execute("PRAGMA user_version=1")
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return cls(path)
    def __init__(self,path):
        self.path=Path(path).resolve()
        with closing(self._connect()) as db:
            self._row(db)
    def _connect(self):
        db=sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True)
        try:
            if db.execute("PRAGMA user_version").fetchone()[0]!=1:
                raise ValueError("Unsupported guard")
        except BaseException:
            db.close()
            raise
        return db
    def _row(self,db):
        rows=db.execute("SELECT revision,owner FROM guard").fetchall()
        if len(rows)!=1 or type(rows[0][0]) is not int or rows[0][0]<0 or (rows[0][1] is not None and not isinstance(rows[0][1],str)):
            raise ValueError("Invalid guard")
        return rows[0]
    def status(self):
        with closing(self._connect()) as db:
            rev,owner=self._row(db)
            return rev,owner is not None
    def acquire(self,expected_revision):
        if type(expected_revision) is not int or expected_revision<0:
            raise ValueError("Invalid revision")
        token=uuid4().hex
        with closing(self._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            rev,owner=self._row(db)
            if rev!=expected_revision or owner is not None:
                raise Conflict("Stale or occupied workflow")
            db.execute("UPDATE guard SET owner=?,revision=revision+1 WHERE id=1",(token,))
        return token,rev+1
    def release(self,token,revision):
        if not isinstance(token,str) or type(revision) is not int:
            raise ValueError("Invalid claim")
        with closing(self._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            if self._row(db)!=(revision,token):
                raise Conflict("Stale claim")
            db.execute("UPDATE guard SET owner=NULL,revision=revision+1 WHERE id=1")
        return revision+1
    def recover(self,revision,*,worker_stopped=False):
        if worker_stopped is not True or type(revision) is not int:
            raise ValueError("Explicit recovery required")
        with closing(self._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            rev,owner=self._row(db)
            if rev!=revision or owner is None:
                raise Conflict("Stale recovery")
            db.execute("UPDATE guard SET owner=NULL,revision=revision+1 WHERE id=1")
        return revision+1
