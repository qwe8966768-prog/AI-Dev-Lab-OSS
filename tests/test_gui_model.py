import unittest
from gui_model import Dashboard,SECTIONS
from gui_app import LABELS

class DashboardTests(unittest.TestCase):
    def test_sections(self):
        self.assertEqual(set(SECTIONS),set(LABELS))
        for section in SECTIONS:
            self.assertEqual(Dashboard().view(section),dict(section=section,mode="DEMO",connected=False,items=()))
    def test_invalid(self):
        with self.assertRaises(ValueError):
            Dashboard().view("unknown")
