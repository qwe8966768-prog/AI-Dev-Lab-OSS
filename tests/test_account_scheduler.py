import unittest
from quota_observation import QuotaObservation,quota_state
from account_scheduler import AccountAvailability,propose_account

class QuotaTests(unittest.TestCase):
    def test_unknown_and_stale(self):
        self.assertEqual(quota_state(QuotaObservation("a",100,None),now=101),"unknown")
        self.assertEqual(quota_state(QuotaObservation("a",100,90),now=401),"stale")
    def test_reset_not_replenishment(self):
        self.assertEqual(quota_state(QuotaObservation("a",100,0,110),now=110),"refresh_required")
    def test_pause_and_fresh_recovery(self):
        self.assertEqual(quota_state(QuotaObservation("a",100,9),now=101),"paused")
        self.assertEqual(quota_state(QuotaObservation("a",102,10),now=103),"ready")
    def test_invalid(self):
        with self.assertRaises(ValueError):
            QuotaObservation("a",100,True)
        with self.assertRaises(ValueError):
            quota_state(QuotaObservation("a",100,90),now=99)
    def test_selection(self):
        def a(name,pct,auth=True,busy=False):
            return AccountAvailability(QuotaObservation(name,100,pct),auth,busy)
        self.assertEqual(propose_account((a("a",99,False),a("b",98,busy=True),a("c",50),a("d",70)),now=101),"d")
    def test_no_candidate(self):
        self.assertIsNone(propose_account((AccountAvailability(QuotaObservation("a",100,0),True,False),),now=101))
    def test_duplicate(self):
        a=AccountAvailability(QuotaObservation("a",100,90),True,False)
        with self.assertRaises(ValueError):
            propose_account((a,a),now=101)
