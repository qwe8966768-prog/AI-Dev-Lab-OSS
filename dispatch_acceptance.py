"""Separate durable operator acceptance from transport completion."""
from contextlib import closing
import hashlib
import json
from dispatch_store import DispatchStore
from workflow_acceptance import accepted
from goal_digest import goal_digest
from provider_registry import _identifier

class DispatchAcceptance:
    def __init__(self,store):
        if not isinstance(store,DispatchStore):
            raise ValueError("Invalid dispatch store")
        self._store=store
        with closing(store._quota._connect()) as db,db:
            db.execute("CREATE TABLE IF NOT EXISTS dispatch_acceptance(task TEXT PRIMARY KEY, token TEXT NOT NULL, goal_digest TEXT NOT NULL, evidence_digest TEXT NOT NULL)")
    def approve(self,task,goal,evidence,*,operator_confirmed=False):
        _identifier(task)
        if not accepted(goal,evidence,operator_confirmed=operator_confirmed):
            raise ValueError("Acceptance not established")
        def digest(value):
            return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")).hexdigest()
        g=goal_digest(goal)
        e=digest(sorted((v.criterion_id,v.passed,v.reference) for v in evidence))
        with closing(self._store._quota._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT token,state FROM dispatch WHERE task=?",(task,)).fetchone()
            if row is None or row[1]!="done":
                raise ValueError("Transport not completed")
            binding=db.execute("SELECT digest FROM dispatch_goal WHERE task=?",(task,)).fetchone()
            if binding!=(g,):
                raise ValueError("Missing or mismatched original goal")
            previous=db.execute("SELECT token,goal_digest,evidence_digest FROM dispatch_acceptance WHERE task=?",(task,)).fetchone()
            if previous is not None:
                if previous!=(row[0],g,e):
                    raise ValueError("Conflicting acceptance")
                return False
            db.execute("INSERT INTO dispatch_acceptance VALUES(?,?,?,?)",(task,row[0],g,e))
            return True
    def is_accepted(self,task):
        _identifier(task)
        with closing(self._store._quota._connect()) as db:
            return db.execute("SELECT 1 FROM dispatch_acceptance a JOIN dispatch d ON a.task=d.task AND a.token=d.token JOIN dispatch_goal g ON g.task=a.task AND g.digest=a.goal_digest WHERE a.task=? AND d.state='done'",(task,)).fetchone() is not None
