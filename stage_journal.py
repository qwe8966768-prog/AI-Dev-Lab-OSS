"""Opt-in private stage journal in the existing queue database."""
from contextlib import closing
from dataclasses import asdict
import json
from task_queue import connect
from collaboration import STAGES, StageResult


def initialize_journal(path):
    with closing(connect(path)) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS stage_journal (task_id TEXT NOT NULL, revision INTEGER NOT NULL, stage INTEGER NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(task_id, revision, stage))")


def record_stage(path, task_id, revision, stage):
    if not isinstance(stage, StageResult) or stage.role_id not in STAGES:
        raise ValueError("Invalid stage")
    index = STAGES.index(stage.role_id)
    payload = json.dumps(asdict(stage), ensure_ascii=False)
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT state, revision FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None or row["state"] != "in_progress" or row["revision"] != revision:
            raise ValueError("Claim changed")
        count = db.execute("SELECT COUNT(*) FROM stage_journal WHERE task_id=? AND revision=?", (task_id, revision)).fetchone()[0]
        if count != index:
            raise ValueError("Stage out of order or duplicate")
        db.execute("INSERT INTO stage_journal VALUES (?, ?, ?, ?)", (task_id, revision, index, payload))


def read_stages(path, task_id, revision):
    with closing(connect(path, readonly=True)) as db:
        rows = db.execute("SELECT payload FROM stage_journal WHERE task_id=? AND revision=? ORDER BY stage", (task_id, revision))
        return tuple(json.loads(row[0]) for row in rows)
