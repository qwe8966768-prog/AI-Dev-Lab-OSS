"""Validate distinct local account directory layouts; no credentials are read."""
from dataclasses import dataclass
from pathlib import Path
from provider_registry import _identifier

@dataclass(frozen=True)
class AccountProfile:
    account_id: str
    workspace: str
    credential_dir: str
    def __post_init__(self):
        _identifier(self.account_id)
        for field in ("workspace","credential_dir"):
            value=getattr(self,field)
            if not isinstance(value,str) or not Path(value).is_absolute():
                raise ValueError("Absolute directory required")
            path=Path(value).resolve(strict=True)
            if not path.is_dir():
                raise ValueError("Expected directory")
            object.__setattr__(self,field,str(path))

def validate_profiles(profiles):
    if not isinstance(profiles,tuple) or not profiles or any(not isinstance(p,AccountProfile) for p in profiles):
        raise ValueError("Expected immutable profiles")
    if len({p.account_id for p in profiles})!=len(profiles):
        raise ValueError("Duplicate account")
    paths=[Path(v) for p in profiles for v in (p.workspace,p.credential_dir)]
    for i,a in enumerate(paths):
        for b in paths[i+1:]:
            if a==b or a in b.parents or b in a.parents:
                raise ValueError("Overlapping account directories")
    return profiles
