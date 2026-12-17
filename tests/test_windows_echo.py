import os
import sys
import tempfile
import unittest
from windows_echo import echo_fixture

@unittest.skipUnless(os.name=="nt","Windows only")
class EchoTests(unittest.TestCase):
    def test_binary_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            payload=bytes(range(256))*256
            self.assertEqual(echo_fixture(sys.executable,tmp,payload,approved=True),payload)
    def test_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                echo_fixture(sys.executable,tmp,b"x"*65537,approved=True)
    def test_approval(self):
        with self.assertRaises(ValueError):
            echo_fixture(sys.executable,os.getcwd(),b"x")
