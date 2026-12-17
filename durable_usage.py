"""Explicit durable usage events with immutable historical rate snapshots."""
import sqlite3
import os
import re
from pathlib import Path
from contextlib import closing
from usage_ledger import UsageLedger
from cost_estimate import Rate, estimate

def initialize(path):
    path = Path(path)
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    try:
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("CREATE TABLE usage_events (event_id TEXT PRIMARY KEY, provider TEXT NOT NULL, status TEXT NOT NULL, input_tokens INTEGER, output_tokens INTEGER, input_rate TEXT, output_rate TEXT)")
            db.execute("PRAGMA user_version=1")
    except BaseException:
        path.unlink(missing_ok=True)
        raise

def connect(path, readonly=False):
    db = sqlite3.connect(Path(path).resolve().as_uri()+"?mode="+("ro" if readonly else "rw"), uri=True)
    if db.execute("PRAGMA user_version").fetchone()[0] != 1:
        db.close()
        raise ValueError("Unsupported usage schema")
    return db

def record(path, event_id, provider, status, input_tokens=None, output_tokens=None, *, rate=None):
    if not isinstance(event_id,str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}",event_id):
        raise ValueError("Invalid event ID")
    if rate is not None and not isinstance(rate,Rate):
        raise ValueError("Invalid rate")
    ledger = UsageLedger()
    ledger.record(provider,status,input_tokens,output_tokens)
    if any(n is not None and n >= 2**63 for n in (input_tokens,output_tokens)):
        raise ValueError("Usage exceeds storage limit")
    if status == "unavailable":
        input_tokens = output_tokens = 0
    values = (event_id,provider,status,input_tokens,output_tokens,
              rate.input_per_million if rate else None,rate.output_per_million if rate else None)
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute("SELECT * FROM usage_events WHERE event_id=?",(event_id,)).fetchone()
        if old is not None:
            if old != values:
                raise ValueError("Conflicting event ID")
            return False
        db.execute("INSERT INTO usage_events VALUES (?,?,?,?,?,?,?)",values)
        return True

def read_events(path):
    with closing(connect(path,True)) as db:
        return tuple(db.execute("SELECT * FROM usage_events ORDER BY event_id"))

def historical_estimates(path):
    """Return per-event estimates; never reprice earlier events."""
    result = {}
    for event_id,provider,status,i,o,ir,orr in read_events(path):
        ledger = UsageLedger()
        ledger.record(provider,status,i,o)
        rates = {} if ir is None and orr is None else {provider:Rate(ir,orr)}
        result[event_id] = estimate(ledger,rates)
    return result
