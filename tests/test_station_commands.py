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
    def test_signed_response(self):
        from station_response import verify_response
        key=self.keys["a"]
        body,mac=self.c.execute_signed("a",1,"heartbeat",b"{}",sign(key,"a",1,"heartbeat",b"{}"))
        self.assertTrue(verify_response(key,"a",1,"heartbeat",b"{}",body,mac))
        self.assertEqual(json.loads(body),{"ok":True})
    def test_persistent_revocation(self):
        self.send("a",1,"heartbeat")
        self.c.revoke("a",authorized=True)
        self.c=StationCommands(self.s,self.keys.get,lambda:101)
        self.keys["a"]=b"c"*32
        with self.assertRaises(ValueError):
            self.send("a",2,"claim")
        self.send("b",1,"heartbeat")
        self.assertIsNotNone(self.send("b",2,"claim")["claim"])
    def test_signing_failure_rolls_back(self):
        from unittest.mock import patch
        self.send("a",1,"heartbeat")
        with patch("station_commands.response_mac",side_effect=RuntimeError("failure")):
            with self.assertRaises(RuntimeError):
                self.c.execute_signed("a",2,"claim",b"{}",sign(self.keys["a"],"a",2,"claim",b"{}"))
        self.assertEqual(self.q.status("task"),("pending",None))
        self.assertIsNotNone(self.send("a",2,"claim")["claim"])
    def test_status_after_lost_claim(self):
        self.send("a",1,"heartbeat")
        self.send("a",2,"claim")
        self.c=StationCommands(self.s,self.keys.get,lambda:101)
        result=self.send("a",3,"status")
        self.assertEqual(result["receipt"],dict(sequence=2,action="claim",task="task",state="running"))
        self.assertEqual(self.send("a",4,"status"),result)
        self.assertNotIn("token",str(result))
        self.assertEqual(self.send("b",1,"status"),{"receipt":None})
    def test_status_revoked(self):
        self.c.revoke("a",authorized=True)
        with self.assertRaises(ValueError):
            self.send("a",1,"status")
    def test_revocation_quarantines_running(self):
        self.send("a",1,"heartbeat")
        task,token=self.send("a",2,"claim")["claim"]
        self.c.revoke("a",authorized=True)
        self.assertEqual(self.q.status(task),("uncertain","a"))
        self.send("b",1,"heartbeat")
        self.assertIsNone(self.send("b",2,"claim")["claim"])
        with self.assertRaises(ValueError):
            self.q.finish(task,"a",token,outcome="done",authorized=True)
        self.q.recover(task,"a",token,worker_stopped=True,allow_repeat=True,authorized=True)
        self.assertIsNone(self.q.claim("a",now=100,authorized=True))
        self.assertEqual(self.send("b",3,"claim")["claim"][0],task)
    def test_revocation_preserves_completed(self):
        self.send("a",1,"heartbeat")
        task,token=self.send("a",2,"claim")["claim"]
        self.q.finish(task,"a",token,outcome="done",authorized=True)
        self.c.revoke("a",authorized=True)
        self.assertEqual(self.q.status(task),("done","a"))
    def test_finish_receipt_identifies_task(self):
        self.send("a",1,"heartbeat")
        task,token=self.send("a",2,"claim")["claim"]
        self.send("a",3,"finish",json.dumps(dict(task=task,token=token,outcome="done")).encode())
        self.assertEqual(self.send("a",4,"status")["receipt"],dict(sequence=3,action="finish",task=task,state="done"))
