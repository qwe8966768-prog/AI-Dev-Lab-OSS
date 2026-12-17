"""Metadata-only workflow progress; no task text or evidence references."""
from workflow_state import Workflow

def report(workflow):
    if not isinstance(workflow,Workflow):
        raise ValueError("Invalid workflow")
    total=len(workflow.plan.tasks)
    completed=len(workflow.completed)
    return dict(state=workflow.state,total_tasks=total,completed_tasks=completed,
                ready_tasks=len(workflow.plan.ready(workflow.completed)) if workflow.state=="pending" else 0,
                attempts=sum(workflow.attempts.values()),block_reason=workflow.reason,
                accepted=workflow.state=="done")
