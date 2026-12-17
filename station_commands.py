"""Authenticated in-process command boundary; no network listener."""
import json
from station_auth import StationAuthenticator
from station_queue import StationQueue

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
    def execute(self,station,sequence,action,payload,signature):
        self._auth.consume(station,sequence,action,payload,signature)
        try:
            data=json.loads(payload.decode("utf-8"),object_pairs_hook=unique)
            if not isinstance(data,dict):
                raise ValueError("Invalid command")
            if action=="heartbeat" and not data:
                self._store.heartbeat(station,self._clock(),authorized=True)
                return {"ok":True}
            if action=="claim" and not data:
                claim=self._queue.claim(station,now=self._clock(),authorized=True)
                return {"claim":claim}
            if action=="finish" and set(data)=={"task","token","outcome"}:
                self._queue.finish(data["task"],station,data["token"],outcome=data["outcome"],authorized=True)
                return {"ok":True}
        except (ValueError,TypeError,RecursionError):
            raise ValueError("Command rejected") from None
        raise ValueError("Command rejected")
