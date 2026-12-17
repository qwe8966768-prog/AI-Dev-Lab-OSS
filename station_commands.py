"""Authenticated in-process command boundary; no network listener."""
import json
from contextlib import closing
from station_auth import StationAuthenticator
from station_queue import StationQueue
from station_response import encode_response,response_mac

def unique(pairs):
    result={}
    for k,v in pairs:
        if k in result:
            raise ValueError("Duplicate field")
        result[k]=v
    return result

class StationCommands:
    def __init__(self,store,key_lookup,clock):
        if not callable(clock):
            raise ValueError("Invalid clock")
        self._auth=StationAuthenticator(store,key_lookup)
        self._queue=StationQueue(store)
        self._store=store
        self._clock=clock
        with closing(store._connect()) as db,db:
            db.execute("CREATE TABLE IF NOT EXISTS station_receipt(station TEXT PRIMARY KEY, sequence INTEGER NOT NULL, action TEXT NOT NULL, task TEXT)")
    def execute(self,station,sequence,action,payload,signature):
        return self._transaction(station,sequence,action,payload,signature,signed=False)
    def execute_signed(self,station,sequence,action,payload,signature):
        return self._transaction(station,sequence,action,payload,signature,signed=True)
    def revoke(self,station,*,authorized=False):
        self._auth.revoke(station,authorized=authorized)
    def _transaction(self,station,sequence,action,payload,signature,*,signed):
        with closing(self._store._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            key=self._auth._consume(db,station,sequence,action,payload,signature)
            db.execute("SAVEPOINT command")
            try:
                result=self._execute(db,station,action,payload)
            except ValueError:
                db.execute("ROLLBACK TO command")
                db.execute("RELEASE command")
                result=None
            else:
                db.execute("RELEASE command")
                if action!="status":
                    claim=result.get("claim")
                    task=claim[0] if claim else (json.loads(payload)["task"] if action=="finish" else None)
                    db.execute("INSERT INTO station_receipt VALUES(?,?,?,?) ON CONFLICT(station) DO UPDATE SET sequence=excluded.sequence,action=excluded.action,task=excluded.task",(station,sequence,action,task))
                if signed:
                    body=encode_response(result)
                    result=(body,response_mac(key,station,sequence,action,payload,body))
        if result is None:
            raise ValueError("Command rejected")
        return result
    def _execute(self,db,station,action,payload):
        try:
            data=json.loads(payload.decode("utf-8"),object_pairs_hook=unique)
            if not isinstance(data,dict):
                raise ValueError("Invalid command")
            if action=="status" and not data:
                row=db.execute("SELECT sequence,action,task FROM station_receipt WHERE station=?",(station,)).fetchone()
                if row is None:
                    return {"receipt":None}
                state=None
                if row[2] is not None:
                    current=db.execute("SELECT state FROM station_tasks WHERE id=? AND station=?",(row[2],station)).fetchone()
                    state=current[0] if current else None
                return {"receipt":{"sequence":row[0],"action":row[1],"task":row[2],"state":state}}
            if action=="heartbeat" and not data:
                self._store._heartbeat(db,station,self._clock(),authorized=True)
                return {"ok":True}
            if action=="claim" and not data:
                claim=self._queue._claim(db,station,now=self._clock(),authorized=True)
                return {"claim":claim}
            if action=="finish" and set(data)=={"task","token","outcome"}:
                self._queue._finish(db,data["task"],station,data["token"],outcome=data["outcome"],authorized=True)
                return {"ok":True}
        except (ValueError,TypeError,RecursionError):
            raise ValueError("Command rejected") from None
        raise ValueError("Command rejected")
