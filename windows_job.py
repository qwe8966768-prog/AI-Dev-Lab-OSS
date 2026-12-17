"""Windows Job Object primitive for trusted fixtures; not a suspended launcher."""
import os
import ctypes
from ctypes import wintypes

class WindowsJob:
    def __init__(self):
        if os.name!="nt":
            raise OSError("Windows required")
        k=ctypes.WinDLL("kernel32",use_last_error=True)
        self._k=k
        k.CreateJobObjectW.argtypes=[ctypes.c_void_p,wintypes.LPCWSTR]
        k.CreateJobObjectW.restype=wintypes.HANDLE
        k.AssignProcessToJobObject.argtypes=[wintypes.HANDLE,wintypes.HANDLE]
        k.AssignProcessToJobObject.restype=wintypes.BOOL
        k.TerminateJobObject.argtypes=[wintypes.HANDLE,wintypes.UINT]
        k.TerminateJobObject.restype=wintypes.BOOL
        k.CloseHandle.argtypes=[wintypes.HANDLE]
        k.CloseHandle.restype=wintypes.BOOL
        k.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
        k.OpenProcess.restype=wintypes.HANDLE
        self._handle=k.CreateJobObjectW(None,None)
        if not self._handle:
            raise ctypes.WinError(ctypes.get_last_error())
    def attach(self,pid):
        if not self._handle or type(pid) is not int or not 1<=pid<=0xffffffff or pid==os.getpid():
            raise ValueError("Invalid child PID or closed job")
        process=self._k.OpenProcess(0x0100|0x0001,False,pid)
        if not process:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            if not self._k.AssignProcessToJobObject(self._handle,process):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            self._k.CloseHandle(process)
    def terminate(self):
        if not self._handle:
            raise ValueError("Closed job")
        if not self._k.TerminateJobObject(self._handle,1):
            raise ctypes.WinError(ctypes.get_last_error())
    def close(self):
        if self._handle:
            if not self._k.CloseHandle(self._handle):
                raise ctypes.WinError(ctypes.get_last_error())
            self._handle=None
    def __enter__(self):
        return self
    def __exit__(self,*exc):
        try:
            self.terminate()
        finally:
            self.close()
