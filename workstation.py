"""Local workstation registry contracts, not network authentication."""
from dataclasses import dataclass
from provider_registry import _identifier

@dataclass(frozen=True)
class Workstation:
    station_id: str
    capabilities: tuple
    slots: int
    def __post_init__(self):
        _identifier(self.station_id)
        if not isinstance(self.capabilities,tuple) or not 1<=len(self.capabilities)<=32:
            raise ValueError("Invalid capabilities")
        for c in self.capabilities:
            _identifier(c)
        if len(set(self.capabilities))!=len(self.capabilities):
            raise ValueError("Duplicate capability")
        if type(self.slots) is not int or not 1<=self.slots<=64:
            raise ValueError("Invalid slots")

def availability(last_seen,now,max_age=60):
    if any(type(x) is not int for x in (last_seen,now,max_age)) or not 0<=last_seen<=now or not 1<=max_age<=3600:
        raise ValueError("Invalid heartbeat time")
    return "online" if now-last_seen<=max_age else "stale"
