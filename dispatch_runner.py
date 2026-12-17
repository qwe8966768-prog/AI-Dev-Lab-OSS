"""Bridge durable dispatch reservations to a local profile-bound runner."""
from dispatch_store import DispatchStore
from profile_runner import ProfileRunner

class DispatchRunner:
    def __init__(self,store,runner):
        if not isinstance(store,DispatchStore) or not isinstance(runner,ProfileRunner):
            raise ValueError("Invalid dispatch binding")
        self._store=store
        self._runner=runner
    def run(self,task,config,payload,*,now,authorized=False,goal=None):
        token=self._store.claim(task,self._runner.account_id,now=now,authorized=authorized,goal=goal)
        if token is None:
            return None
        try:
            result=self._runner.run(config,payload)
        except BaseException:
            self._store.finish(task,token,outcome="uncertain")
            raise
        self._store.finish(task,token,outcome="done")
        return result
