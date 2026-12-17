import socket
import ssl
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from workstation_store import WorkstationStore
from station_commands import StationCommands
from station_service import serve,ServiceMetrics

class ServiceTests(unittest.TestCase):
    def test_disabled(self):
        with socket.socket() as listener:
            with self.assertRaises(ValueError):
                serve(listener,None,None,threading.Event())
    def test_loopback_only(self):
        with socket.socket() as listener:
            listener.bind(("0.0.0.0",0))
            with self.assertRaises(ValueError):
                serve(listener,None,None,threading.Event(),enabled=True)
    def test_capacity_and_stop(self):
        with tempfile.TemporaryDirectory() as tmp,socket.socket() as listener:
            store=WorkstationStore.initialize(Path(tmp)/"s.db")
            commands=StationCommands(store,lambda _:None,lambda:100)
            context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            listener.bind(("127.0.0.1",0))
            listener.listen()
            metrics=ServiceMetrics()
            stop=threading.Event()
            entered=threading.Event()
            release=threading.Event()
            def handler(*args,**kwargs):
                entered.set()
                release.wait(5)
            with patch("station_service.handle_connection",side_effect=handler) as mock:
                thread=threading.Thread(target=serve,args=(listener,context,commands,stop),kwargs=dict(workers=1,enabled=True,metrics=metrics))
                thread.start()
                try:
                    with socket.create_connection(listener.getsockname(),timeout=3):
                        self.assertTrue(entered.wait(3))
                        with socket.create_connection(listener.getsockname(),timeout=3) as second:
                            self.assertEqual(second.recv(1),b"")
                finally:
                    stop.set()
                    release.set()
                    thread.join(5)
                self.assertFalse(thread.is_alive())
                self.assertEqual(mock.call_count,1)
                self.assertEqual(metrics.snapshot(),dict(accepted=1,completed=1,failed=0,rejected=1))
    def test_wildcard_denied_even_with_lan(self):
        with socket.socket() as listener:
            listener.bind(("0.0.0.0",0))
            with self.assertRaises(ValueError):
                serve(listener,None,None,threading.Event(),enabled=True,allow_lan=True,allowed_peers=("192.168.1.2",))
