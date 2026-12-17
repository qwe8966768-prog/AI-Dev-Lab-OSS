"""Local profile-bound runner; advisory ownership, not remote identity verification."""
from pathlib import Path
from account_profiles import AccountProfile,validate_profiles
from account_guard import account_guard
from guarded_runner import GuardedRunner
from cli_provider import CLIConfig

class ProfileRunner:
    def __init__(self,root,profile,config,runner):
        if not isinstance(profile,AccountProfile) or not isinstance(config,CLIConfig):
            raise ValueError("Invalid binding")
        validate_profiles((profile,))
        if Path(config.workspace).resolve(strict=True)!=Path(profile.workspace):
            raise ValueError("Workspace mismatch")
        self._profile=profile
        self._config=config
        self._guarded=GuardedRunner(account_guard(root,profile),runner)
    @property
    def account_id(self):
        return self._profile.account_id
    def run(self,config,payload):
        if not isinstance(config,CLIConfig) or config!=self._config or not config.enabled:
            raise ValueError("Unapproved configuration")
        if not isinstance(payload,bytes) or len(payload)>2097152:
            raise ValueError("Invalid payload")
        for directory in (self._profile.workspace,self._profile.credential_dir):
            p=Path(directory)
            if not p.is_dir() or p.resolve(strict=True)!=p:
                raise ValueError("Profile directory changed")
        if Path(config.workspace).resolve(strict=True)!=Path(self._profile.workspace):
            raise ValueError("Workspace mismatch")
        return self._guarded.run(config,payload)
