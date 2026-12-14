"""Local, immutable development checkpoints. Never modifies Git history."""
import argparse
import json
import re
import subprocess
from pathlib import Path
from datetime import datetime, timezone
from handoff import git

STATES = ("pending", "in_progress", "blocked", "done")
VERSION = 1

def baseline(repo):
    root = Path(git(repo, "rev-parse", "--show-toplevel")).resolve()
    return {
        "root": str(root),
        "commit": git(root, "rev-parse", "HEAD"),
        "branch": git(root, "rev-parse", "--abbrev-ref", "HEAD"),
        "dirty": bool(git(root, "status", "--porcelain=v1", "--untracked-files=normal")),
    }

def create_checkpoint(repo, path, task, state, next_step):
    if not isinstance(task, str) or not task.strip():
        raise ValueError("Task must not be empty")
    if state not in STATES or not isinstance(next_step, str):
        raise ValueError("Invalid task state or next step")
    data = {"schema_version": VERSION,
            "created_utc": datetime.now(timezone.utc).isoformat(),
            "task": task, "state": state, "next_step": next_step,
            "git": baseline(repo)}
    with Path(path).open("x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    return data

def load_checkpoint(path):
    with Path(path).open(encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int or data["schema_version"] != VERSION:
        raise ValueError("Unsupported checkpoint schema")
    if any(not isinstance(data.get(k), str) for k in ("created_utc", "task", "state", "next_step")) or not data["task"].strip() or data["state"] not in STATES:
        raise ValueError("Invalid checkpoint task")
    info = data.get("git")
    if not isinstance(info, dict) or any(not isinstance(info.get(k), str) for k in ("root", "commit", "branch")) or type(info.get("dirty")) is not bool:
        raise ValueError("Invalid Git baseline")
    if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", info["commit"]):
        raise ValueError("Invalid commit identifier")
    return data

def compare_checkpoint(repo, path):
    saved = load_checkpoint(path)
    current = baseline(repo)
    old = saved["git"]
    same_root = Path(old["root"]) == Path(current["root"])
    same_commit = old["commit"] == current["commit"]
    same_branch = old["branch"] == current["branch"]
    return {"same_root": same_root, "same_commit": same_commit,
            "same_branch": same_branch, "saved_dirty": old["dirty"],
            "current_dirty": current["dirty"],
            "baseline_matches": same_root and same_commit and same_branch and not old["dirty"] and not current["dirty"],
            "task": saved["task"], "state": saved["state"], "next_step": saved["next_step"]}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="command", required=True)
    save = sub.add_parser("save")
    save.add_argument("repository")
    save.add_argument("file")
    save.add_argument("--task", required=True)
    save.add_argument("--state", choices=STATES, default="in_progress")
    save.add_argument("--next", dest="next_step", default="")
    show = sub.add_parser("show")
    show.add_argument("file")
    check = sub.add_parser("check")
    check.add_argument("repository")
    check.add_argument("file")
    a = p.parse_args()
    try:
        if a.command == "save":
            create_checkpoint(a.repository, a.file, a.task, a.state, a.next_step)
            print("Checkpoint saved locally.")
        elif a.command == "show":
            print(json.dumps(load_checkpoint(a.file), ensure_ascii=False, indent=2))
        else:
            result = compare_checkpoint(a.repository, a.file)
            print(json.dumps(result, ensure_ascii=False, indent=2))
            if not result["baseline_matches"]:
                return 2
    except (ValueError, RuntimeError, OSError, subprocess.TimeoutExpired) as e:
        p.exit(1, f"Error: {e}\n")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
