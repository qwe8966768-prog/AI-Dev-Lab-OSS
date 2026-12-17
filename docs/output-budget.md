# V0.4 budget preview

OutputBudget is an in-memory single-threaded ledger for requested output tokens. Reserve before dispatch; settle with reported usage or conservatively charge the reservation if unknown. Overages are recorded and prevent further reservations. This is not a provider quota, input-token budget, cost estimator or persistent accounting system. Integration with dispatch is pending. Trusted callers must settle reservations explicitly.

本版僅提供記憶體內的輸出 Token 預算保留及結算，未知用量按保留量計入，不代表真實帳號額度。尚未接入協作引擎。
