import unittest
from gui_snapshot import DemoSnapshot,DisplayRow

class SnapshotTests(unittest.TestCase):
    def test_overview(self):
        self.assertEqual(DemoSnapshot().rows("overview")[0].state,"1")
    def test_tasks_and_stations(self):
        s=DemoSnapshot()
        self.assertEqual(s.rows("tasks"),s.tasks)
        self.assertEqual(s.rows("stations"),s.stations)
    def test_empty(self):
        self.assertEqual(DemoSnapshot(tasks=()).rows("overview")[0].state,"0")
    def test_invalid(self):
        with self.assertRaises(ValueError):
            DemoSnapshot(tasks=[])
        with self.assertRaises(ValueError):
            DisplayRow("", "x","x")
