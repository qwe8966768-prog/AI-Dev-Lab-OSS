import tempfile
import unittest
from pathlib import Path
from workstation import Workstation,availability
from workstation_store import WorkstationStore

class StationTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"stations.db"
        self.s=WorkstationStore.initialize(self.path)
        self.w=Workstation("a",("cad","test"),2)
    def test_enrollment(self):
        with self.assertRaises(ValueError):
            self.s.enroll(self.w)
        self.s.enroll(self.w,authorized=True)
        self.assertEqual(self.s.candidates("cad",100),())
    def test_heartbeat(self):
        self.s.enroll(self.w,authorized=True)
        self.s.heartbeat("a",100,authorized=True)
        self.assertEqual(WorkstationStore(self.path).candidates("cad",160),(self.w,))
        self.assertEqual(self.s.candidates("cad",161),())
        self.assertEqual(self.s.candidates("other",100),())
    def test_replay(self):
        self.s.enroll(self.w,authorized=True)
        self.s.heartbeat("a",100,authorized=True)
        for n in (99,100):
            with self.assertRaises(ValueError):
                self.s.heartbeat("a",n,authorized=True)
    def test_unknown(self):
        with self.assertRaises(ValueError):
            self.s.heartbeat("unknown",100,authorized=True)
    def test_invalid(self):
        with self.assertRaises(ValueError):
            Workstation("a",("cad","cad"),2)
        with self.assertRaises(ValueError):
            availability(101,100)
