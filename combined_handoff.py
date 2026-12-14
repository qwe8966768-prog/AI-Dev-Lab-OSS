"""Combine local Git, task queue and checkpoint metadata for handoff."""
import argparse
import sqlite3
import subprocess
from pathlib import Path
from handoff import snapshot, render
from checkpoint import compare_checkpoint
from task_queue import list_tasks, STATES


def combined(repo, database=None, checkpoint=None, include_identifiers=False,
             include_task_text=False):
    report = {"schema_version": 1, "git": snapshot(repo, include_identifiers)}
    if database is not None:
        tasks = list_tasks(database)
        counts = dict.fromkeys(STATES, 0)
        for task in tasks:
            if task["state"] not in counts:
                raise ValueError("Unknown queue state")
            counts[task["state"]] += 1
        report["queue"] = {"total": len(tasks), "counts": counts}
        if include_task_text:
            report["queue"]["tasks"] = [
                {k: t[k] for k in ("title", "state", "next_step")} for t in tasks
            ]
    if checkpoint is not None:
        comparison = compare_checkpoint(repo, checkpoint)
        keys = ("same_root", "same_commit", "same_branch", "saved_dirty",
                "current_dirty", "baseline_matches", "state")
        report["checkpoint"] = {k: comparison[k] for k in keys}
        task_id = comparison["task_id"]
        if task_id is None:
            linkage = "unlinked"
        elif database is None:
            linkage = "not_checked"
        else:
            linked = next((t for t in tasks if t["id"] == task_id), None)
            if linked is None:
                linkage = "missing"
            elif linked["state"] != comparison["state"] or linked["title"] != comparison["task"] or linked["next_step"] != comparison["next_step"]:
                linkage = "changed"
            else:
                linkage = "matched"
        report["checkpoint"]["task_linkage"] = linkage
        if include_task_text:
            report["checkpoint"].update(
                task=comparison["task"], next_step=comparison["next_step"])
    return report


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repository", nargs="?", default=".")
    p.add_argument("--database")
    p.add_argument("--checkpoint")
    p.add_argument("--include-identifiers", action="store_true")
    p.add_argument("--include-task-text", action="store_true",
                   help="Include private task text; review before sharing")
    p.add_argument("--format", choices=("json", "markdown"), default="json")
    p.add_argument("--lang", choices=("en", "zh-TW"), default="en")
    p.add_argument("-o", "--output")
    a = p.parse_args()
    try:
        report = combined(a.repository, a.database, a.checkpoint,
                          a.include_identifiers, a.include_task_text)
        output = render(report, a.format, a.lang)
        if a.output:
            with Path(a.output).open("x", encoding="utf-8") as f:
                f.write(output + "\n")
        else:
            print(output)
    except (ValueError, OSError, RuntimeError, sqlite3.Error, subprocess.TimeoutExpired) as e:
        p.exit(1, f"Error: {e}\n")


if __name__ == "__main__":
    main()
