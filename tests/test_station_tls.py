import socket
import struct
import time
import unittest
from station_tls import receive,send,decode,unpack,TLSTransport,LIMIT

class FrameTests(unittest.TestCase):
    def test_roundtrip(self):
        a,b=socket.socketpair()
        with a,b:
            send(a,{"ok":True},time.monotonic()+2)
            self.assertEqual(receive(b,time.monotonic()+2),{"ok":True})
    def test_oversize(self):
        a,b=socket.socketpair()
        with a,b:
            a.sendall(struct.pack("!I",LIMIT+1))
            with self.assertRaises(ValueError):
                receive(b,time.monotonic()+2)
    def test_truncated(self):
        a,b=socket.socketpair()
        with a,b:
            a.sendall(struct.pack("!I",10)+b"x")
            a.shutdown(socket.SHUT_WR)
            with self.assertRaises(ValueError):
                receive(b,time.monotonic()+2)
    def test_validation(self):
        with self.assertRaises(ValueError):
            unpack({"extra":1},("body","mac"))
        with self.assertRaises(ValueError):
            decode("!")
        with self.assertRaises(ValueError):
            TLSTransport("localhost",443,cafile=None)
