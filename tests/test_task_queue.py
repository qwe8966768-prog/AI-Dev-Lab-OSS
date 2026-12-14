import tempfile
import unittest
from pathlib import Path
from task_queue import initialize, add_task, list_tasks, transition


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
        transition(self.path, key, 'pending', 'in_progress', 'verify')
        transition(self.path, key, 'in_progress', 'done')
        self.assertEqual(list_tasks(self.path, 'done')[0]['next_step'], 'verify')
        self.assertEqual(list_tasks(self.path, 'pending'), [])

    def test_stale_state(self):
        key = add_task(self.path, 'test')
        transition(self.path, key, 'pending', 'in_progress')
        with self.assertRaises(ValueError):
            transition(self.path, key, 'pending', 'blocked')
        self.assertEqual(list_tasks(self.path)[0]['state'], 'in_progress')

    def test_invalid_transition(self):
        key = add_task(self.path, 'test')
        with self.assertRaises(ValueError):
            transition(self.path, key, 'pending', 'done')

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
        transition(self.path, key, 'pending', 'blocked')
        transition(self.path, key, 'blocked', 'in_progress')
        self.assertEqual(list_tasks(self.path)[0]['state'], 'in_progress')
