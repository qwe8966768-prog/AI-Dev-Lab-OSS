"""Explicit queue claim and draft collaboration; never marks software done."""
from contextlib import closing
from task_queue import connect, transition
from collaboration import collaborate
from role_router import RoleRouter
from provider import Message, Request
from stage_journal import initialize_journal, record_stage
from claim_outcomes import finish_claim


def run_pending(path, task_id, router, *, expected_revision,
                max_output_tokens=1024, max_attempts=1, persist_stages=False):
    if type(persist_stages) is not bool:
        raise ValueError("Invalid persistence opt-in")
    if not isinstance(router, RoleRouter):
        raise ValueError("Invalid router")
    if type(expected_revision) is not int or not 0 <= expected_revision < 2**63-2:
        raise ValueError("Invalid revision")
    if type(max_attempts) is not int or not 1 <= max_attempts <= 3:
        raise ValueError("Invalid attempt limit")
    with closing(connect(path, readonly=True)) as db:
        row = db.execute("SELECT title, next_step, state, revision FROM tasks WHERE id=?", (task_id,)).fetchone()
    if row is None or row["state"] != "pending" or row["revision"] != expected_revision:
        raise ValueError("Task missing or stale")
    task = row["title"] + ("\nNext step: " + row["next_step"] if row["next_step"] else "")
    Request((Message("user", task),), max_output_tokens)
    if persist_stages:
        initialize_journal(path)
    transition(path, task_id, "pending", "in_progress", expected_revision=expected_revision)
    # No database lock is held during adapter calls. A crash leaves the claim
    # in progress for explicit operator reconciliation, never automatic replay.
    result = collaborate(router, task, max_output_tokens=max_output_tokens,
                         max_attempts=max_attempts,
                         on_stage=(lambda stage: record_stage(path, task_id, expected_revision+1, stage)) if persist_stages else None)
    # Drafts are returned in memory and optionally journaled. Human verification is mandatory.
    finish_claim(path, task_id, expected_revision+1, result)
    return result
