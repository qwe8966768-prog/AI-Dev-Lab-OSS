import tempfile
import unittest
import json
from pathlib import Path
from workstation import Workstation
from workstation_store import WorkstationStore
from station_queue import StationQueue
from station_protocol import sign
from station_commands import StationCommands

class CommandTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.s=WorkstationStore.initialize(Path(tmp.name)/"s.db")
        for ident in ("a","b"):
            self.s.enroll(Workstation(ident,("cad",),1),authorized=True)
        self.keys={"a":b"a"*32,"b":b"b"*32}
        self.c=StationCommands(self.s,self.keys.get,lambda:100)
        self.q=StationQueue(self.s)
        self.q.submit("task","cad",authorized=True)
    def send(self,station,n,action,payload=b"{}"):
        return self.c.execute(station,n,action,payload,sign(self.keys[station],station,n,action,payload))
    def test_flow(self):
        self.send("a",1,"heartbeat")
        task,token=self.send("a",2,"claim")["claim"]
        body=json.dumps(dict(task=task,token=token,outcome="done")).encode()
        with self.assertRaises(ValueError):
            self.send("b",1,"finish",body)
        self.send("a",3,"finish",body)
        self.assertEqual(self.q.status(task),("done","a"))
    def test_replay(self):
        self.send("a",1,"heartbeat")
        self.send("a",2,"claim")
        with self.assertRaises(ValueError):
            self.send("a",2,"claim")
    def test_invalid_consumed(self):
        with self.assertRaises(ValueError):
            self.send("a",1,"heartbeat",b'{"now":1,"now":2}')
        with self.assertRaises(ValueError):
            self.send("a",1,"heartbeat")
        self.send("a",2,"heartbeat")
    def test_no_station_override(self):
        with self.assertRaises(ValueError):
            self.send("a",1,"heartbeat",b'{"station":"b"}')
        self.assertEqual(self.s.candidates("cad",100),())
    def test_atomic_unexpected_failure(self):
        from unittest.mock import patch
        self.send("a",1,"heartbeat")
        original=self.c._queue._claim
        def fail(db,*args,**kwargs):
            original(db,*args,**kwargs)
            raise RuntimeError("interrupted")
        with patch.object(self.c._queue,"_claim",side_effect=fail):
            with self.assertRaises(RuntimeError):
                self.send("a",2,"claim")
        self.assertEqual(self.q.status("task"),("pending",None))
        self.assertIsNotNone(self.send("a",2,"claim")["claim"])
