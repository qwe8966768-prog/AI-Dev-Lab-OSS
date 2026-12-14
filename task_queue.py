"""Local SQLite task queue; stores metadata only and never runs tasks."""
import argparse
import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

STATES = ('pending', 'in_progress', 'blocked', 'done')
TRANSITIONS = {'pending': ('in_progress', 'blocked'),
               'in_progress': ('blocked', 'done'),
               'blocked': ('pending', 'in_progress'), 'done': ()}


def now():
    return datetime.now(timezone.utc).isoformat()


def initialize(path):
    path = Path(path)
    fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    os.close(fd)
    try:
        with closing(sqlite3.connect(path)) as db, db:
            db.execute('CREATE TABLE tasks (id TEXT PRIMARY KEY, title TEXT NOT NULL, state TEXT NOT NULL, next_step TEXT NOT NULL, created_utc TEXT NOT NULL, updated_utc TEXT NOT NULL, revision INTEGER NOT NULL DEFAULT 0)')
            db.execute('PRAGMA user_version=2')
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def migrate(path):
    """Explicit transactional upgrade of a version-1 database."""
    uri = Path(path).resolve().as_uri() + '?mode=rw'
    with closing(sqlite3.connect(uri, uri=True)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        version = db.execute('PRAGMA user_version').fetchone()[0]
        if version == 2:
            return
        if version != 1:
            raise ValueError('Unsupported queue schema')
        db.execute('ALTER TABLE tasks ADD COLUMN revision INTEGER NOT NULL DEFAULT 0')
        db.execute('PRAGMA user_version=2')


def connect(path, readonly=False):
    mode = 'ro' if readonly else 'rw'
    db = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=' + mode, uri=True)
    db.row_factory = sqlite3.Row
    if db.execute('PRAGMA user_version').fetchone()[0] != 2:
        db.close()
        raise ValueError('Unsupported queue schema; migrate version 1 explicitly')
    return db


def validate_text(title, next_step):
    if not isinstance(title, str) or not title.strip() or not isinstance(next_step, str):
        raise ValueError('Invalid task text')
    if len(title.encode('utf-8')) + len(next_step.encode('utf-8')) > 100000:
        raise ValueError('Task text exceeds size limit')


def add_task(path, title, next_step=''):
    validate_text(title, next_step)
    task_id = uuid4().hex
    timestamp = now()
    with closing(connect(path)) as db, db:
        db.execute('INSERT INTO tasks (id,title,state,next_step,created_utc,updated_utc) VALUES (?, ?, ?, ?, ?, ?)',
                   (task_id, title, 'pending', next_step, timestamp, timestamp))
    return task_id


def list_tasks(path, state=None):
    if state is not None and state not in STATES:
        raise ValueError('Invalid state')
    with closing(connect(path, readonly=True)) as db:
        sql = 'SELECT * FROM tasks'
        params = ()
        if state is not None:
            sql += ' WHERE state = ?'
            params = (state,)
        return [dict(row) for row in db.execute(sql + ' ORDER BY created_utc, id', params)]


def transition(path, task_id, expected_state, new_state, next_step=None, *, expected_revision):
    if type(expected_revision) is not int or expected_revision < 0 or expected_revision >= 2**63-1:
        raise ValueError('Invalid expected revision')
    if new_state not in TRANSITIONS.get(expected_state, ()):
        raise ValueError('Invalid state transition')
    if next_step is not None:
        validate_text('task', next_step)
    with closing(connect(path)) as db, db:
        result = db.execute('UPDATE tasks SET state=?, next_step=COALESCE(?, next_step), updated_utc=?, revision=revision+1 WHERE id=? AND state=? AND revision=?',
                            (new_state, next_step, now(), task_id, expected_state, expected_revision))
        if result.rowcount != 1:
            raise ValueError('Task missing or state/revision changed; reload before retrying')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('database')
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('init')
    sub.add_parser('migrate')
    add = sub.add_parser('add')
    add.add_argument('title')
    add.add_argument('--next', dest='next_step', default='')
    ls = sub.add_parser('list')
    ls.add_argument('--state', choices=STATES)
    change = sub.add_parser('set')
    change.add_argument('id')
    change.add_argument('--from', dest='expected', choices=STATES, required=True)
    change.add_argument('--to', dest='target', choices=STATES, required=True)
    change.add_argument('--next', dest='next_step')
    change.add_argument('--revision', type=int, required=True)
    a = p.parse_args()
    try:
        if a.command == 'init':
            initialize(a.database)
        elif a.command == 'migrate':
            migrate(a.database)
        elif a.command == 'add':
            print(add_task(a.database, a.title, a.next_step))
        elif a.command == 'list':
            print(json.dumps(list_tasks(a.database, a.state), ensure_ascii=False, indent=2))
        else:
            transition(a.database, a.id, a.expected, a.target, a.next_step, expected_revision=a.revision)
    except (ValueError, OSError, sqlite3.Error) as e:
        p.exit(1, f'Error: {e}\n')


if __name__ == '__main__':
    main()
