# V0.7 workstation coordination

Batch A: local SQLite enrollment, immutable capability/slot declarations, monotonic caller-supplied heartbeat and stale filtering. Authorization is an operator attestation, not authenticated network identity. Slots are declared capacity, not reserved resources. No network listener, remote execution or shared-filesystem deployment. Next: atomic task reservations and fencing.

Batch B: StationQueue uses the same local registry database and BEGIN IMMEDIATE for capability/heartbeat checks, slot counting, priority selection and unique task reservation. Uncertain tasks retain capacity. Completion is transport-level only; tokens are local claim identifiers, not authentication. No remote worker or automatic recovery. CI pending.

Batch C: authorized stale sweep marks running tasks uncertain without releasing capacity; explicit stopped-worker and repeat attestations required to recover. Recovery clears old token; later claim creates new token. Snapshot report contains metadata only. Spawned-process contention test covers one task and two stations. No authenticated remote fencing, automatic retry or proof of worker termination. CI pending.

Batch D: indexed capacity and pending selection, reject stale sweeps with clock regression relative to recorded heartbeats, six-process contention fixture for two slots, uncertain capacity regression. Candidate scope remains local coordinator only. No network identity or distributed execution. CI pending.

RC1: HMAC-SHA256 request envelope binds station, sequence, action and payload digest; 32-byte externally provisioned key, bounded payload, persistent monotonic sequence consumption. Key lookup is trusted and must provide independent keys. No encryption, response authentication, key rotation, network listener or atomic command execution yet. Consumed requests must not be automatically retried after ambiguous failure. CI pending.

RC2: authenticated in-process command boundary supports heartbeat, claim and finish only, binds station to signed envelope, uses coordinator clock, rejects duplicate/extra fields. Sequence consumption commits before command transaction; failure can consume a request without executing it. Never retry ambiguous commands automatically. Responses unsigned; no TLS or key lifecycle yet. CI pending.

RC3: command sequence and mutation share one immediate transaction. Rejected commands roll back their savepoint but consume sequence; unexpected exceptions roll back both. Lost response after commit remains ambiguous; no automatic retry. Standalone local APIs remain available for trusted callers. CI pending.

RC4: standalone response MAC binds request identity and payload digest to response digest using a distinct domain. Operator-managed in-memory key registry supports replacement and revocation, rejects simultaneous key reuse. No persisted revocation, historical key reuse protection, in-flight revocation fence, signed command integration or TLS yet. Sequence state is not reset on rotation. CI pending.

RC5: signed success responses are generated inside the command transaction using the exact verified key; signing failure rolls back sequence and mutation. Persistent station revocation serializes with authenticated commands and survives key replacement and restart; no reactivation API. Revocation does not stop already-running work. Unsigned legacy local API remains trusted-only. No signed error response, status reconciliation, TLS or durable key provisioning yet. CI pending.

RC6: authenticated status command returns only the latest successful non-status receipt per station, with current task state if still assigned. Receipt is committed atomically; status consumes a fresh sequence, never replays work or exposes claim tokens. A lost claim response requires operator reconciliation, not automatic resumption. Later successful commands replace receipt; no full history or TLS yet. CI pending.

RC7: client persists monotonic sequence before sending, signs requests and verifies bound response MAC before decoding. Transport is injected; tests use in-process server. Ambiguous failures are sanitized and never retried automatically. Client database must not be deleted, restored or shared across independent identities; no sequence resynchronization, TLS or concurrent request ordering guarantee yet. CI pending.

RC8: opt-in TLS client with CA and hostname verification, TLS 1.2 minimum, bounded length-prefixed JSON frames, strict envelope and base64 limits, per-frame deadline and single accepted connection handler. No listener is started. Connect/handshake timeouts are separate from frame deadline; DNS and command execution are not bounded by it. Tests cover framing only, not certificate handshake or real multi-host deployment. CI pending.

RC9: explicitly enabled loopback-only listener service, bounded worker slots, excess connections closed, cooperative stop waits for active handlers. Caller owns listener and TLS certificate configuration. Tests mock connection handler for capacity; real certificate handshake remains unverified. No remote binding, hard shutdown deadline or operational error telemetry. CI pending.

RC10: real loopback TLS integration test generates an ephemeral self-signed localhost certificate using OpenSSL, checks hostname mismatch and untrusted certificate rejection, then signed heartbeat over trusted TLS. Test skips if OpenSSL executable unavailable; CI logs must establish execution rather than skip. No production certificate or key committed. Remote deployment and hard shutdown remain unsupported.

RC11: TLS integration extends to two distinct authenticated clients competing for one task and completing the winning claim. A per-client lock serializes sequence allocation through response verification; separate instances/processes still require external coordination. TLS test remains conditional on OpenSSL. CI pending.

RC12: cooperating clients sharing the same local sequence database and station ID acquire a persistent SQLite owner before sequence allocation and hold it through response verification. Competing clients fail closed; ordinary exceptions release ownership. Abrupt process death leaves ownership occupied; no automatic expiry or recovery API yet. Independent databases, direct sequence calls and remote identities are not fenced. CI pending.

RC13: explicit local owner recovery requires exact observed token, operator authorization and worker-stopped attestation. Spawned process abrupt exit test verifies persistent lock and stale-token rejection. Recovery does not prove remote command outcome or stop a live worker; reconcile with central status before further mutations. CI pending.

RC14: revocation atomically quarantines running reservations as uncertain, preserves completed tasks, and blocks direct local claims by revoked stations. Recovery still requires explicit stopped-worker and repeat authorization. Revocation cannot terminate a remote process. CI pending.

RC15: sanitized in-memory service counters and spawned two-process client ownership competition. No raw payloads, keys or exception text recorded. Metrics are not durable and do not prove remote task completion. CI pending.

RC16: opt-in RFC1918 IPv4 LAN listener with explicit exact peer IP allowlist; wildcard/public bindings rejected. Default remains loopback. IP filtering supplements TLS and HMAC, not an identity guarantee. No firewall changes or actual LAN deployment performed. Positive LAN integration and bounded shutdown remain unverified. CI pending.

RC17: durable uncertainty marker before mutation transport, cleared only after authenticated response or explicit operator reconciliation. Status remains available while mutations are blocked. Crash ownership recovery sets uncertainty. Operator attestation is not proof of remote completion. CI pending.

RC18: explicit restart regression verifies committed-but-lost claim blocks further mutations, permits status without clearing uncertainty, and requires reconciliation attestation. Release gate remains pending CI and real LAN evidence.

RC19: successful finish receipts now include the task identifier, allowing status reconciliation of a lost completion response. Release evidence checklist added; candidate not frozen.
