"""Persistent monotonic replay guard. Consumes before dispatch, never retries."""
from contextlib import closing
from workstation_store import WorkstationStore
from station_protocol import verify

class StationAuthenticator:
    def __init__(self,store,key_lookup):
        if not isinstance(store,WorkstationStore) or not callable(key_lookup):
            raise ValueError("Invalid authenticator")
        self._store=store
        self._lookup=key_lookup
        with closing(store._connect()) as db,db:
            db.execute("CREATE TABLE IF NOT EXISTS station_sequence(id TEXT PRIMARY KEY, last INTEGER NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS station_revoked(id TEXT PRIMARY KEY)")
    def consume(self,station,sequence,action,payload,signature):
        with closing(self._store._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            self._consume(db,station,sequence,action,payload,signature)
    def _consume(self,db,station,sequence,action,payload,signature):
        from provider_registry import _identifier
        _identifier(station)
        if db.execute("SELECT 1 FROM station_revoked WHERE id=?",(station,)).fetchone():
            raise ValueError("Authentication failed")
        key=self._lookup(station)
        if key is None or not verify(key,station,sequence,action,payload,signature):
            raise ValueError("Authentication failed")
        if not db.execute("SELECT 1 FROM stations WHERE id=?",(station,)).fetchone():
            raise ValueError("Authentication failed")
        cur=db.execute("INSERT INTO station_sequence VALUES(?,?) ON CONFLICT(id) DO UPDATE SET last=excluded.last WHERE excluded.last>station_sequence.last",(station,sequence))
        if cur.rowcount!=1:
            raise ValueError("Replay or out-of-order request")
        return key
    def revoke(self,station,*,authorized=False):
        from provider_registry import _identifier
        _identifier(station)
        if authorized is not True:
            raise ValueError("Revocation not authorized")
        with closing(self._store._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            if not db.execute("SELECT 1 FROM stations WHERE id=?",(station,)).fetchone():
                raise ValueError("Unknown station")
            db.execute("INSERT OR IGNORE INTO station_revoked VALUES(?)",(station,))
            if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='station_tasks'").fetchone():
                db.execute("UPDATE station_tasks SET state='uncertain' WHERE station=? AND state='running'",(station,))
