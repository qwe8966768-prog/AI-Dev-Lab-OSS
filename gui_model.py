"""Read-only demonstration dashboard; no provider or network actions."""
from dataclasses import dataclass

SECTIONS=("overview","tasks","stations","collaboration","accounts","history")
@dataclass(frozen=True)
class Dashboard:
    demo: bool=True
    def view(self,section):
        if section not in SECTIONS:
            raise ValueError("Unknown section")
        return {"section":section,"mode":"DEMO","connected":False,"items":()}
