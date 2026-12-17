"""Read-only recovery inspection and explicit reconciliation without replay."""
from contextlib import closing
import json
from task_queue import connect, transition
from collaboration import STAGES
from provider import Response
from provider_registry import _identifier


def inspect_interrupted(path, task_id, *, expected_revision):
    if type(expected_revision) is not int or expected_revision < 0:
        raise ValueError("Invalid revision")
    with closing(connect(path, readonly=True)) as db:
        db.execute("BEGIN")
        row = db.execute("SELECT state, revision FROM tasks WHERE id=?", (task_id,)).fetchone()
        if row is None or row["state"] != "in_progress" or row["revision"] != expected_revision:
            raise ValueError("Task missing or stale")
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='stage_journal'").fetchone()
        rows = list(db.execute("SELECT stage,payload FROM stage_journal WHERE task_id=? AND revision=? ORDER BY stage", (task_id, expected_revision))) if exists else []
        for index, saved in enumerate(rows):
            try:
                data = json.loads(saved["payload"])
                if index >= len(STAGES) or saved["stage"] != index or data["role_id"] != STAGES[index]:
                    raise ValueError("Invalid stage order")
                _identifier(data["provider_id"])
                Response(**data["response"])
            except (ValueError, TypeError, KeyError, IndexError):
                raise ValueError("Invalid saved stage") from None
    return {"revision": expected_revision, "saved_roles": STAGES[:len(rows)],
            "next_role": STAGES[len(rows)] if len(rows) < len(STAGES) else None,
            "requires_operator": True}


def reconcile_interrupted(path, task_id, *, expected_revision, worker_stopped=False):
    """Move an abandoned claim to blocked, retaining its journal. Never replay."""
    if worker_stopped is not True:
        raise ValueError("Confirm the previous worker has stopped")
    report = inspect_interrupted(path, task_id, expected_revision=expected_revision)
    transition(path, task_id, "in_progress", "blocked", expected_revision=expected_revision)
    return report
