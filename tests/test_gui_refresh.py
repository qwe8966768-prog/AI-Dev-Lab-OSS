import unittest
from gui_refresh import CoordinatorRefresh

def report():
    return {"tasks":dict(pending=1,running=0,done=0,uncertain=0),"stations":[]}

class RefreshTests(unittest.TestCase):
    def test_success(self):
        result=CoordinatorRefresh(report).refresh()
        self.assertEqual(result.state,"READ_ONLY")
        self.assertEqual(result.view.tasks[0].state,"1")
    def test_initial_failure(self):
        result=CoordinatorRefresh(lambda:None).refresh()
        self.assertEqual(result.state,"UNAVAILABLE")
        self.assertIsNone(result.view)
    def test_stale(self):
        values=iter([report(),None,report()])
        reader=CoordinatorRefresh(lambda:next(values))
        first=reader.refresh()
        stale=reader.refresh()
        self.assertEqual(stale.state,"STALE")
        self.assertIs(stale.view,first.view)
        self.assertEqual(reader.refresh().state,"READ_ONLY")
    def test_exception_sanitized(self):
        def fail():
            raise RuntimeError("private credential")
        self.assertNotIn("private",repr(CoordinatorRefresh(fail).refresh()))
