"""Local account claim records; no automatic expiry or credential access."""
from pathlib import Path
from account_profiles import AccountProfile
from workflow_guard import WorkflowGuard

def account_guard(root,profile,*,initialize=False):
    if not isinstance(profile,AccountProfile) or type(initialize) is not bool:
        raise ValueError("Invalid account guard configuration")
    root=Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Expected guard directory")
    for directory in (profile.workspace,profile.credential_dir):
        path=Path(directory)
        if root==path or path in root.parents or root in path.parents:
            raise ValueError("Guard directory must be separate")
    path=root/(profile.account_id+".sqlite")
    if path.is_symlink():
        raise ValueError("Unexpected symbolic link")
    return WorkflowGuard.initialize(path) if initialize else WorkflowGuard(path)
