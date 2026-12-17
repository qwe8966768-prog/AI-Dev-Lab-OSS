"""Pure scheduling proposal; caller must acquire account guard before execution."""
from dataclasses import dataclass
from quota_observation import QuotaObservation,quota_state

@dataclass(frozen=True)
class AccountAvailability:
    observation: QuotaObservation
    authorized: bool=False
    occupied: bool=True
    def __post_init__(self):
        if not isinstance(self.observation,QuotaObservation) or type(self.authorized) is not bool or type(self.occupied) is not bool:
            raise ValueError("Invalid availability")

def propose_account(accounts,*,now,max_age=300,minimum=10):
    if not isinstance(accounts,tuple) or any(not isinstance(a,AccountAvailability) for a in accounts):
        raise ValueError("Invalid accounts")
    ids=[a.observation.account_id for a in accounts]
    if len(set(ids))!=len(ids):
        raise ValueError("Duplicate account")
    eligible=[]
    for a in accounts:
        state=quota_state(a.observation,now=now,max_age=max_age,minimum=minimum)
        if a.authorized and not a.occupied and state=="ready":
            eligible.append(a.observation)
    eligible.sort(key=lambda o:(-o.remaining_percent,o.account_id))
    return eligible[0].account_id if eligible else None
