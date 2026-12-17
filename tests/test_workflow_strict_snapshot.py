import unittest
import json
from workflow_checkpoint import encode,decode
from workflow_state import Workflow
from workflow_plan import Plan,Task
from development_goal import DevelopmentGoal,AcceptanceCriterion

class StrictSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.data=json.loads(encode(Workflow(Plan(DevelopmentGoal("g","Goal",(AcceptanceCriterion("c","Check"),)),(Task("a","Task"),Task("b","Next",("a",)))))))
    def check(self):
        with self.assertRaises(ValueError):
            decode(json.dumps(self.data).encode())
    def test_string_dependencies(self):
        self.data["plan"]["tasks"][1]["dependencies"]="a"
        self.check()
    def test_unknown_field(self):
        self.data["extra"]=True
        self.check()
    def test_nonarray_evidence(self):
        self.data["evidence"]={}
        self.check()
