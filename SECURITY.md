# Security

The tool is local-only and omits branch names, commit identifiers and tracked paths by default. The --include-identifiers option includes these potentially confidential values. Reports still reveal timestamps and change counts/status codes. Errors may expose local Git diagnostics. No comprehensive security audit has been performed.

Review every report before sharing. Never commit credentials, private source or confidential reports.

Report vulnerabilities privately using GitHub's private vulnerability reporting if enabled; otherwise request a private reporting channel without disclosing vulnerability details.

V0.2 checkpoint JSON and SQLite databases contain private task text and may contain local paths and Git identifiers. They are not encrypted. Keep them outside version control. The combined report omits task text and Git identifiers unless explicitly requested, but counts and state comparisons remain visible. Error messages can disclose paths. The sources are not captured atomically. No automatic execution or restoration is performed.

RC3 writes checkpoint data into a private same-directory temporary file, flushes it, and publishes it with a non-overwriting hard link. Filesystems without hard-link support fail closed. Abrupt process termination can leave temporary files containing private data; directory metadata is not fsynced and power-loss durability is not guaranteed. Use a trusted private directory.

V0.3 adapters must be trusted Python code. External selection policy is not a sandbox. Generated text is untrusted and never executed by the toolkit. Optional stage journals store unencrypted drafts in the private SQLite database. Recovery requires operator confirmation and never replays requests. Sanitized adapter exception messages do not guarantee that all diagnostics or traceback locals are free of secrets. No comprehensive security audit has been completed.

V0.4 usage databases retain provider and event identifiers, token counts and caller-supplied rates, unencrypted. Keep outside version control. Reports are estimates, not billing evidence. Post-dispatch writes may fail or be lost; do not automatically replay. In-memory budgets reset on restart and are not account quotas. Requeue requires explicit authorization and only supports zero completed stages.

Unified budget stores are trusted local SQLite files, not tamper-proof logs. Reservations and outcome settlement are atomic locally, not with remote execution. A crash can leave unresolved requests; reconciliation requires operator attestation that the previous worker stopped, not verified fencing. Separate optional usage ledgers are not atomic with unified settlement. Rates are caller-supplied estimates. Do not automatically replay ambiguous requests.

V0.5 snapshots are private unencrypted trusted files, not authenticated or rollback-resistant. Loading a running snapshot blocks the claim; older snapshots can still omit later work. Do not run multiple copies or restore stale snapshots. Operator evidence and worker-stopped attestations are not independently verified. Role attempts are bounded per in-memory claim, not across stale copies.
