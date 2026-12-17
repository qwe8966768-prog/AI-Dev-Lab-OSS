"""Single-process workflow state machine; no automatic execution."""
from workflow_plan import Plan
from workflow_acceptance import accepted

class Workflow:
    def __init__(self,plan):
        if not isinstance(plan,Plan):
            raise ValueError("Invalid plan")
        self.plan=plan
        self._completed=set()
        self._active=None
        self._state="pending"
    @property
    def state(self):
        return self._state
    @property
    def active(self):
        return self._active
    @property
    def completed(self):
        return frozenset(self._completed)
    def claim(self,task_id):
        if self.state!="pending" or task_id not in {t.task_id for t in self.plan.ready(self.completed)}:
            raise ValueError("Task not ready")
        self._active=task_id
        self._state="running"
    def finish(self,task_id,*,operator_confirmed=False):
        if self.state!="running" or task_id!=self.active or operator_confirmed is not True:
            raise ValueError("Task completion not authorized")
        self._completed.add(task_id)
        self._active=None
        self._state="review" if len(self.completed)==len(self.plan.tasks) else "pending"
    def block(self):
        if self.state!="running":
            raise ValueError("No active task")
        self._state="blocked"
    def approve(self,evidence,*,operator_confirmed=False):
        if self.state!="review" or not accepted(self.plan.goal,evidence,operator_confirmed=operator_confirmed):
            raise ValueError("Acceptance not established")
        self._state="done"
