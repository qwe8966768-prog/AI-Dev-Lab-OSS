"""Route one active task to offline roles; outputs are proposals only."""
from workflow_state import Workflow
from role_router import RoleRouter
from provider import Request,Message
from output_budget import BudgetExceeded

def propose(workflow,router,role,*,max_output_tokens=1024):
    if not isinstance(workflow,Workflow) or not isinstance(router,RoleRouter) or workflow.state!="running":
        raise ValueError("No active workflow")
    if role not in ("developer","reviewer","tester","manager"):
        raise ValueError("Invalid role")
    task=next(t for t in workflow.plan.tasks if t.task_id==workflow.active)
    request=Request((Message("user",workflow.plan.goal.objective),Message("user",task.description)),max_output_tokens)
    workflow.reserve_role(role)
    try:
        return router.dispatch(role,request,allow_external=False,max_attempts=1)
    except BudgetExceeded:
        workflow.block('budget')
        raise
    except BaseException:
        workflow.block('ambiguous')
        raise
