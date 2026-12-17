import os
import sys
import tempfile
import unittest
from pathlib import Path
from windows_suspended import run_fixture

@unittest.skipUnless(os.name=="nt","Windows only")
class DescendantTests(unittest.TestCase):
    def test_timeout_cleans_child(self):
        import _winapi
        import ctypes
        from ctypes import wintypes
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(RuntimeError,"deadline"):
                run_fixture(sys.executable,tmp,approved=True,timeout=5,descendant=True)
            marker=Path(tmp)/"fixture-child.pid"
            self.assertTrue(marker.is_file(),"Child creation must be demonstrated")
            pid=int(marker.read_text())
            k=ctypes.WinDLL("kernel32",use_last_error=True)
            k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
            k.OpenProcess.restype=wintypes.HANDLE
            handle=k.OpenProcess(0x00100000,False,pid)
            if not handle:
                self.assertEqual(ctypes.get_last_error(),87)
            else:
                try:
                    self.assertEqual(_winapi.WaitForSingleObject(handle,5000),0)
                finally:
                    _winapi.CloseHandle(handle)
