import unittest
from dataclasses import FrozenInstanceError
from development_goal import DevelopmentGoal,AcceptanceCriterion

class GoalTests(unittest.TestCase):
    def setUp(self):
        self.c=AcceptanceCriterion("tests","Regression tests pass")
    def test_valid(self):
        g=DevelopmentGoal("goal","Fix bug",(self.c,))
        self.assertEqual(g.max_rounds,3)
        with self.assertRaises(FrozenInstanceError):
            g.max_rounds=9
    def test_empty(self):
        with self.assertRaises(ValueError):
            DevelopmentGoal("goal","Fix bug",())
    def test_duplicate(self):
        with self.assertRaises(ValueError):
            DevelopmentGoal("goal","Fix bug",(self.c,self.c))
    def test_mutable(self):
        with self.assertRaises(ValueError):
            DevelopmentGoal("goal","Fix bug",[self.c])
    def test_round_limits(self):
        for n in (0,11,True):
            with self.subTest(n=n),self.assertRaises(ValueError):
                DevelopmentGoal("goal","Fix bug",(self.c,),n)
    def test_invalid_criterion(self):
        with self.assertRaises(ValueError):
            AcceptanceCriterion("bad id","Test")
        with self.assertRaises(ValueError):
            AcceptanceCriterion("test"," ")
