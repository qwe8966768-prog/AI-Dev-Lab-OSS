"""Private, exclusive JSON snapshots; restored running claims are blocked."""
import json
import os
from pathlib import Path
from dataclasses import asdict
from development_goal import DevelopmentGoal,AcceptanceCriterion
from workflow_plan import Plan,Task
from workflow_state import Workflow
from workflow_acceptance import Evidence,accepted

def encode(workflow):
    if not isinstance(workflow,Workflow):
        raise ValueError("Invalid workflow")
    data=dict(version=1,plan=asdict(workflow.plan),state=workflow.state,active=workflow.active,
              completed=sorted(workflow.completed),attempts=workflow.attempts,reason=workflow.reason,
              evidence=[asdict(e) for e in workflow._evidence])
    payload=json.dumps(data,ensure_ascii=False,allow_nan=False).encode("utf-8")
    if len(payload)>4*1024*1024:
        raise ValueError("Snapshot too large")
    return payload

def save(workflow,path):
    payload=encode(workflow)
    import tempfile
    path=Path(path)
    fd,tmp=tempfile.mkstemp(prefix=".workflow-",suffix=".tmp",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.link(tmp,path)
    finally:
        os.unlink(tmp)

def _unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ValueError('Duplicate snapshot key')
        result[key]=value
    return result

def load(path):
    with open(path,"rb") as f:
        raw=f.read(4*1024*1024+1)
    return decode(raw)

def decode(raw):
    if not isinstance(raw,bytes) or len(raw)>4*1024*1024:
        raise ValueError("Invalid snapshot size")
    try:
        return _restore(json.loads(raw,object_pairs_hook=_unique))
    except (KeyError,TypeError,AttributeError,RecursionError) as exc:
        raise ValueError('Invalid snapshot') from None

def _keys(value,keys):
    if not isinstance(value,dict) or set(value)!=set(keys.split()):
        raise ValueError("Invalid snapshot fields")

def _array(value):
    if not isinstance(value,list):
        raise ValueError("Invalid snapshot array")

def _restore(d):
    _keys(d,"version plan state active completed attempts reason evidence")
    _keys(d["plan"],"goal tasks")
    _keys(d["plan"]["goal"],"goal_id objective criteria max_rounds")
    for value in (d["plan"]["goal"]["criteria"],d["plan"]["tasks"],d["evidence"]):
        _array(value)
    for t in d["plan"]["tasks"]:
        _keys(t,"task_id description dependencies")
        _array(t["dependencies"])
    if type(d["version"]) is not int or d["version"]!=1:
        raise ValueError("Unsupported snapshot")
    g=d["plan"]["goal"]
    goal=DevelopmentGoal(g["goal_id"],g["objective"],tuple(AcceptanceCriterion(**c) for c in g["criteria"]),g["max_rounds"])
    plan=Plan(goal,tuple(Task(t["task_id"],t["description"],tuple(t["dependencies"])) for t in d["plan"]["tasks"]))
    w=Workflow(plan)
    ids={t.task_id for t in plan.tasks}
    done=d["completed"]
    attempts=d["attempts"]
    active=d["active"]
    state=d["state"]
    reason=d["reason"]
    evidence=tuple(Evidence(**e) for e in d["evidence"])
    if not isinstance(done,list) or len(set(done))!=len(done) or not isinstance(attempts,dict):
        raise ValueError("Invalid snapshot state")
    if any(not isinstance(x,str) for x in done):
        raise ValueError('Invalid completed task')
    ready={t.task_id for t in plan.ready(done)}
    if set(attempts)-ids or any(type(n) is not int or not 1<=n<=goal.max_rounds for n in attempts.values()) or not set(done)<=set(attempts):
        raise ValueError("Invalid attempts")
    if any(key not in set(done)|ready for key in attempts):
        raise ValueError('Attempt before dependencies')
    if state in ("running","blocked"):
        if active not in ready or active not in attempts or (state=="running" and reason is not None) or (state=="blocked" and reason not in ("manual","budget","ambiguous","interrupted")):
            raise ValueError("Invalid active claim")
    elif state in ("pending","review","done"):
        if active is not None or reason is not None or (state=="pending")!=bool(ready):
            raise ValueError("Invalid inactive state")
    else:
        raise ValueError("Invalid state")
    if state=="done":
        if not accepted(goal,evidence,operator_confirmed=True):
            raise ValueError("Missing acceptance")
    elif evidence:
        raise ValueError("Unexpected evidence")
    w._completed=set(done)
    w._attempts=dict(attempts)
    w._active=active
    w._state="blocked" if state=="running" else state
    w._reason="interrupted" if state=="running" else reason
    w._evidence=evidence
    return w
