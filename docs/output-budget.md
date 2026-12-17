# V0.4 budget preview

OutputBudget is an in-memory single-threaded ledger for requested output tokens. Reserve before dispatch; settle with reported usage or conservatively charge the reservation if unknown. Overages are recorded and prevent further reservations. This is not a provider quota, input-token budget, cost estimator or persistent accounting system. Integration with dispatch is pending. Trusted callers must settle reservations explicitly.

本版僅提供記憶體內的輸出 Token 預算保留及結算，未知用量按保留量計入，不代表真實帳號額度。尚未接入協作引擎。

Dev.2: pass budget=OutputBudget(limit) to RoleRouter or provider.complete. Each attempted adapter call reserves its requested output cap. Known usage settles actual reported output; unknown or ambiguous failures charge the full reservation. ProviderUnavailable releases the reservation only under the trusted adapter contract that no work was accepted. Reported overages are charged and rejected. Collaboration stops with budget_exceeded before the next unaffordable call. Existing callers without a budget remain unchanged. No persistence, concurrency safety or real account quota enforcement.

Dev.3: optional RoleRouter( registry, usage=UsageLedger() ) aggregates attempted calls per provider, known input/output counts and unknown counts independently. Budget denials are not attempts. Unavailable means no accepted work under the trusted adapter contract. Failed or rejected responses have unknown usage in this ledger, even when the output budget separately records an overage. No request or response text retained. In-memory only; not billing evidence.

Dev.4: cost_estimate.estimate accepts a UsageLedger and caller-supplied USD Rate strings per million input/output tokens. Each provider ID must represent one fixed pricing configuration for the entire aggregate; changing rates retroactively reprices all usage. Missing rates and unknown usage mark estimates incomplete. Zero rates are explicit. No live pricing, cached-token tiers, taxes, currency conversion, billing verification or monetary enforcement.

Dev.5: queue runner atomically records claim outcome metadata and transitions the matching revision to blocked. Budget denial is recorded as budget_exceeded; other outcomes remain distinguishable. Draft persistence still requires persist_stages=True. No automatic requeue, resume or account quota polling. Existing schema version 2 remains unchanged with an additive table. A crash before finalization leaves an unresolved in_progress claim.

Dev.6: budget_recovery.requeue_budget_pause requires explicit authorization, sufficient caller-supplied in-memory budget and the exact blocked revision. Only a budget denial at developer with zero completed stages and no journal entries for that claim is eligible. This is requeue, not resume; no provider is called and no budget is reserved. Prior unavailable attempts may have occurred under the trusted no-accepted-work contract. Later stages require manual review. No automatic polling or account quota recovery.
