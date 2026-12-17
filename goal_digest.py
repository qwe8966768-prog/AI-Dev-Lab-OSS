"""Canonical digest for immutable development goals."""
import hashlib
import json
from development_goal import DevelopmentGoal

def goal_digest(goal):
    if not isinstance(goal,DevelopmentGoal):
        raise ValueError("Invalid goal")
    value=[goal.goal_id,goal.objective,goal.max_rounds,[(c.criterion_id,c.description) for c in goal.criteria]]
    return hashlib.sha256(json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")).hexdigest()
