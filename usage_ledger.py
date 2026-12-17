"""Opt-in aggregate usage statistics; no prompts or response text retained."""
from dataclasses import dataclass, replace
import re

@dataclass(frozen=True)
class UsageSummary:
    attempts: int = 0
    succeeded: int = 0
    unavailable: int = 0
    failed: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    unknown_input: int = 0
    unknown_output: int = 0

class UsageLedger:
    """Single-threaded, in-memory provider aggregates."""
    def __init__(self):
        self._rows = {}

    def record(self, provider_id, status, input_tokens=None, output_tokens=None):
        if not isinstance(provider_id, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", provider_id):
            raise ValueError("Invalid provider ID")
        if status not in ("succeeded", "unavailable", "failed"):
            raise ValueError("Invalid status")
        for n in (input_tokens, output_tokens):
            if n is not None and (type(n) is not int or n < 0):
                raise ValueError("Invalid usage")
        if status == "unavailable":
            if input_tokens not in (None, 0) or output_tokens not in (None, 0):
                raise ValueError("Unavailable request cannot report usage")
            input_tokens = output_tokens = 0
        old = self._rows.get(provider_id, UsageSummary())
        self._rows[provider_id] = replace(old, attempts=old.attempts+1,
            succeeded=old.succeeded+(status=="succeeded"),
            unavailable=old.unavailable+(status=="unavailable"),
            failed=old.failed+(status=="failed"),
            input_tokens=old.input_tokens+(input_tokens or 0),
            output_tokens=old.output_tokens+(output_tokens or 0),
            unknown_input=old.unknown_input+(input_tokens is None),
            unknown_output=old.unknown_output+(output_tokens is None))

    def snapshot(self):
        return dict(sorted(self._rows.items()))
