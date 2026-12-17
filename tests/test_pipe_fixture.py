import threading
import unittest
from pipe_fixture import pipe_fixture

class PipeFixtureTests(unittest.TestCase):
    def test_roundtrip(self):
        data=bytes(range(256))*256
        self.assertEqual(pipe_fixture(data),data)
    def test_overflow(self):
        with self.assertRaises(RuntimeError):
            pipe_fixture(b"",mode="overflow",limit=1024)
    def test_timeout(self):
        with self.assertRaises(RuntimeError):
            pipe_fixture(b"",mode="wait",timeout=1)
    def test_cancel(self):
        event=threading.Event()
        timer=threading.Timer(.2,event.set)
        timer.start()
        try:
            with self.assertRaises(RuntimeError):
                pipe_fixture(b"",mode="wait",cancel=event)
        finally:
            timer.cancel()
            timer.join()
