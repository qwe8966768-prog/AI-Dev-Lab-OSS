"""Local durable dispatch reservations, not a live AI executor."""
from contextlib import closing
from uuid import uuid4
from goal_digest import goal_digest
from quota_store import QuotaStore
from quota_observation import QuotaObservation,quota_state
from provider_registry import _identifier

class DispatchStore:
    def __init__(self,quota):
        if not isinstance(quota,QuotaStore):
            raise ValueError("Expected quota store")
        self._quota=quota
        with closing(quota._connect()) as db,db:
            db.execute("CREATE TABLE IF NOT EXISTS dispatch(task TEXT PRIMARY KEY, account TEXT NOT NULL, token TEXT NOT NULL UNIQUE, state TEXT NOT NULL CHECK(state IN ('running','done','paused','uncertain')))")
            db.execute("CREATE UNIQUE INDEX IF NOT EXISTS dispatch_busy ON dispatch(account) WHERE state IN ('running','uncertain')")
            db.execute("CREATE TABLE IF NOT EXISTS dispatch_goal(task TEXT PRIMARY KEY, digest TEXT NOT NULL)")
    def claim(self,task,account,*,now,authorized=False,minimum=10,max_age=300,goal=None):
        _identifier(task)
        _identifier(account)
        if authorized is not True:
            raise ValueError("Explicit authorization required")
        digest=goal_digest(goal) if goal is not None else None
        with closing(self._quota._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT observed,remaining,reset FROM quota WHERE account=?",(account,)).fetchone()
            if row is None or quota_state(QuotaObservation(account,*row),now=now,minimum=minimum,max_age=max_age)!="ready":
                return None
            old=db.execute("SELECT state FROM dispatch WHERE task=?",(task,)).fetchone()
            if old is not None and old[0]!="paused":
                return None
            if db.execute("SELECT 1 FROM dispatch WHERE account=? AND state IN ('running','uncertain')",(account,)).fetchone():
                return None
            binding=db.execute("SELECT digest FROM dispatch_goal WHERE task=?",(task,)).fetchone()
            if binding is not None and binding[0]!=digest:
                raise ValueError("Goal binding mismatch")
            if binding is None and digest is not None:
                if old is not None:
                    raise ValueError("Cannot bind existing unbound task")
                db.execute("INSERT INTO dispatch_goal VALUES(?,?)",(task,digest))
            token=uuid4().hex
            db.execute("INSERT INTO dispatch VALUES(?,?,?,'running') ON CONFLICT(task) DO UPDATE SET account=excluded.account,token=excluded.token,state='running'",(task,account,token))
            return token
    def finish(self,task,token,*,outcome):
        _identifier(task)
        if outcome not in ("done","paused","uncertain") or not isinstance(token,str):
            raise ValueError("Invalid outcome")
        with closing(self._quota._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            cur=db.execute("UPDATE dispatch SET state=? WHERE task=? AND token=? AND state='running'",(outcome,task,token))
            if cur.rowcount!=1:
                raise RuntimeError("Stale dispatch claim")
    def status(self,task):
        _identifier(task)
        with closing(self._quota._connect()) as db:
            row=db.execute("SELECT account,state FROM dispatch WHERE task=?",(task,)).fetchone()
        return row
    def recover(self,task,token,*,worker_stopped=False,allow_repeat=False):
        _identifier(task)
        if worker_stopped is not True or allow_repeat is not True:
            raise ValueError("Explicit recovery required")
        with closing(self._quota._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            cur=db.execute("UPDATE dispatch SET state='paused' WHERE task=? AND token=? AND state IN ('running','uncertain')",(task,token))
            if cur.rowcount!=1:
                raise RuntimeError("Stale recovery")
