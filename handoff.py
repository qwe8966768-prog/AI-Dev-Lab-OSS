"""Generate a local, metadata-only Git handoff report."""
import argparse
import json
import subprocess
from pathlib import Path
from datetime import datetime, timezone


def git(root, *args):
    p = subprocess.run(['git', '-C', str(root), *args], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30)
    if p.returncode:
        raise RuntimeError(p.stderr.strip() or 'Git command failed')
    return p.stdout.strip('\n')


def snapshot(root):
    root = Path(root).resolve()
    git(root, 'rev-parse', '--show-toplevel')
    return {'generated_utc': datetime.now(timezone.utc).isoformat(),
            'branch': git(root, 'rev-parse', '--abbrev-ref', 'HEAD'),
            'commit': git(root, 'rev-parse', 'HEAD'),
            'status': git(root, 'status', '--porcelain=v1', '--untracked-files=no').splitlines(),
            'recent_commits': git(root, 'log', '-5', '--format=%h').splitlines()}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('repository', nargs='?', default='.')
    p.add_argument('-o', '--output', help='New output file; existing files are not overwritten')
    a = p.parse_args()
    try:
        report = json.dumps(snapshot(a.repository), ensure_ascii=False, indent=2)
        if a.output:
            with open(a.output, 'x', encoding='utf-8') as f:
                f.write(report+'\n')
        else:
            print(report)
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
        p.exit(1, f'Error: {e}\n')

if __name__ == '__main__':
    main()
