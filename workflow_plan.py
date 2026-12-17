"""Bounded, deterministic task dependency graph."""
from dataclasses import dataclass
from provider import validate_text
from provider_registry import _identifier
from development_goal import DevelopmentGoal

@dataclass(frozen=True)
class Task:
    task_id: str
    description: str
    dependencies: tuple[str,...]=()
    def __post_init__(self):
        _identifier(self.task_id)
        validate_text(self.description,"Task",8000)
        if not isinstance(self.dependencies,tuple):
            raise ValueError("Immutable dependencies required")
        for dep in self.dependencies:
            _identifier(dep)
        if self.task_id in self.dependencies or len(set(self.dependencies))!=len(self.dependencies):
            raise ValueError("Invalid dependencies")

@dataclass(frozen=True)
class Plan:
    goal: DevelopmentGoal
    tasks: tuple[Task,...]
    def __post_init__(self):
        if not isinstance(self.goal,DevelopmentGoal) or not isinstance(self.tasks,tuple) or not 1<=len(self.tasks)<=128:
            raise ValueError("Invalid plan")
        if any(not isinstance(t,Task) for t in self.tasks):
            raise ValueError("Invalid task")
        ids={t.task_id for t in self.tasks}
        if len(ids)!=len(self.tasks) or any(set(t.dependencies)-ids for t in self.tasks):
            raise ValueError("Duplicate or missing task")
        done=set()
        while len(done)<len(ids):
            ready=self.ready(done)
            if not ready:
                raise ValueError("Cyclic dependencies")
            done.update(t.task_id for t in ready)
    def ready(self,completed):
        done=set(completed)
        if done-{t.task_id for t in self.tasks}:
            raise ValueError("Unknown completed task")
        if any(t.task_id in done and not set(t.dependencies)<=done for t in self.tasks):
            raise ValueError("Inconsistent completed tasks")
        return tuple(t for t in self.tasks if t.task_id not in done and set(t.dependencies)<=done)
