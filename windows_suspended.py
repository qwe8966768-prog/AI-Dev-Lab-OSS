"""Windows suspended trusted Python fixture launcher, without shell or inherited handles."""
import os
import subprocess
from pathlib import Path
from windows_job import WindowsJob

def run_fixture(executable,workspace,*,approved=False,timeout=5,descendant=False):
    if os.name!="nt":
        raise OSError("Windows required")
    if approved is not True or type(timeout) is not int or not 1<=timeout<=30:
        raise ValueError("Explicit approval and bounded timeout required")
    if type(descendant) is not bool:
        raise ValueError("Invalid fixture mode")
    import _winapi
    exe=Path(executable).resolve(strict=True)
    cwd=Path(workspace).resolve(strict=True)
    if not exe.is_file() or exe.suffix.lower()!=".exe" or not cwd.is_dir():
        raise ValueError("Invalid fixture paths")
    env={k:os.environ[k] for k in ("SYSTEMROOT","WINDIR") if k in os.environ}
    script="pass"
    if descendant:
        script=("import subprocess,sys,time,pathlib; "
                "p=subprocess.Popen([sys.executable,'-I','-S','-c','import time; time.sleep(60)']); "
                "pathlib.Path('fixture-child.pid').write_text(str(p.pid)); "
                "time.sleep(60)")
        if (cwd/"fixture-child.pid").exists():
            raise ValueError("Fixture marker already exists")
    with WindowsJob() as job:
        process,thread,pid,tid=_winapi.CreateProcess(str(exe),subprocess.list2cmdline([str(exe),"-I","-S","-c",script]),None,None,False,0x4,env,str(cwd),subprocess.STARTUPINFO())
        try:
            job.attach_handle(process)
            # Python exposes no public ResumeThread wrapper.
            import ctypes
            from ctypes import wintypes
            k=ctypes.WinDLL("kernel32",use_last_error=True)
            k.ResumeThread.argtypes=[wintypes.HANDLE]
            k.ResumeThread.restype=wintypes.DWORD
            if k.ResumeThread(thread)!=1:
                raise RuntimeError("Unexpected suspended thread state")
            if _winapi.WaitForSingleObject(process,timeout*1000)!=0:
                raise RuntimeError("Fixture deadline exceeded")
            return _winapi.GetExitCodeProcess(process)
        finally:
            try:
                if _winapi.WaitForSingleObject(process,0)!=0:
                    _winapi.TerminateProcess(process,1)
                    _winapi.WaitForSingleObject(process,5000)
            finally:
                _winapi.CloseHandle(thread)
                _winapi.CloseHandle(process)
