# V0.7 workstation coordination

Batch A: local SQLite enrollment, immutable capability/slot declarations, monotonic caller-supplied heartbeat and stale filtering. Authorization is an operator attestation, not authenticated network identity. Slots are declared capacity, not reserved resources. No network listener, remote execution or shared-filesystem deployment. Next: atomic task reservations and fencing.

Batch B: StationQueue uses the same local registry database and BEGIN IMMEDIATE for capability/heartbeat checks, slot counting, priority selection and unique task reservation. Uncertain tasks retain capacity. Completion is transport-level only; tokens are local claim identifiers, not authentication. No remote worker or automatic recovery. CI pending.
