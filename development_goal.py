"""Immutable development goals; no execution or automatic approval."""
from dataclasses import dataclass
from provider import validate_text
from provider_registry import _identifier

@dataclass(frozen=True)
class AcceptanceCriterion:
    criterion_id: str
    description: str
    def __post_init__(self):
        _identifier(self.criterion_id)
        validate_text(self.description,"Criterion",4000)

@dataclass(frozen=True)
class DevelopmentGoal:
    goal_id: str
    objective: str
    criteria: tuple[AcceptanceCriterion,...]
    max_rounds: int = 3
    def __post_init__(self):
        _identifier(self.goal_id)
        validate_text(self.objective,"Objective",16000)
        if not isinstance(self.criteria,tuple) or not 1<=len(self.criteria)<=32:
            raise ValueError("Expected 1 to 32 immutable criteria")
        if any(not isinstance(c,AcceptanceCriterion) for c in self.criteria):
            raise ValueError("Invalid criterion")
        if len({c.criterion_id for c in self.criteria})!=len(self.criteria):
            raise ValueError("Duplicate criterion")
        if type(self.max_rounds) is not int or not 1<=self.max_rounds<=10:
            raise ValueError("Invalid round limit")
