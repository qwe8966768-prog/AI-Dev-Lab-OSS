# V0.4 budget preview

OutputBudget is an in-memory single-threaded ledger for requested output tokens. Reserve before dispatch; settle with reported usage or conservatively charge the reservation if unknown. Overages are recorded and prevent further reservations. This is not a provider quota, input-token budget, cost estimator or persistent accounting system. Integration with dispatch is pending. Trusted callers must settle reservations explicitly.

本版僅提供記憶體內的輸出 Token 預算保留及結算，未知用量按保留量計入，不代表真實帳號額度。尚未接入協作引擎。

Dev.2: pass budget=OutputBudget(limit) to RoleRouter or provider.complete. Each attempted adapter call reserves its requested output cap. Known usage settles actual reported output; unknown or ambiguous failures charge the full reservation. ProviderUnavailable releases the reservation only under the trusted adapter contract that no work was accepted. Reported overages are charged and rejected. Collaboration stops with budget_exceeded before the next unaffordable call. Existing callers without a budget remain unchanged. No persistence, concurrency safety or real account quota enforcement.
