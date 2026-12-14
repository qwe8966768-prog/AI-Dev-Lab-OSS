"""Generate local Git handoff reports, with optional identifying metadata."""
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


def snapshot(root, include_identifiers=False):
    root = Path(root).resolve()
    git(root, 'rev-parse', '--show-toplevel')
    # -z avoids ambiguity with unusual filenames; disable rename detection.
    entries = git(root, 'status', '--porcelain=v1', '-z', '--no-renames', '--untracked-files=no').split('\0')
    entries = [e for e in entries if e]
    result = {'generated_utc': datetime.now(timezone.utc).isoformat(),
              'tracked_changes': len(entries),
              'status_codes': [e[:2] for e in entries]}
    if include_identifiers:
        result.update(branch=git(root, 'rev-parse', '--abbrev-ref', 'HEAD'),
                      commit=git(root, 'rev-parse', 'HEAD'),
                      paths=[e[3:] for e in entries],
                      recent_commits=git(root, 'log', '-5', '--format=%h').splitlines())
    return result


def render(report, fmt='json', lang='en'):
    if fmt == 'json':
        return json.dumps(report, ensure_ascii=False, indent=2)
    labels = ('開發交接報告', '待完成任務', '已知問題', '下一步') if lang == 'zh-TW' else ('Development handoff', 'Pending tasks', 'Known issues', 'Next steps')
    # JSON code fence is longer than any backtick run in the payload.
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    fence = '`' * max(3, max((len(x) for x in __import__('re').findall(r'`+', payload)), default=0) + 1)
    return f'# {labels[0]}\n\n{fence}json\n{payload}\n{fence}\n' + ''.join(f'\n## {label}\n\n- TODO\n' for label in labels[1:])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('repository', nargs='?', default='.')
    p.add_argument('-o', '--output', help='New output file; existing files are not overwritten')
    p.add_argument('--format', choices=['json', 'markdown'], default='json')
    p.add_argument('--lang', choices=['en', 'zh-TW'], default='en')
    p.add_argument('--include-identifiers', action='store_true', help='Include potentially confidential Git identifiers and paths')
    a = p.parse_args()
    try:
        report = render(snapshot(a.repository, a.include_identifiers), a.format, a.lang)
        if a.output:
            with open(a.output, 'x', encoding='utf-8') as f:
                f.write(report+'\n')
        else:
            print(report)
    except (RuntimeError, OSError, subprocess.TimeoutExpired) as e:
        p.exit(1, f'Error: {e}\n')

if __name__ == '__main__':
    main()
