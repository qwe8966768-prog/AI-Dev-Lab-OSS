import unittest
from gui_snapshot import DemoSnapshot,DisplayRow

class PanelTests(unittest.TestCase):
    def test_roles(self):
        self.assertEqual(len(DemoSnapshot().rows("collaboration")),3)
    def test_unknown_quota(self):
        self.assertEqual(DemoSnapshot().rows("accounts")[0].detail,"額度未知")
    def test_history_empty(self):
        self.assertEqual(DemoSnapshot().rows("history"),())
    def test_custom_history(self):
        row=DisplayRow("DEMO","待審查","示範紀錄")
        self.assertEqual(DemoSnapshot(history=(row,)).rows("history"),(row,))
