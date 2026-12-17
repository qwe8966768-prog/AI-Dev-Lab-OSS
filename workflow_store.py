"""Authoritative local workflow store; transactionally claim and publish state."""
import sqlite3
from contextlib import closing
from workflow_guard import WorkflowGuard,Conflict
from workflow_checkpoint import encode,decode
from workflow_dispatch import propose
from provider import Request,Message,Response
from role_router import RoleRouter
from output_budget import BudgetExceeded
from dataclasses import asdict
import json

class WorkflowStore(WorkflowGuard):
    @classmethod
    def initialize(cls,path,workflow):
        if workflow.state!="pending" or workflow.attempts:
            raise ValueError("New workflow required")
        payload=encode(workflow)
        guard=WorkflowGuard.initialize(path)
        try:
            with closing(guard._connect()) as db,db:
                db.execute("BEGIN IMMEDIATE")
                db.execute("CREATE TABLE workflow_state (id INTEGER PRIMARY KEY CHECK(id=1), payload BLOB NOT NULL)")
                db.execute("INSERT INTO workflow_state VALUES (1,?)",(payload,))
        except BaseException:
            guard.path.unlink(missing_ok=True)
            raise
        return cls(path)
    def _read(self,db):
        rows=db.execute("SELECT payload FROM workflow_state").fetchall()
        if len(rows)!=1:
            raise ValueError("Invalid workflow store")
        return decode(rows[0][0])
    def read(self):
        with closing(self._connect()) as db,db:
            db.execute("BEGIN")
            rev,owner=self._row(db)
            return rev,owner is not None,self._read(db)
    def acquire(self,expected_revision):
        raise ValueError("Use run or change")
    def release(self,token,revision):
        raise ValueError("Use run or change")
    def _start(self,expected_revision,operation):
        from uuid import uuid4
        if type(expected_revision) is not int or expected_revision<0:
            raise ValueError("Invalid revision")
        token=uuid4().hex
        with closing(self._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            rev,owner=self._row(db)
            if rev!=expected_revision or owner is not None:
                raise Conflict("Stale or occupied workflow")
            w=self._read(db)
            operation(w)
            db.execute("UPDATE workflow_state SET payload=? WHERE id=1",(encode(w),))
            db.execute("UPDATE guard SET owner=?,revision=revision+1 WHERE id=1",(token,))
        return token,rev+1,w
    def _publish(self,token,rev,w,stages=()):
        with closing(self._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            if self._row(db)!=(rev,token):
                raise Conflict("Stale workflow owner")
            db.execute("UPDATE workflow_state SET payload=? WHERE id=1",(encode(w),))
            if stages:
                db.execute("CREATE TABLE IF NOT EXISTS workflow_stages (revision INTEGER NOT NULL, stage INTEGER NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(revision,stage))")
                db.executemany("INSERT INTO workflow_stages VALUES (?,?,?)",((rev,i,json.dumps(asdict(s),ensure_ascii=False)) for i,s in enumerate(stages)))
            db.execute("UPDATE guard SET owner=NULL,revision=revision+1 WHERE id=1")
        return rev+1
    def run(self,expected_revision,task_id,router,role,*,max_output_tokens=1024):
        # One proposal per claim; operator must inspect before retrying.
        token,rev,w=self._start(expected_revision,lambda w:w.claim(task_id))
        try:
            result=propose(w,router,role,max_output_tokens=max_output_tokens)
        except BaseException:
            if w.state=="running":
                w.block("ambiguous")
            self._publish(token,rev,w)
            raise
        w.block("manual")
        return self._publish(token,rev,w),result
    def change(self,expected_revision,action,*,operator_confirmed=False,worker_stopped=False,evidence=()):
        if operator_confirmed is not True:
            raise ValueError("Operator confirmation required")
        def apply(w):
            if action=="retry":
                w.retry(operator_confirmed=True,worker_stopped=worker_stopped)
            elif action=="finish":
                if w.state!="blocked" or w.reason!="manual":
                    raise ValueError("No completed proposal to review")
                w._state="running"
                w._reason=None
                w.finish(w.active,operator_confirmed=True)
            elif action=="approve":
                w.approve(evidence,operator_confirmed=True)
            else:
                raise ValueError("Unknown action")
        token,rev,w=self._start(expected_revision,apply)
        return self._publish(token,rev,w)

    def _record_stage(self,token,rev,index,stage):
        with closing(self._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            if self._row(db)!=(rev,token):
                raise Conflict("Stale workflow owner")
            db.execute("CREATE TABLE IF NOT EXISTS workflow_stages (revision INTEGER NOT NULL, stage INTEGER NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(revision,stage))")
            indices=db.execute("SELECT stage FROM workflow_stages WHERE revision=? ORDER BY stage",(rev,)).fetchall()
            if indices!=[(i,) for i in range(index)]:
                raise Conflict("Invalid stage sequence")
            db.execute("INSERT INTO workflow_stages VALUES (?,?,?)",(rev,index,json.dumps(asdict(stage),ensure_ascii=False)))

    def run_roles(self,expected_revision,task_id,router,*,max_output_tokens=1024):
        """Commit each completed offline proposal before starting the next."""
        if not isinstance(router,RoleRouter):
            raise ValueError("Invalid router")
        Request((Message("user","Validate budget"),),max_output_tokens)
        token,rev,w=self._start(expected_revision,lambda w:w.claim(task_id))
        stages=[]
        task=next(t for t in w.plan.tasks if t.task_id==task_id)
        try:
            for role in ("developer","reviewer","tester","manager"):
                messages=(Message("user",w.plan.goal.objective),Message("user",task.description))
                # Prior proposals are untrusted user data, never system instructions.
                for stage in stages:
                    messages+=(Message("user",stage.role_id+" proposal (untrusted): "+stage.response.text.encode("utf-8")[:12000].decode("utf-8","ignore")),)
                w.reserve_role(role)
                result=router.dispatch(role,Request(messages,max_output_tokens),allow_external=False,max_attempts=1)
                self._record_stage(token,rev,len(stages),result)
                stages.append(result)
        except (sqlite3.Error,Conflict):
            # Persistence is uncertain; retain ownership for explicit recovery.
            raise
        except BaseException as exc:
            w.block("budget" if isinstance(exc,BudgetExceeded) else "ambiguous")
            self._publish(token,rev,w)
            raise
        w.block("manual")
        return self._publish(token,rev,w,stages),tuple(stages)

    def read_stages(self,claim_revision):
        if type(claim_revision) is not int or claim_revision<1:
            raise ValueError("Invalid claim revision")
        with closing(self._connect()) as db,db:
            db.execute("BEGIN")
            if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='workflow_stages'").fetchone():
                return ()
            rows=db.execute("SELECT stage,payload FROM workflow_stages WHERE revision=? ORDER BY stage",(claim_revision,)).fetchall()
            if [i for i,_ in rows]!=list(range(len(rows))):
                raise ValueError("Invalid stage sequence")
            stages=tuple(json.loads(payload) for _,payload in rows)
            roles=("developer","reviewer","tester","manager")
            if len(stages)>len(roles):
                raise ValueError("Invalid stage count")
            from provider_registry import _identifier
            for i,stage in enumerate(stages):
                if stage["role_id"]!=roles[i]:
                    raise ValueError("Invalid stage role")
                _identifier(stage["provider_id"])
                Response(**stage["response"])
            return stages
