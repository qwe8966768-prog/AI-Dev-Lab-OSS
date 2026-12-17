"""Operator-managed in-memory station keys; no secret persistence."""
from threading import RLock
from provider_registry import _identifier
class StationKeys:
    def __init__(self):
        self._keys={}
        self._lock=RLock()
    def configure(self,station,key,*,authorized=False):
        _identifier(station)
        if authorized is not True or not isinstance(key,bytes) or len(key)!=32:
            raise ValueError("Invalid key configuration")
        with self._lock:
            if any(k==key for s,k in self._keys.items() if s!=station):
                raise ValueError("Key reuse")
            self._keys[station]=key
    def revoke(self,station,*,authorized=False):
        _identifier(station)
        if authorized is not True:
            raise ValueError("Revocation not authorized")
        with self._lock:
            self._keys.pop(station,None)
    def lookup(self,station):
        with self._lock:
            return self._keys.get(station)
