"""Explicit requeue only when a budget denial preceded every completed stage."""
from contextlib import closing
from task_queue import connect, now
from output_budget import OutputBudget, BudgetExceeded

def requeue_budget_pause(path, task_id, *, expected_revision, budget,
                         max_output_tokens=1024, authorize=False):
    if authorize is not True:
        raise ValueError("Explicit authorization required")
    if type(expected_revision) is not int or not 2 <= expected_revision < 2**63-3:
        raise ValueError("Invalid revision")
    if not isinstance(budget, OutputBudget):
        raise ValueError("Invalid budget")
    if type(max_output_tokens) is not int or not 1 <= max_output_tokens <= 32768:
        raise ValueError("Invalid output cap")
    if budget.snapshot().remaining < max_output_tokens:
        raise BudgetExceeded("Insufficient output budget")
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='claim_outcomes'").fetchone()
        if not exists:
            raise ValueError("Missing outcome")
        row = db.execute("SELECT status,reason,stopped_role,stage_count FROM claim_outcomes WHERE task_id=? AND revision=?", (task_id,expected_revision-1)).fetchone()
        if row is None or tuple(row) != ("blocked","budget_exceeded","developer",0):
            raise ValueError("Manual review required; no replay")
        exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='stage_journal'").fetchone()
        if exists and db.execute("SELECT 1 FROM stage_journal WHERE task_id=? AND revision=?", (task_id,expected_revision-1)).fetchone():
            raise ValueError("Saved stages require manual review")
        changed = db.execute("UPDATE tasks SET state='pending',revision=revision+1,updated_utc=? WHERE id=? AND state='blocked' AND revision=?", (now(),task_id,expected_revision))
        if changed.rowcount != 1:
            raise ValueError("Task missing or stale")
