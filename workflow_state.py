"""Single-process workflow state machine; no automatic execution."""
from workflow_plan import Plan
from workflow_acceptance import accepted

class Workflow:
    def __init__(self,plan):
        if not isinstance(plan,Plan):
            raise ValueError("Invalid plan")
        self._plan=plan
        self._attempts={}
        self._reason=None
        self._evidence=()
        self._roles=set()
        self._completed=set()
        self._active=None
        self._roles.clear()
        self._state="pending"
    @property
    def plan(self):
        return self._plan
    @property
    def reason(self):
        return self._reason
    @property
    def attempts(self):
        return dict(self._attempts)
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
        if self._attempts.get(task_id,0)>=self.plan.goal.max_rounds:
            raise ValueError("Round limit reached")
        self._attempts[task_id]=self._attempts.get(task_id,0)+1
        self._roles.clear()
        self._active=task_id
        self._state="running"
    def reserve_role(self,role):
        if self.state!="running" or role not in ("developer","reviewer","tester","manager") or role in self._roles:
            raise ValueError("Role already attempted or invalid")
        self._roles.add(role)
    def finish(self,task_id,*,operator_confirmed=False):
        if self.state!="running" or task_id!=self.active or operator_confirmed is not True:
            raise ValueError("Task completion not authorized")
        self._completed.add(task_id)
        self._active=None
        self._roles.clear()
        self._state="review" if len(self.completed)==len(self.plan.tasks) else "pending"
    def block(self,reason="manual"):
        if self.state!="running":
            raise ValueError("No active task")
        if reason not in ("manual","budget","ambiguous","interrupted"):
            raise ValueError("Invalid block reason")
        self._reason=reason
        self._state="blocked"
    def retry(self,*,operator_confirmed=False,worker_stopped=False):
        if self.state!="blocked" or operator_confirmed is not True or worker_stopped is not True:
            raise ValueError("Retry not authorized")
        if self._attempts[self.active]>=self.plan.goal.max_rounds:
            raise ValueError("Round limit reached")
        self._active=None
        self._roles.clear()
        self._reason=None
        self._state="pending"
    def approve(self,evidence,*,operator_confirmed=False):
        if self.state!="review" or not accepted(self.plan.goal,evidence,operator_confirmed=operator_confirmed):
            raise ValueError("Acceptance not established")
        self._evidence=evidence
        self._state="done"
