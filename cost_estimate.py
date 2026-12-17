"""Offline USD estimates from caller-supplied fixed provider rates."""
from dataclasses import dataclass
from decimal import Decimal, Context, localcontext
import re
from usage_ledger import UsageLedger

@dataclass(frozen=True)
class Rate:
    input_per_million: str
    output_per_million: str

    def __post_init__(self):
        for value in (self.input_per_million, self.output_per_million):
            if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,9}(\.[0-9]{1,9})?", value):
                raise ValueError("Invalid USD rate")

@dataclass(frozen=True)
class CostEstimate:
    known_usd: Decimal
    complete: bool
    missing_rates: tuple[str, ...]
    unknown_usage: tuple[str, ...]

def estimate(ledger, rates):
    if not isinstance(ledger, UsageLedger) or not isinstance(rates, dict):
        raise ValueError("Invalid cost inputs")
    if any(not isinstance(k, str) or not isinstance(v, Rate) for k,v in rates.items()):
        raise ValueError("Invalid rate mapping")
    total = Decimal(0)
    missing, unknown = [], []
    rows = ledger.snapshot()
    with localcontext(Context()) as ctx:
        ctx.prec = max(50, max((len(Decimal(max(row.input_tokens,row.output_tokens)).as_tuple().digits) for row in rows.values()), default=1)+30+len(str(len(rows))))
        for key, row in rows.items():
            rate = rates.get(key)
            if row.unknown_input or row.unknown_output:
                unknown.append(key)
            if rate is None:
                if row.attempts != row.unavailable:
                    missing.append(key)
                continue
            total += (Decimal(rate.input_per_million)*row.input_tokens +
                      Decimal(rate.output_per_million)*row.output_tokens)/Decimal(1000000)
    return CostEstimate(total, not missing and not unknown, tuple(missing), tuple(unknown))
