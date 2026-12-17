"""Windows Job Object primitive for trusted fixtures; not a suspended launcher."""
import os
import ctypes
from ctypes import wintypes

class _BasicLimits(ctypes.Structure):
    _fields_=[("PerProcessUserTimeLimit",ctypes.c_int64),("PerJobUserTimeLimit",ctypes.c_int64),("LimitFlags",wintypes.DWORD),("MinimumWorkingSetSize",ctypes.c_size_t),("MaximumWorkingSetSize",ctypes.c_size_t),("ActiveProcessLimit",wintypes.DWORD),("Affinity",ctypes.c_size_t),("PriorityClass",wintypes.DWORD),("SchedulingClass",wintypes.DWORD)]

class _IOCounters(ctypes.Structure):
    _fields_=[(name,ctypes.c_uint64) for name in ("ReadOperationCount","WriteOperationCount","OtherOperationCount","ReadTransferCount","WriteTransferCount","OtherTransferCount")]

class _ExtendedLimits(ctypes.Structure):
    _fields_=[("BasicLimitInformation",_BasicLimits),("IoInfo",_IOCounters),("ProcessMemoryLimit",ctypes.c_size_t),("JobMemoryLimit",ctypes.c_size_t),("PeakProcessMemoryUsed",ctypes.c_size_t),("PeakJobMemoryUsed",ctypes.c_size_t)]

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
        k.SetInformationJobObject.argtypes=[wintypes.HANDLE,ctypes.c_int,ctypes.c_void_p,wintypes.DWORD]
        k.SetInformationJobObject.restype=wintypes.BOOL
        self._handle=k.CreateJobObjectW(None,None)
        if not self._handle:
            raise ctypes.WinError(ctypes.get_last_error())
        limits=_ExtendedLimits()
        limits.BasicLimitInformation.LimitFlags=0x2000
        if not k.SetInformationJobObject(self._handle,9,ctypes.byref(limits),ctypes.sizeof(limits)):
            error=ctypes.get_last_error()
            self.close()
            raise ctypes.WinError(error)
    def attach_handle(self,process):
        if not self._handle or not process:
            raise ValueError("Invalid process handle")
        if not self._k.AssignProcessToJobObject(self._handle,process):
            raise ctypes.WinError(ctypes.get_last_error())
    def attach(self,pid):
        if not self._handle or type(pid) is not int or not 1<=pid<=0xffffffff or pid==os.getpid():
            raise ValueError("Invalid child PID or closed job")
        process=self._k.OpenProcess(0x0100|0x0001,False,pid)
        if not process:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            self.attach_handle(process)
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
