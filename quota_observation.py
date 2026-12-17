"""Conservative quota observations; never infer replenishment from a reset time."""
from dataclasses import dataclass
from provider_registry import _identifier

@dataclass(frozen=True)
class QuotaObservation:
    account_id: str
    observed_at: int
    remaining_percent: int | None
    reset_at: int | None=None
    def __post_init__(self):
        _identifier(self.account_id)
        if type(self.observed_at) is not int or self.observed_at<0:
            raise ValueError("Invalid observation time")
        if self.remaining_percent is not None and (type(self.remaining_percent) is not int or not 0<=self.remaining_percent<=100):
            raise ValueError("Invalid remaining quota")
        if self.reset_at is not None and (type(self.reset_at) is not int or self.reset_at<self.observed_at):
            raise ValueError("Invalid reset time")

def quota_state(observation,*,now,max_age=300,minimum=10):
    if not isinstance(observation,QuotaObservation) or type(now) is not int or now<observation.observed_at or type(max_age) is not int or not 1<=max_age<=86400 or type(minimum) is not int or not 1<=minimum<=100:
        raise ValueError("Invalid quota policy")
    if now-observation.observed_at>max_age:
        return "stale"
    if observation.reset_at is not None and now>=observation.reset_at:
        return "refresh_required"
    if observation.remaining_percent is None:
        return "unknown"
    return "ready" if observation.remaining_percent>=minimum else "paused"
