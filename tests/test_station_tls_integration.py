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
            store.enroll(Workstation("b",("cad",),1),authorized=True)
            secret=b"a"*32
            keys={"a":secret,"b":b"b"*32}
            commands=StationCommands(store,keys.get,lambda:100)
            from station_queue import StationQueue
            queue=StationQueue(store)
            queue.submit("task","cad",authorized=True)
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
                    seq.acknowledge(authorized=True,reconciled=True)
                client=StationClient(seq,secret,TLSTransport("localhost",port,cafile=cert,enabled=True,timeout=3))
                self.assertEqual(client.request("heartbeat",{}),{"ok":True})
                other=StationClient(ClientSequence(root/"other.db","b"),keys["b"],TLSTransport("localhost",port,cafile=cert,enabled=True,timeout=3))
                other.request("heartbeat",{})
                from concurrent.futures import ThreadPoolExecutor
                with ThreadPoolExecutor(max_workers=2) as pool:
                    results=list(pool.map(lambda c:c.request("claim",{})["claim"],(client,other)))
                self.assertEqual(sum(x is not None for x in results),1)
                winner=client if results[0] is not None else other
                task,token=next(x for x in results if x is not None)
                winner.request("finish",dict(task=task,token=token,outcome="done"))
                self.assertEqual(queue.status(task)[0],"done")
            finally:
                stop.set()
                thread.join(10)
            self.assertFalse(thread.is_alive())
