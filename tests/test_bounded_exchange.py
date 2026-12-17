import io
import threading
import unittest
from unittest.mock import Mock
from bounded_exchange import exchange

class ExchangeTests(unittest.TestCase):
    def test_binary(self):
        stop=Mock()
        self.assertEqual(exchange(io.BytesIO(),io.BytesIO(b"abc"),b"xyz",alive=lambda:False,terminate=stop),b"abc")
        stop.assert_called_once()
    def test_overflow(self):
        stop=Mock()
        with self.assertRaises(RuntimeError):
            exchange(io.BytesIO(),io.BytesIO(b"abcd"),b"",alive=lambda:False,terminate=stop,limit=3)
        stop.assert_called_once()
    def test_cancel(self):
        event=threading.Event()
        event.set()
        stop=Mock()
        with self.assertRaises(RuntimeError):
            exchange(io.BytesIO(),io.BytesIO(),b"",alive=lambda:False,terminate=stop,cancel=event)
        stop.assert_called_once()
    def test_timeout(self):
        stop=Mock()
        with self.assertRaises(RuntimeError):
            exchange(io.BytesIO(),io.BytesIO(),b"",alive=lambda:True,terminate=stop,timeout=1)
        stop.assert_called_once()

    def test_short_write(self):
        class Short(io.BytesIO):
            def write(self,data):
                return super().write(data[:1])
        stop=Mock()
        with self.assertRaises(RuntimeError):
            exchange(Short(),io.BytesIO(b"ok"),b"abc",alive=lambda:False,terminate=stop)
        stop.assert_called_once()
    def test_failure_after_initial_check(self):
        failed_read=threading.Event()
        release=threading.Event()
        class Broken(io.BytesIO):
            def read(self,n):
                release.wait(2)
                failed_read.set()
                raise OSError("fixture failure")
        def alive():
            release.set()
            failed_read.wait(2)
            return False
        with self.assertRaises(RuntimeError):
            exchange(io.BytesIO(),Broken(),b"",alive=alive,terminate=Mock())
