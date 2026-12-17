"""Real loopback TLS integration; ephemeral test certificates only."""
import shutil
import socket
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from workstation import Workstation
from workstation_store import WorkstationStore
from station_commands import StationCommands
from station_client import ClientSequence,StationClient
from station_tls import TLSTransport,server_context
from station_service import serve

@unittest.skipUnless(shutil.which("openssl"),"OpenSSL executable unavailable")
class TLSIntegration(unittest.TestCase):
    def test_authenticated_tls_and_rejection(self):
        with tempfile.TemporaryDirectory() as tmp,socket.socket() as listener:
            root=Path(tmp)
            cert=root/"cert.pem"
            key=root/"key.pem"
            subprocess.run([shutil.which("openssl"),"req","-x509","-newkey","rsa:2048","-nodes","-days","1","-subj","/CN=localhost","-addext","subjectAltName=DNS:localhost","-keyout",str(key),"-out",str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=30)
            store=WorkstationStore.initialize(root/"server.db")
            store.enroll(Workstation("a",("cad",),1),authorized=True)
            secret=b"a"*32
            commands=StationCommands(store,lambda _:secret,lambda:100)
            listener.bind(("127.0.0.1",0))
            listener.listen()
            port=listener.getsockname()[1]
            stop=threading.Event()
            thread=threading.Thread(target=serve,args=(listener,server_context(cert,key),commands,stop),kwargs=dict(enabled=True,timeout=3))
            thread.start()
            try:
                seq=ClientSequence(root/"client.db","a")
                for host,ca in (("127.0.0.1",cert),("localhost",None)):
                    client=StationClient(seq,secret,TLSTransport(host,port,cafile=ca,enabled=True,timeout=3))
                    with self.assertRaises(RuntimeError):
                        client.request("heartbeat",{})
                client=StationClient(seq,secret,TLSTransport("localhost",port,cafile=cert,enabled=True,timeout=3))
                self.assertEqual(client.request("heartbeat",{}),{"ok":True})
            finally:
                stop.set()
                thread.join(10)
            self.assertFalse(thread.is_alive())
