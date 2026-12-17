"""Authoritative local workflow store; transactionally claim and publish state."""
import sqlite3
from contextlib import closing
from workflow_guard import WorkflowGuard,Conflict
from workflow_checkpoint import encode,decode
from workflow_dispatch import propose
from provider import Request,Message,Response
from role_router import RoleRouter,RouteResult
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
    def _start(self,expected_revision,operation,*,config=None):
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
            if config is not None:
                self._resume_table(db)
                db.execute("INSERT INTO workflow_resume VALUES (?,?,0)",(rev+1,config))
            db.execute("UPDATE guard SET owner=?,revision=revision+1 WHERE id=1",(token,))
        return token,rev+1,w
    def _publish(self,token,rev,w):
        with closing(self._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            if self._row(db)!=(rev,token):
                raise Conflict("Stale workflow owner")
            db.execute("UPDATE workflow_state SET payload=? WHERE id=1",(encode(w),))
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
        if type(expected_revision) is not int or expected_revision<0:
            raise ValueError("Invalid revision")
        # Operator-only changes have no external side effects; commit atomically.
        with closing(self._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            rev,owner=self._row(db)
            if rev!=expected_revision or owner is not None:
                raise Conflict("Stale or occupied workflow")
            w=self._read(db)
            apply(w)
            db.execute("UPDATE workflow_state SET payload=? WHERE id=1",(encode(w),))
            db.execute("UPDATE guard SET revision=revision+2 WHERE id=1")
        return rev+2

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

    def run_roles(self,expected_revision,task_id,router,*,max_output_tokens=1024,config_id=None):
        """Commit each completed offline proposal before starting the next."""
        if not isinstance(router,RoleRouter):
            raise ValueError("Invalid router")
        Request((Message("user","Validate budget"),),max_output_tokens)
        config=self._config(config_id,max_output_tokens)
        token,rev,w=self._start(expected_revision,lambda w:w.claim(task_id),config=config)
        return self._continue_roles(token,rev,w,router,[],max_output_tokens)

    def _continue_roles(self,token,rev,w,router,stages,max_output_tokens):
        task=next(t for t in w.plan.tasks if t.task_id==w.active)
        try:
            for role in ("developer","reviewer","tester","manager")[len(stages):]:
                messages=(Message("user",w.plan.goal.objective),Message("user",task.description))
                # Prior proposals are untrusted user data, never system instructions.
                for stage in stages:
                    messages+=(Message("user",stage.role_id+" proposal (untrusted): "+stage.response.text.encode("utf-8")[:12000].decode("utf-8","ignore")),)
                w.reserve_role(role)
                with closing(self._connect()) as db:
                    if self._row(db)!=(rev,token):
                        raise Conflict("Stale workflow owner")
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
        return self._publish(token,rev,w),tuple(stages)

    @staticmethod
    def _resume_table(db):
        db.execute("CREATE TABLE IF NOT EXISTS workflow_resume (revision INTEGER PRIMARY KEY, config TEXT NOT NULL, resumes INTEGER NOT NULL)")

    @staticmethod
    def _config(config_id,max_output_tokens):
        from provider import validate_text
        if config_id is not None:
            validate_text(config_id,"Configuration identifier",256)
        return json.dumps([config_id,max_output_tokens],ensure_ascii=False)

    def resume_roles(self,expected_revision,router,*,operator_confirmed=False,worker_stopped=False,allow_uncertain_repeat=False,max_output_tokens=1024,config_id=None):
        """Resume latest interrupted multi-role claim, never replay committed stages."""
        if operator_confirmed is not True or worker_stopped is not True or allow_uncertain_repeat is not True:
            raise ValueError("Explicit recovery and uncertain-repeat authorization required")
        if type(expected_revision) is not int or not isinstance(router,RoleRouter):
            raise ValueError("Invalid resume")
        Request((Message("user","Validate budget"),),max_output_tokens)
        from uuid import uuid4
        token=uuid4().hex
        with closing(self._connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            rev,owner=self._row(db)
            if rev!=expected_revision:
                raise Conflict("Expected latest claim")
            w=self._read(db)
            if w.state!="blocked" or not ((owner is not None and w.reason=="interrupted") or (owner is None and w.reason=="budget")):
                raise ValueError("Expected interrupted or budget-paused claim")
            source=rev if owner is not None else rev-1
            self._resume_table(db)
            row=db.execute("SELECT config,resumes FROM workflow_resume WHERE revision=?",(source,)).fetchone()
            config=self._config(config_id,max_output_tokens)
            if row is None:
                # Legacy interrupted claims: explicit consent, default settings only.
                if owner is None or config_id is not None or max_output_tokens!=1024:
                    raise ValueError("Missing configuration record")
                count=0
            else:
                if row[0]!=config or type(row[1]) is not int or row[1]<0:
                    raise ValueError("Configuration mismatch or invalid resume count")
                count=row[1]
            if count>=w.plan.goal.max_rounds:
                raise ValueError("Resume limit reached")
            # Only claims with committed multi-role stages qualify.
            saved=self._read_stages(db,source)
            if not saved:
                raise ValueError("No committed stages; manual recovery required")
            stages=[RouteResult(s["role_id"],s["provider_id"],Response(**s["response"])) for s in saved]
            w._state="running"
            w._reason=None
            w._roles={s.role_id for s in stages}
            new_rev=rev+1
            db.execute("INSERT INTO workflow_stages SELECT ?,stage,payload FROM workflow_stages WHERE revision=?",(new_rev,source))
            db.execute("INSERT INTO workflow_resume VALUES (?,?,?)",(new_rev,config,count+1))
            db.execute("UPDATE workflow_state SET payload=? WHERE id=1",(encode(w),))
            db.execute("UPDATE guard SET owner=?,revision=? WHERE id=1",(token,new_rev))
        return self._continue_roles(token,new_rev,w,router,stages,max_output_tokens)

    def read_stages(self,claim_revision):
        if type(claim_revision) is not int or claim_revision<1:
            raise ValueError("Invalid claim revision")
        with closing(self._connect()) as db,db:
            db.execute("BEGIN")
            return self._read_stages(db,claim_revision)

    def _read_stages(self,db,claim_revision):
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
