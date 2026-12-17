import unittest
from gui_readonly import project_report

class ReadOnlyTests(unittest.TestCase):
    def report(self):
        return {"tasks":dict(pending=1,running=0,done=0,uncertain=0),"stations":[dict(id="a",slots=2,seen=100,reserved=1)]}
    def test_projection(self):
        v=project_report(self.report())
        self.assertEqual(v.tasks[0].state,"1")
        self.assertEqual(v.stations[0].state,"未判定")
    def test_capacity(self):
        r=self.report()
        r["stations"][0]["reserved"]=3
        with self.assertRaises(ValueError): project_report(r)
    def test_duplicate(self):
        r=self.report()
        r["stations"]*=2
        with self.assertRaises(ValueError): project_report(r)
    def test_no_extra_fields(self):
        r=self.report()
        r["stations"][0]["token"]="secret"
        with self.assertRaises(ValueError): project_report(r)
