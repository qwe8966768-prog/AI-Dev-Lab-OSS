import tempfile
import unittest
from pathlib import Path
from workstation import Workstation
from workstation_store import WorkstationStore
from station_protocol import sign,verify
from station_auth import StationAuthenticator

class AuthTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.s=WorkstationStore.initialize(Path(tmp.name)/"s.db")
        self.s.enroll(Workstation("a",("cad",),1),authorized=True)
        self.key=b"a"*32
        self.lookup=lambda ident:self.key if ident=="a" else None
        self.auth=StationAuthenticator(self.s,self.lookup)
    def send(self,n,payload=b"{}",action="heartbeat"):
        self.auth.consume("a",n,action,payload,sign(self.key,"a",n,action,payload))
    def test_replay_persistent(self):
        self.send(1)
        self.auth=StationAuthenticator(self.s,self.lookup)
        with self.assertRaises(ValueError):
            self.send(1)
        self.send(2)
    def test_tamper(self):
        sig=sign(self.key,"a",1,"heartbeat",b"{}")
        for action,payload in (("claim",b"{}"),("heartbeat",b"x")):
            with self.assertRaises(ValueError):
                self.auth.consume("a",1,action,payload,sig)
        self.send(1)
    def test_wrong_key(self):
        with self.assertRaises(ValueError):
            self.auth.consume("a",1,"heartbeat",b"{}",sign(b"b"*32,"a",1,"heartbeat",b"{}"))
    def test_unknown(self):
        with self.assertRaises(ValueError):
            self.auth.consume("b",1,"heartbeat",b"{}",sign(self.key,"b",1,"heartbeat",b"{}"))
    def test_bounds(self):
        for n in (0,True,2**63):
            with self.assertRaises(ValueError):
                sign(self.key,"a",n,"claim",b"")
        with self.assertRaises(ValueError):
            sign(self.key,"a",1,"claim",b"x"*65537)
    def test_station_binding(self):
        sig=sign(self.key,"a",1,"claim",b"")
        self.assertFalse(verify(self.key,"b",1,"claim",b"",sig))
