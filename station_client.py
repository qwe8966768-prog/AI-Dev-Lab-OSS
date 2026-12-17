"""Local durable client sequence and authenticated transport contract."""
import sqlite3
from threading import Lock
from contextlib import contextmanager
from uuid import uuid4
from contextlib import closing
from pathlib import Path
from provider_registry import _identifier
from station_protocol import sign
from station_response import verify_response,encode_response
from station_commands import unique
import json

class ClientSequence:
    def __init__(self,path,station):
        _identifier(station)
        self.path=Path(path).resolve()
        self.station=station
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("CREATE TABLE IF NOT EXISTS client_sequence(id TEXT PRIMARY KEY, last INTEGER NOT NULL)")
            db.execute("INSERT OR IGNORE INTO client_sequence VALUES(?,0)",(station,))
            db.execute("CREATE TABLE IF NOT EXISTS client_owner(id TEXT PRIMARY KEY, token TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS client_uncertain(id TEXT PRIMARY KEY)")
    @contextmanager
    def exclusive(self):
        token=uuid4().hex
        with closing(sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT 1 FROM client_owner WHERE id=?",(self.station,)).fetchone():
                raise RuntimeError("Client occupied; explicit reconciliation required")
            db.execute("INSERT INTO client_owner VALUES(?,?)",(self.station,token))
        try:
            yield
        finally:
            with closing(sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True)) as db,db:
                cur=db.execute("DELETE FROM client_owner WHERE id=? AND token=?",(self.station,token))
                if cur.rowcount!=1:
                    raise RuntimeError("Client ownership lost")
    def ownership(self):
        with closing(sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True)) as db:
            row=db.execute("SELECT token FROM client_owner WHERE id=?",(self.station,)).fetchone()
            return row[0] if row else None
    def recover(self,token,*,authorized=False,worker_stopped=False):
        if authorized is not True or worker_stopped is not True or not isinstance(token,str):
            raise ValueError("Explicit recovery required")
        with closing(sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            cur=db.execute("DELETE FROM client_owner WHERE id=? AND token=?",(self.station,token))
            if cur.rowcount!=1:
                raise RuntimeError("Stale recovery")
            db.execute("INSERT OR IGNORE INTO client_uncertain VALUES(?)",(self.station,))
    def uncertain(self):
        with closing(sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True)) as db:
            return db.execute("SELECT 1 FROM client_uncertain WHERE id=?",(self.station,)).fetchone() is not None
    def mark_uncertain(self):
        with closing(sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True)) as db,db:
            db.execute("INSERT OR IGNORE INTO client_uncertain VALUES(?)",(self.station,))
    def acknowledge(self,*,authorized=False,reconciled=False):
        if authorized is not True or reconciled is not True:
            raise ValueError("Explicit reconciliation required")
        with self.exclusive():
            with closing(sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True)) as db,db:
                db.execute("DELETE FROM client_uncertain WHERE id=?",(self.station,))
    def next(self):
        with closing(sqlite3.connect(self.path.as_uri()+"?mode=rw",uri=True)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            row=db.execute("SELECT last FROM client_sequence WHERE id=?",(self.station,)).fetchone()
            if row is None or not 0<=row[0]<2**63-1:
                raise ValueError("Invalid sequence state")
            n=row[0]+1
            db.execute("UPDATE client_sequence SET last=? WHERE id=?",(n,self.station))
            return n

class StationClient:
    def __init__(self,sequence,key,transport):
        if not isinstance(sequence,ClientSequence) or not isinstance(key,bytes) or len(key)!=32 or not callable(transport):
            raise ValueError("Invalid client")
        self._sequence=sequence
        self._key=key
        self._transport=transport
        self._lock=Lock()
    def request(self,action,data):
        with self._lock,self._sequence.exclusive():
            return self._request(action,data)
    def _request(self,action,data):
        if not isinstance(data,dict):
            raise ValueError("Invalid request")
        if action!="status" and self._sequence.uncertain():
            raise RuntimeError("Reconciliation required")
        payload=encode_response(data)
        station=self._sequence.station
        n=self._sequence.next()
        signature=sign(self._key,station,n,action,payload)
        if action!="status":
            self._sequence.mark_uncertain()
        try:
            body,mac=self._transport(station,n,action,payload,signature)
            if not verify_response(self._key,station,n,action,payload,body,mac):
                raise ValueError("Invalid response")
            result=json.loads(body.decode("utf-8"),object_pairs_hook=unique)
            if not isinstance(result,dict):
                raise ValueError("Invalid response")
            if action!="status":
                with closing(sqlite3.connect(self._sequence.path.as_uri()+"?mode=rw",uri=True)) as db,db:
                    db.execute("DELETE FROM client_uncertain WHERE id=?",(station,))
            return result
        except Exception:
            raise RuntimeError("Request outcome uncertain; do not retry automatically") from None
