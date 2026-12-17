# V0.3 provider collaboration preview (dev.4)

The fixed offline collaboration sequence is developer → reviewer → tester.
Register trusted local adapters with code, review and test capability labels.
Call collaborate(router, task, max_steps=3, max_output_tokens=1024).
The result contains completed stage drafts, provider IDs, status and a safe error code if blocked.
A completed sequence is not proof of successful software development, review or test execution.

Prior outputs are passed as explicitly untrusted text. This is not a prompt-injection defense.
No external providers are selected by this workflow; this is a selection policy, not a network sandbox.
There are no automatic retries of the same adapter, wall-clock timeouts, parallel execution, persistent stage records or real API adapters.
Token limits apply per request and do not enforce aggregate usage or monetary cost.
Keep results private; the drafts may contain confidential text.

本版使用離線模擬流程，依序由開發者、審查者及測試者產生草稿。遇到異常或步數上限時停止，保留已完成階段於記憶體。完成狀態不代表實際程式修改、測試或驗收成功。尚未支援持久化、逾時或真實 AI API。

Dev.5: optional max_attempts (1–3, default 1) permits fallback after ProviderUnavailable. External failures stop immediately; ambiguous errors never trigger fallback. Adapters must only signal ProviderUnavailable when no work was accepted. This is not a guarantee against duplicate charges. Collaboration remains local-only.

Dev.6: queue_runner.run_pending explicitly claims a pending task using its revision, runs offline collaboration, and moves it to blocked for human review. Drafts remain in memory, not SQLite. Interrupted claims remain in_progress; reconcile manually before retrying. No automatic recovery, replay, or done transition. Use trusted local adapters and private databases.

Dev.7: persist_stages=True explicitly enables an unencrypted stage journal in the private queue database. Each completed stage is committed separately under the active claim revision. Callback/storage failures stop execution and leave the claim in progress. Read saved drafts with read_stages; no automatic replay or resume. A crash between adapter return and journal commit remains ambiguous. Do not share the database.

Dev.8: recovery.inspect_interrupted validates saved stage structure in a read-only snapshot. reconcile_interrupted requires explicit worker_stopped=True and moves the matching claim to blocked without replay. The flag is operator attestation, not process detection. A missing stage does not prove the adapter never ran. No automatic resume or integrity authentication.

RC1 candidate: adapter errors are sanitized at the provider boundary. External adapters may be selected initially with explicit dual consent, but are never selected as fallback. Earlier dev notes describe historical behavior.
