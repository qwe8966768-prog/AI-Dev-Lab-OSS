import os
import threading
import unittest
from windows_pipe import suspended_pipe

@unittest.skipUnless(os.name=="nt","Windows only")
class SuspendedPipeTests(unittest.TestCase):
    def test_roundtrip(self):
        data=bytes(range(256))*256
        self.assertEqual(suspended_pipe(data),data)
    def test_overflow(self):
        with self.assertRaises(RuntimeError):
            suspended_pipe(b"",mode="overflow",limit=1024)
    def test_timeout(self):
        with self.assertRaises(RuntimeError):
            suspended_pipe(b"",mode="wait",timeout=1)
    def test_cancel(self):
        event=threading.Event()
        timer=threading.Timer(.2,event.set)
        timer.start()
        try:
            with self.assertRaises(RuntimeError):
                suspended_pipe(b"",mode="wait",cancel=event)
        finally:
            timer.cancel()
            timer.join()
