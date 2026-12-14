# Changelog

## 0.2.0 (development preview)

- Local task checkpoints and Git baseline comparisons.
- SQLite task queue with guarded state transitions.
- Combined JSON and bilingual Markdown reports with independent opt-in for task text and Git identifiers.
- Added regression test cases; cross-platform validation pending.

## 0.1.0 (release candidate)

- Default omission of branch names, commit IDs and tracked paths.
- Explicit --include-identifiers option for detailed reports.
- English and Traditional Chinese Markdown headings with manual TODO sections.
- JSON output and exclusive file creation retained.
- Six local unit tests; cross-platform CI configured.
- No comprehensive security audit; task recovery and multi-agent integration remain planned.

## 0.1.0-dev

- Initial local Git metadata report and two basic tests.

### RC2 changes

- Mandatory revision-based compare-and-set for task transitions.
- Explicit transactional queue schema v1 to v2 migration.
- Cleanup of newly created database after initialization failure.
- Added ABA, migration and failure regression tests; RC2 validation pending.
