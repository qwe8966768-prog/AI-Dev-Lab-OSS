"""Atomic local coordinator reservations; no remote execution."""
from contextlib import closing
from uuid import uuid4
import json
from workstation_store import WorkstationStore
from workstation import Workstation,availability
from provider_registry import _identifier

class StationQueue:
    def __init__(self,store):
        if not isinstance(store,WorkstationStore):
            raise ValueError("Invalid registry")
        self._store=store
        with closing(store._connect()) as db,db:
            db.execute("CREATE TABLE IF NOT EXISTS station_tasks(id TEXT PRIMARY KEY, capability TEXT NOT NULL, priority INTEGER NOT NULL, state TEXT NOT NULL CHECK(state IN ('pending','running','done','uncertain')), station TEXT, token TEXT UNIQUE)")
            db.execute("CREATE INDEX IF NOT EXISTS station_task_capacity ON station_tasks(station,state)")
            db.execute("CREATE INDEX IF NOT EXISTS station_task_pending ON station_tasks(state,capability,priority,id)")
    def submit(self,task,capability,*,priority=0,authorized=False):
        _identifier(task)
        _identifier(capability)
        if authorized is not True or type(priority) is not int or not 0<=priority<=100:
            raise ValueError("Invalid submission")
        with closing(self._store._connect()) as db,db:
            db.execute("INSERT INTO station_tasks VALUES(?,?,?,'pending',NULL,NULL)",(task,capability,priority))
    def claim(self,station,*,now,max_age=60,authorized=False):
        with closing(self._store._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            return self._claim(db,station,now=now,max_age=max_age,authorized=authorized)
    def _claim(self,db,station,*,now,max_age=60,authorized=False):
        _identifier(station)
        availability(now,now,max_age)
        if authorized is not True:
            raise ValueError("Claim not authorized")
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='station_revoked'").fetchone() and db.execute("SELECT 1 FROM station_revoked WHERE id=?",(station,)).fetchone():
            return None
        row=db.execute("SELECT capabilities,slots,seen FROM stations WHERE id=?",(station,)).fetchone()
        if row is None or row[2] is None or availability(row[2],now,max_age)!="online":
            return None
        w=Workstation(station,tuple(json.loads(row[0])),row[1])
        used=db.execute("SELECT COUNT(*) FROM station_tasks WHERE station=? AND state IN ('running','uncertain')",(station,)).fetchone()[0]
        if used>=w.slots:
            return None
        marks=",".join("?" for _ in w.capabilities)
        task=db.execute("SELECT id FROM station_tasks WHERE state='pending' AND capability IN ("+marks+") ORDER BY priority DESC,id LIMIT 1",w.capabilities).fetchone()
        if task is None:
            return None
        token=uuid4().hex
        db.execute("UPDATE station_tasks SET state='running',station=?,token=? WHERE id=?",(station,token,task[0]))
        return task[0],token
    def finish(self,task,station,token,*,outcome,authorized=False):
        with closing(self._store._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            return self._finish(db,task,station,token,outcome=outcome,authorized=authorized)
    def _finish(self,db,task,station,token,*,outcome,authorized=False):
        _identifier(task)
        _identifier(station)
        if authorized is not True or outcome not in ("done","uncertain") or not isinstance(token,str):
            raise ValueError("Invalid completion")
        cur=db.execute("UPDATE station_tasks SET state=? WHERE id=? AND station=? AND token=? AND state='running'",(outcome,task,station,token))
        if cur.rowcount!=1:
            raise ValueError("Stale claim")
    def status(self,task):
        _identifier(task)
        with closing(self._store._connect()) as db:
            return db.execute("SELECT state,station FROM station_tasks WHERE id=?",(task,)).fetchone()

    def mark_stale(self,*,now,max_age=60,authorized=False):
        availability(now,now,max_age)
        if authorized is not True:
            raise ValueError("Sweep not authorized")
        with closing(self._store._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM stations WHERE seen>? LIMIT 1",(now,)).fetchone():
                raise ValueError("Sweep time precedes heartbeat")
            cur=db.execute("UPDATE station_tasks SET state='uncertain' WHERE state='running' AND NOT EXISTS (SELECT 1 FROM stations s WHERE s.id=station_tasks.station AND s.seen BETWEEN ? AND ?)",(now-max_age,now))
            return cur.rowcount
    def recover(self,task,station,token,*,worker_stopped=False,allow_repeat=False,authorized=False):
        _identifier(task)
        _identifier(station)
        if authorized is not True or worker_stopped is not True or allow_repeat is not True or not isinstance(token,str):
            raise ValueError("Explicit recovery required")
        with closing(self._store._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            cur=db.execute("UPDATE station_tasks SET state='pending',station=NULL,token=NULL WHERE id=? AND station=? AND token=? AND state='uncertain'",(task,station,token))
            if cur.rowcount!=1:
                raise ValueError("Stale recovery")
    def report(self):
        with closing(self._store._connect()) as db,db:
            db.execute("BEGIN")
            counts=dict(db.execute("SELECT state,COUNT(*) FROM station_tasks GROUP BY state"))
            stations=db.execute("SELECT s.id,s.slots,s.seen,COUNT(t.id) FROM stations s LEFT JOIN station_tasks t ON t.station=s.id AND t.state IN ('running','uncertain') GROUP BY s.id,s.slots,s.seen ORDER BY s.id").fetchall()
            return {"tasks":{k:counts.get(k,0) for k in ("pending","running","done","uncertain")},"stations":[{"id":i,"slots":n,"seen":seen,"reserved":used} for i,n,seen,used in stations]}
