# AI-Dev-Lab OSS

Early prototype (v0.1.0-dev) for local, provider-independent AI development handoffs. Python 3.10+ and Git required. No API key or third-party Python packages required.

## Quick start

```sh
git clone https://github.com/qwe8966768-prog/AI-Dev-Lab-OSS.git
cd AI-Dev-Lab-OSS
python handoff.py /path/to/git/repo
python handoff.py /path/to/git/repo -o handoff.json
python -m unittest discover -s tests -v
```

Reports include branch, commit, tracked change status and recent commit IDs. No file contents, diffs, remote URLs or untracked files are collected. Tracked filenames and branch names can still reveal confidential information; review reports before sharing. Requires an existing commit. No network requests are made by this tool.

## 繁體中文

本專案為 AI 開發交接工具的初期原型。可輸出 Git 分支、提交識別碼與已追蹤檔案變更狀態。不讀取檔案內容、不收集未追蹤檔案，不需 API 金鑰。分享前仍須人工檢查檔名與分支名稱。使用方式：安裝 Python 3.10 以上與 Git，依上方指令下載專案並執行。

## Roadmap

- v0.1: Markdown handoff, configurable filename redaction, expanded tests.
- v0.2: Task checkpoints and recovery metadata.
- v0.3: Provider-independent agent interfaces.

Task recovery and multi-agent collaboration are planned, not implemented. Contributions are welcome; see CONTRIBUTING.md and SECURITY.md.

License: MIT.
