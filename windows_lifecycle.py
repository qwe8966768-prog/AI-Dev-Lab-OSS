"""Shared Windows suspended-process lifecycle for trusted fixtures."""
from contextlib import contextmanager
import threading

launch_lock=threading.Lock()

@contextmanager
def attached_process(job,process,thread):
    import _winapi
    import ctypes
    from ctypes import wintypes
    try:
        job.attach_handle(process)
        k=ctypes.WinDLL("kernel32",use_last_error=True)
        k.ResumeThread.argtypes=[wintypes.HANDLE]
        k.ResumeThread.restype=wintypes.DWORD
        if k.ResumeThread(thread)!=1:
            raise RuntimeError("Unexpected suspended thread state")
        yield process
    finally:
        try:
            if _winapi.WaitForSingleObject(process,0)!=0:
                try:
                    _winapi.TerminateProcess(process,1)
                except PermissionError as exc:
                    # Job termination can be asynchronous; accept only a signaled handle.
                    if getattr(exc,"winerror",None)!=5 or _winapi.WaitForSingleObject(process,5000)!=0:
                        raise
                else:
                    if _winapi.WaitForSingleObject(process,5000)!=0:
                        raise RuntimeError("Process cleanup uncertain")
        finally:
            try:
                _winapi.CloseHandle(thread)
            finally:
                _winapi.CloseHandle(process)
