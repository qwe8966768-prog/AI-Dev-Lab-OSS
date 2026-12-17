"""Explicit operator evidence; AI prose cannot authorize acceptance."""
from dataclasses import dataclass
from development_goal import DevelopmentGoal
from provider import validate_text
from provider_registry import _identifier

@dataclass(frozen=True)
class Evidence:
    criterion_id: str
    passed: bool
    reference: str
    def __post_init__(self):
        _identifier(self.criterion_id)
        if type(self.passed) is not bool:
            raise ValueError("Explicit boolean required")
        validate_text(self.reference,"Evidence reference",4000)

def accepted(goal,evidence,*,operator_confirmed=False):
    if not isinstance(goal,DevelopmentGoal) or not isinstance(evidence,tuple) or type(operator_confirmed) is not bool:
        raise ValueError("Invalid acceptance input")
    if any(not isinstance(e,Evidence) for e in evidence):
        raise ValueError("Invalid evidence")
    ids={e.criterion_id for e in evidence}
    expected={c.criterion_id for c in goal.criteria}
    if len(ids)!=len(evidence) or ids-expected:
        raise ValueError("Duplicate or unknown evidence")
    return operator_confirmed and ids==expected and all(e.passed for e in evidence)
