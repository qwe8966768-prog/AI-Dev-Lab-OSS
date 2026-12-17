"""Single-host SQLite workstation registry; explicit operator enrollment."""
import sqlite3
from pathlib import Path
from contextlib import closing
import json
from workstation import Workstation,availability
from provider_registry import _identifier

class WorkstationStore:
    def __init__(self,path):
        self.path=Path(path).resolve(strict=True)
        with closing(self._connect()) as db:
            db.execute("SELECT id,capabilities,slots,seen FROM stations LIMIT 0")
    @classmethod
    def initialize(cls,path):
        p=Path(path).resolve()
        with p.open("xb"):
            pass
        try:
            with closing(sqlite3.connect(p)) as db,db:
                db.execute("CREATE TABLE stations(id TEXT PRIMARY KEY, capabilities TEXT NOT NULL, slots INTEGER NOT NULL, seen INTEGER)")
                db.execute("PRAGMA user_version=1")
            return cls(p)
        except BaseException:
            p.unlink()
            raise
    def _connect(self):
        db=sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True)
        if db.execute("PRAGMA user_version").fetchone()!=(1,):
            db.close()
            raise ValueError("Invalid registry schema")
        return db
    def enroll(self,station,*,authorized=False):
        if not isinstance(station,Workstation) or authorized is not True:
            raise ValueError("Enrollment not authorized")
        with closing(self._connect()) as db,db:
            db.execute("INSERT INTO stations VALUES(?,?,?,NULL)",(station.station_id,json.dumps(station.capabilities),station.slots))
    def heartbeat(self,station_id,now,*,authorized=False):
        with closing(self._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            return self._heartbeat(db,station_id,now,authorized=authorized)
    def _heartbeat(self,db,station_id,now,*,authorized=False):
        _identifier(station_id)
        if authorized is not True or type(now) is not int or now<0:
            raise ValueError("Invalid heartbeat")
        cur=db.execute("UPDATE stations SET seen=? WHERE id=? AND (seen IS NULL OR seen<?)",(now,station_id,now))
        if cur.rowcount!=1:
            raise ValueError("Unknown station or non-increasing heartbeat")
    def candidates(self,capability,now,*,max_age=60):
        _identifier(capability)
        availability(now,now,max_age)
        with closing(self._connect()) as db:
            rows=db.execute("SELECT id,capabilities,slots,seen FROM stations ORDER BY id").fetchall()
        result=[]
        for ident,caps,slots,seen in rows:
            station=Workstation(ident,tuple(json.loads(caps)),slots)
            if seen is not None and availability(seen,now,max_age)=="online" and capability in station.capabilities:
                result.append(station)
        return tuple(result)
