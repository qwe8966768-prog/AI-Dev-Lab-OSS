"""Explicit local executable approval; does not launch or authenticate a CLI."""
from dataclasses import dataclass
from pathlib import Path
import hashlib
import re
import os

def fingerprint(path):
    p=Path(path)
    if not p.is_absolute() or not p.is_file():
        raise ValueError("Absolute executable file required")
    if os.name=="nt" and p.suffix.lower()!=".exe":
        raise ValueError("Native executable required")
    digest=hashlib.sha256()
    with p.open("rb") as stream:
        for chunk in iter(lambda:stream.read(1048576),b""):
            digest.update(chunk)
    return digest.hexdigest()

@dataclass(frozen=True)
class ExecutableApproval:
    path: str
    sha256: str
    def __post_init__(self):
        if not isinstance(self.path,str) or not Path(self.path).is_absolute() or not isinstance(self.sha256,str) or not re.fullmatch("[0-9a-f]{64}",self.sha256):
            raise ValueError("Invalid approval")
        object.__setattr__(self,"path",str(Path(self.path).resolve(strict=True)))
    def verify(self):
        if Path(self.path).resolve(strict=True)!=Path(self.path) or fingerprint(self.path)!=self.sha256:
            raise ValueError("Executable approval mismatch")
        return self.path
