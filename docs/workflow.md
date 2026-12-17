# V0.5 workflow development preview

Base: 7927e74528b70dd812d41a7825c54b236cea1ca2 (V0.4 RC8). Windows and Ubuntu CI passed; macOS pending. This branch is not a release.

DevelopmentGoal defines an immutable objective, 1–32 uniquely identified acceptance criteria and a round limit of 1–10 (default 3). These are configuration bounds, not an execution engine or proof of acceptance. Criterion text is untrusted data. No commands are executed and no AI-generated claim constitutes approval.

Next: dependency graph, explicit state transitions, evidence-based acceptance, bounded retries and manual recovery. Preserve V0.4 budget and external-consent policies.

Batch A: immutable task DAG (up to 128 tasks), deterministic ready order, single-process claim/finish/block/review/done states, offline role proposals and explicit operator acceptance. Evidence references are assertions supplied by a trusted operator, not verified artifacts. No persistence, retry, automatic task decomposition, actual code execution or automatic approval. Round limit remains configuration only. Budget denial blocks the active task; no resume yet.

Batch B: per-task claim limits use goal.max_rounds; retry requires explicit operator confirmation and previous-worker-stopped attestation. Budget denial is distinguished from ambiguous failures. Retry does not verify available budget or replay requests; next dispatch checks budget again. Exclusive hard-link JSON snapshots contain private plan/evidence text, are not encrypted or tamper-proof, and require trusted local storage. Running snapshots restore as blocked; snapshots are manual, not automatic or atomic with provider calls. Metadata-only reports omit task text. No multi-worker fencing or autonomous execution.

RC1: each role can be attempted once per claim (at most four proposals); retry starts a new claim only with explicit authorization. Snapshot parser rejects duplicate keys and invalid dependency attempts. Snapshots do not preserve role attempts because active claims always restore blocked. No automatic replay or stale snapshot protection. Windows/Linux Batch A passed; Batch B and RC1 full matrix pending.

RC2 adds an opt-in SQLite WorkflowGuard primitive: exclusive claim, monotonic revision, owner token and explicit stopped-worker recovery. It is not yet wired into Workflow or snapshot loading; callers must use the same trusted database and enforce the guard themselves. No lease expiry, distributed fencing or stale snapshot prevention is claimed.

RC3 introduces opt-in WorkflowStore: authoritative SQLite state and owner revision are written together before a proposal and published together afterward. Each stored claim permits one role proposal, then blocks for operator review; finish, retry and approve require explicit confirmation. Interrupted claims require stopped-worker recovery. Detached JSON snapshots are not accepted as store updates. Existing standalone Workflow remains unguarded. No remote fencing, multi-role stored claim, automatic replay or protection against restoring an old database backup. Use trusted local storage only.

RC4 adds opt-in run_roles: four sequential offline proposals, bounded prior proposal context, atomic publication of completed stages with workflow state and owner release. Stage text is private unencrypted data. Partial results are published on caught failures; abrupt process death before publication loses stage text and leaves the claim occupied. No automatic replay. Two independent connections compete in thread-based tests; this is not a distributed or separate-process test. The legacy single-role run remains available.
