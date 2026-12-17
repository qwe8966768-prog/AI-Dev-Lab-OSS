"""Build explicit minimal environment for a future trusted CLI launcher."""
import os
from pathlib import Path
from account_profiles import AccountProfile,validate_profiles

def profile_environment(profile,*,home_variable):
    if not isinstance(profile,AccountProfile) or home_variable not in ("CODEX_HOME",):
        raise ValueError("Unsupported environment binding")
    validate_profiles((profile,))
    for directory in (profile.workspace,profile.credential_dir):
        p=Path(directory)
        if not p.is_dir() or p.resolve(strict=True)!=p:
            raise ValueError("Profile directory changed")
    result={k:os.environ[k] for k in ("SYSTEMROOT","WINDIR") if k in os.environ}
    result[home_variable]=profile.credential_dir
    return result
