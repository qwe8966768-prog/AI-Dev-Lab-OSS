"""In-memory output-token reservation ledger for trusted single-threaded callers."""
from dataclasses import dataclass
from uuid import uuid4

class BudgetExceeded(RuntimeError):
    pass

@dataclass(frozen=True)
class BudgetSnapshot:
    limit: int
    charged: int
    reserved: int
    remaining: int

class OutputBudget:
    """Requested output budget only; not account quota or monetary cost."""
    def __init__(self, limit):
        if type(limit) is not int or not 1 <= limit <= 10**12:
            raise ValueError("Invalid budget")
        self._limit = limit
        self._charged = 0
        self._pending = {}

    def snapshot(self):
        reserved = sum(self._pending.values())
        return BudgetSnapshot(self._limit, self._charged, reserved,
                              self._limit - self._charged - reserved)

    def reserve(self, amount):
        if type(amount) is not int or not 1 <= amount <= 32768:
            raise ValueError("Invalid reservation")
        if amount > self.snapshot().remaining:
            raise BudgetExceeded("Insufficient output budget")
        key = uuid4().hex
        self._pending[key] = amount
        return key

    def settle(self, key, reported=None):
        """Unknown usage charges the full reservation; overages are recorded."""
        if key not in self._pending:
            raise ValueError("Unknown or settled reservation")
        if reported is not None and (type(reported) is not int or reported < 0):
            raise ValueError("Invalid usage")
        amount = self._pending.pop(key)
        self._charged += amount if reported is None else reported
        return self.snapshot()
