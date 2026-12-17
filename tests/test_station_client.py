import tempfile
import unittest
from pathlib import Path
from workstation import Workstation
from workstation_store import WorkstationStore
from station_commands import StationCommands
from station_queue import StationQueue
from station_client import ClientSequence,StationClient

class ClientTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.s=WorkstationStore.initialize(self.root/"server.db")
        self.s.enroll(Workstation("a",("cad",),1),authorized=True)
        self.key=b"a"*32
        self.server=StationCommands(self.s,lambda _:self.key,lambda:100)
        self.seq=ClientSequence(self.root/"client.db","a")
        self.client=StationClient(self.seq,self.key,self.server.execute_signed)
        StationQueue(self.s).submit("task","cad",authorized=True)
    def test_roundtrip(self):
        self.assertEqual(self.client.request("heartbeat",{}),{"ok":True})
        claim=self.client.request("claim",{})["claim"]
        self.client.request("finish",dict(task=claim[0],token=claim[1],outcome="done"))
        self.assertEqual(StationQueue(self.s).status("task"),("done","a"))
    def test_restart(self):
        self.client.request("heartbeat",{})
        seq=ClientSequence(self.root/"client.db","a")
        client=StationClient(seq,self.key,self.server.execute_signed)
        self.assertIsNotNone(client.request("claim",{})["claim"])
    def test_lost_response(self):
        self.client.request("heartbeat",{})
        def lost(*args):
            self.server.execute_signed(*args)
            raise OSError("lost")
        with self.assertRaises(RuntimeError):
            StationClient(self.seq,self.key,lost).request("claim",{})
        self.assertEqual(self.client.request("status",{})["receipt"]["state"],"running")
    def test_tampered_response(self):
        def tamper(*args):
            body,mac=self.server.execute_signed(*args)
            return b"{}",mac
        with self.assertRaises(RuntimeError):
            StationClient(self.seq,self.key,tamper).request("heartbeat",{})
