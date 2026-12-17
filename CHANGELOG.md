# Changelog

## 0.5.0 (RC1 candidate; validation pending)

- Immutable goals and task graphs, explicit workflow transitions and operator evidence gates.
- Bounded claims and one proposal per role per claim, manual snapshots and metadata reports.
- Offline budget integration; no automatic replay, execution or verified evidence.


## 0.4.0 (RC8 candidate; validation pending)

- Global and per-provider output reservations, usage estimates, guarded requeue and optional SQLite usage history.
- Isolate decimal calculations from caller arithmetic context.
- Unified SQLite global/provider reservations, atomic outcome journal, historical rate snapshots and aggregate estimates.
- No automatic stage resume or crash-safe remote billing; release validation pending.


## 0.3.0 (RC1 candidate; validation pending)

- Offline provider contract, registry, role routing and bounded collaboration.
- Opt-in local fallback, queue claim integration, stage journal and manual interruption reconciliation.
- Sanitize adapter exceptions and prohibit fallback to external adapters.
- No automatic execution or resume; cross-platform validation pending.


## 0.2.0 (development preview)

- Local task checkpoints and Git baseline comparisons.
- SQLite task queue with guarded state transitions.
- Combined JSON and bilingual Markdown reports with independent opt-in for task text and Git identifiers.
- Added regression test cases; cross-platform validation pending.

### RC2 changes

- Mandatory revision-based compare-and-set for task transitions.
- Explicit transactional queue schema v1 to v2 migration.
- Cleanup of newly created database after initialization failure.
- Added ABA, migration and failure regression tests; RC2 validation pending.

### RC3 changes

- Publish synced checkpoint contents using a non-overwriting same-directory hard link.
- Fail closed on filesystems without hard-link support.
- Ignore abandoned checkpoint staging files in this repository; other repositories require their own ignore rules.
- Added four publication failure and integrity tests.
- RC3 source 2ddc4ec: Windows and Ubuntu unittest steps succeeded for Python 3.10 and 3.12; macOS pending. Final release validation remains pending.

## 0.1.0 (release candidate)

- Default omission of branch names, commit IDs and tracked paths.
- Explicit --include-identifiers option for detailed reports.
- English and Traditional Chinese Markdown headings with manual TODO sections.
- JSON output and exclusive file creation retained.
- Six local unit tests; cross-platform CI configured.
- No comprehensive security audit; task recovery and multi-agent integration remain planned.

## 0.1.0-dev

- Initial local Git metadata report and two basic tests.
