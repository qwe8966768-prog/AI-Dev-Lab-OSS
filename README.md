# AI-Dev-Lab OSS

A local Git handoff and offline AI collaboration toolkit (v0.5 RC1 development preview; release validation pending). It helps developers transfer project status between sessions and tools without sending source files to a service.

## Quick start

Requires Python 3.10+ and Git. No external Python dependencies or API credentials.

    git clone https://github.com/qwe8966768-prog/AI-Dev-Lab-OSS.git
    cd AI-Dev-Lab-OSS
    python handoff.py .
    python handoff.py . --format markdown --lang zh-TW -o handoff.md
    python -m unittest discover -s tests -v

Pass any local Git working tree as the repository argument. Default reports include a UTC timestamp, tracked change count and status codes. Use --include-identifiers only when necessary to include branch names, commit IDs and tracked paths (requires an existing commit). Untracked files and file contents are not collected. Review all reports before sharing; default redaction is not a comprehensive security guarantee.

Markdown includes editable TODO sections for pending tasks, known issues and next steps. These sections are not automatically inferred.

## 繁體中文

本工具用於跨 AI 對話的 Git 開發交接，預設只輸出時間、已追蹤檔案變更數量及狀態碼。支援 JSON 及 Markdown，Markdown 標題可選中英文，任務與下一步需手動填寫。若需要分支、Commit 與檔名，可加上 --include-identifiers，但須先確認資料可公開。工具本身不發送網路請求。

Windows: run handoff.cmd from Command Prompt, optionally followed by a repository path and CLI arguments.

## Roadmap

- v0.2: Task checkpoints and recovery metadata.
- v0.3: Provider-independent agent interfaces.

The v0.2 through v0.4 features below are development previews. This is a new project; adoption is not yet established. See CONTRIBUTING.md and SECURITY.md. MIT license.

## V0.2 development preview

Create a private state directory (keep it outside the repository or explicitly ignore it in the target repository).

    python task_queue.py /private/tasks.sqlite3 init
    python task_queue.py /private/tasks.sqlite3 add "Review tests" --next "Run regression tests"
    python task_queue.py /private/tasks.sqlite3 list
    python checkpoint.py save . /private/task.checkpoint.json --task "Review tests" --next "Run regression tests"
    python combined_handoff.py . --database /private/tasks.sqlite3 --checkpoint /private/task.checkpoint.json --format markdown --lang zh-TW

Replace /private with an existing local directory. On Windows use an appropriate Windows path. Checkpoints and task databases are unencrypted private records. The combined report omits task text and Git identifiers by default; explicitly opt in with --include-task-text or --include-identifiers. The sources are read independently, not as an atomic snapshot. Review every report before sharing. This tool never executes tasks or restores source code.

### 中文說明

V0.2 開發版支援本機 SQLite 任務佇列、不可覆寫的任務檢查點與整合交接報告。請將私人資料存放在專案外，或確認目標專案的 Git 忽略規則。預設僅輸出統計與比對結果，不包含任務文字及 Git 識別資訊。資料庫與檢查點未加密，且不同資料來源非同步原子快照。恢復檢查不會執行任務或修改 Git 歷史。

### Linking a checkpoint to a task

Copy the task ID returned by the queue's add command and pass it to checkpoint save using --task-id ID. Supply the corresponding task title, state and next step. Combined reports classify the linkage as matched, changed, missing, unlinked or not_checked. This is a consistency check, not proof that a task was executed, and the identifier is omitted from the combined report. Older checkpoints remain supported.

使用 --task-id 指定佇列任務 ID，並填寫對應任務名稱、狀態及下一步。整合報告會比對資料是否一致，但不會自動執行任務。舊版檢查點仍可使用。

### Queue revision control (RC2)

Back up an existing version-1 database before upgrading. Run `python task_queue.py /private/tasks.sqlite3 migrate` explicitly; normal commands do not migrate automatically. List tasks to obtain the current ID, state and revision. For a new pending task with revision 0, run `python task_queue.py /private/tasks.sqlite3 set TASK_ID --from pending --to in_progress --revision 0`. Replace TASK_ID and revision with actual values. Each successful transition increments the revision. Stale updates fail; reload before retrying.

RC2 使用任務版本號防止過期更新。舊資料庫請先備份，再明確執行 migrate。更新任務前先讀取最新狀態及 revision；更新成功後版本號加一。此功能不代表跨資料來源的原子快照。

### Checkpoint publication (RC3)

Checkpoint creation requires a local filesystem that supports hard links. A complete temporary file is published without overwriting existing checkpoints. Unsupported filesystems fail rather than silently falling back to unsafe writes. A hard process kill may leave private `.checkpoint-*.tmp` files; remove only confirmed abandoned files when no writer is active. This is not a power-loss durability guarantee.

RC3 採用完整暫存檔寫入後再以硬連結發布，不覆寫正式檔案。不支援硬連結的檔案系統會拒絕寫入。強制中斷可能留下私人暫存檔；確認無寫入程序後才可清理。

## V0.3 development preview

See [provider collaboration](docs/provider-collaboration.md) for the offline adapter, registry, role routing, queue integration, opt-in stage journal and manual interruption reconciliation. No real AI API adapters, automatic code execution, automatic resume or verified autonomous development are provided. Cross-platform release validation remains pending.

V0.3 提供離線角色協作、任務佇列整合、選擇性成果保存及人工中斷重整。尚未提供真實 AI API、自動執行程式或斷點續跑。

## V0.4 RC8

See [output budgets and usage](docs/output-budget.md). Optional global and provider output caps, explicit budget requeue, and historical usage reports are available. UnifiedBudget provides opt-in persistent output reservations and atomic settlement/outcome records; unified_report provides historical rate estimates. No real account quota, automatic stage resume or real API adapters. Windows and Linux RC7 CI passed; macOS and RC8 validation pending.

## V0.5 RC1

See [workflow](docs/workflow.md) for explicit task graphs, offline role proposals, operator acceptance, bounded claims and private snapshots. No autonomous code execution, automatic decomposition or verified evidence. Release validation pending.
