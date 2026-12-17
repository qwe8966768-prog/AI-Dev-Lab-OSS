"""Advisory account ownership around a trusted runner; ambiguous results retain claim."""
from workflow_guard import WorkflowGuard

class GuardedRunner:
    def __init__(self,guard,runner):
        if not isinstance(guard,WorkflowGuard) or not callable(getattr(runner,"run",None)):
            raise ValueError("Invalid guarded runner")
        self._guard=guard
        self._runner=runner
    def run(self,config,payload):
        rev,occupied=self._guard.status()
        token,claim=self._guard.acquire(rev)
        result=self._runner.run(config,payload)
        if not isinstance(result,tuple) or len(result)!=2 or type(result[0]) is not int or result[0]!=0 or not isinstance(result[1],bytes):
            raise RuntimeError("Uncertain runner outcome; manual recovery required")
        self._guard.release(token,claim)
        return result
