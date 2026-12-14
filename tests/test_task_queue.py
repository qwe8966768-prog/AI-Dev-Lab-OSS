import tempfile
import unittest
from pathlib import Path
from task_queue import initialize, add_task, list_tasks, transition, migrate


class QueueTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'tasks.sqlite3'
        initialize(self.path)

    def test_add(self):
        key = add_task(self.path, '測試任務', 'next')
        row = list_tasks(self.path)[0]
        self.assertEqual((row['id'], row['title'], row['state']), (key, '測試任務', 'pending'))

    def test_transition(self):
        key = add_task(self.path, 'test')
        transition(self.path, key, 'pending', 'in_progress', 'verify', expected_revision=0)
        transition(self.path, key, 'in_progress', 'done', expected_revision=1)
        self.assertEqual(list_tasks(self.path, 'done')[0]['next_step'], 'verify')
        self.assertEqual(list_tasks(self.path, 'pending'), [])

    def test_stale_state(self):
        key = add_task(self.path, 'test')
        transition(self.path, key, 'pending', 'in_progress', expected_revision=0)
        with self.assertRaises(ValueError):
            transition(self.path, key, 'pending', 'blocked', expected_revision=0)
        self.assertEqual(list_tasks(self.path)[0]['state'], 'in_progress')

    def test_invalid_transition(self):
        key = add_task(self.path, 'test')
        with self.assertRaises(ValueError):
            transition(self.path, key, 'pending', 'done', expected_revision=0)

    def test_no_overwrite(self):
        add_task(self.path, 'keep')
        with self.assertRaises(FileExistsError):
            initialize(self.path)
        self.assertEqual(len(list_tasks(self.path)), 1)

    def test_missing_database(self):
        import sqlite3
        missing = self.path.with_name('missing.sqlite3')
        with self.assertRaises(sqlite3.Error):
            list_tasks(missing)
        self.assertFalse(missing.exists())

    def test_invalid_text(self):
        with self.assertRaises(ValueError):
            add_task(self.path, ' ')
        with self.assertRaises(ValueError):
            add_task(self.path, 'x' * 100001)
        self.assertEqual(list_tasks(self.path), [])

    def test_block_and_resume(self):
        key = add_task(self.path, 'test')
        transition(self.path, key, 'pending', 'blocked', expected_revision=0)
        transition(self.path, key, 'blocked', 'in_progress', expected_revision=1)
        self.assertEqual(list_tasks(self.path)[0]['state'], 'in_progress')

    def test_aba(self):
        key = add_task(self.path, 'test')
        transition(self.path, key, 'pending', 'blocked', expected_revision=0)
        transition(self.path, key, 'blocked', 'pending', expected_revision=1)
        with self.assertRaises(ValueError):
            transition(self.path, key, 'pending', 'in_progress', expected_revision=0)
        row = list_tasks(self.path)[0]
        self.assertEqual((row['state'], row['revision']), ('pending', 2))
        transition(self.path, key, 'pending', 'in_progress', expected_revision=2)
        self.assertEqual(list_tasks(self.path)[0]['revision'], 3)

    def test_migration(self):
        import sqlite3
        from contextlib import closing
        legacy = self.path.with_name('legacy.sqlite3')
        with closing(sqlite3.connect(legacy)) as db, db:
            db.execute('CREATE TABLE tasks (id TEXT PRIMARY KEY, title TEXT NOT NULL, state TEXT NOT NULL, next_step TEXT NOT NULL, created_utc TEXT NOT NULL, updated_utc TEXT NOT NULL)')
            db.execute("INSERT INTO tasks VALUES ('id','title','pending','next','a','a')")
            db.execute('PRAGMA user_version=1')
        with self.assertRaises(ValueError):
            list_tasks(legacy)
        migrate(legacy)
        migrate(legacy)
        row = list_tasks(legacy)[0]
        self.assertEqual((row['title'], row['revision']), ('title', 0))

    def test_init_failure_cleanup(self):
        from unittest.mock import patch
        import sqlite3
        path = self.path.with_name('broken.sqlite3')
        with patch('task_queue.sqlite3.connect', side_effect=sqlite3.OperationalError('simulated failure')):
            with self.assertRaises(sqlite3.OperationalError):
                initialize(path)
        self.assertFalse(path.exists())

    def test_invalid_revision(self):
        key = add_task(self.path, 'test')
        for invalid in (-1, True, '0', 2**63-1):
            with self.assertRaises(ValueError):
                transition(self.path, key, 'pending', 'blocked', expected_revision=invalid)
        self.assertEqual(list_tasks(self.path)[0]['revision'], 0)

    def test_missing_migration_does_not_create(self):
        import sqlite3
        path = self.path.with_name('missing.sqlite3')
        with self.assertRaises(sqlite3.Error):
            migrate(path)
        self.assertFalse(path.exists())
