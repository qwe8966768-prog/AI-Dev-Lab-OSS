"""Explicit read-only refresh boundary. Never substitute demo data."""
from dataclasses import dataclass
from gui_readonly import CoordinatorView,project_report

@dataclass(frozen=True)
class RefreshResult:
    state: str
    view: CoordinatorView | None

class CoordinatorRefresh:
    def __init__(self,reader):
        if not callable(reader):
            raise ValueError("Invalid reader")
        self._reader=reader
        self._last=None
    def refresh(self):
        try:
            view=project_report(self._reader())
        except Exception:
            return RefreshResult("STALE" if self._last is not None else "UNAVAILABLE",self._last)
        self._last=view
        return RefreshResult("READ_ONLY",view)
