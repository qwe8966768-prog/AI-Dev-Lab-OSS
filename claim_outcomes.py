"""Atomic terminal claim metadata, without automatic replay."""
from contextlib import closing
from task_queue import connect, now
from collaboration import CollaborationResult, STAGES

def finish_claim(path, task_id, revision, result):
    if type(revision) is not int or not 0 <= revision < 2**63-1:
        raise ValueError("Invalid revision")
    if not isinstance(result, CollaborationResult):
        raise ValueError("Invalid result")
    if result.status not in ("completed", "blocked", "step_limit"):
        raise ValueError("Invalid status")
    if result.error_code not in (None, "budget_exceeded", "provider_unavailable", "invalid_response", "provider_error", "request_rejected"):
        raise ValueError("Invalid reason")
    if result.stopped_role not in (None, *STAGES):
        raise ValueError("Invalid role")
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("CREATE TABLE IF NOT EXISTS claim_outcomes (task_id TEXT NOT NULL, revision INTEGER NOT NULL, status TEXT NOT NULL, reason TEXT, stopped_role TEXT, stage_count INTEGER NOT NULL, PRIMARY KEY(task_id, revision))")
        changed = db.execute("UPDATE tasks SET state='blocked', revision=revision+1, updated_utc=? WHERE id=? AND state='in_progress' AND revision=?", (now(),task_id,revision))
        if changed.rowcount != 1:
            raise ValueError("Claim changed")
        db.execute("INSERT INTO claim_outcomes VALUES (?,?,?,?,?,?)", (task_id,revision,result.status,result.error_code,result.stopped_role,len(result.stages)))

def read_outcome(path, task_id, revision):
    with closing(connect(path, readonly=True)) as db:
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='claim_outcomes'").fetchone()
        if not exists:
            return None
        row = db.execute("SELECT * FROM claim_outcomes WHERE task_id=? AND revision=?", (task_id,revision)).fetchone()
        return dict(row) if row else None
