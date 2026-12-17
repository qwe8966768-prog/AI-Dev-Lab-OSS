"""Windows fixed echo fixture with explicit inherited standard handles."""
import os
import subprocess
import tempfile
from pathlib import Path
from windows_job import WindowsJob
from windows_lifecycle import attached_process,launch_lock

def echo_fixture(executable,workspace,payload,*,approved=False,timeout=10):
    if os.name!="nt":
        raise OSError("Windows required")
    if approved is not True or not isinstance(payload,bytes) or len(payload)>65536 or type(timeout) is not int or not 1<=timeout<=30:
        raise ValueError("Invalid fixture configuration")
    import _winapi
    import msvcrt
    exe=Path(executable).resolve(strict=True)
    cwd=Path(workspace).resolve(strict=True)
    if not exe.is_file() or exe.suffix.lower()!=".exe" or not cwd.is_dir():
        raise ValueError("Invalid paths")
    env={k:os.environ[k] for k in ("SYSTEMROOT","WINDIR") if k in os.environ}
    with tempfile.TemporaryFile() as inp,tempfile.TemporaryFile() as out,tempfile.TemporaryFile() as err,WindowsJob() as job:
        inp.write(payload)
        inp.seek(0)
        handles=[msvcrt.get_osfhandle(f.fileno()) for f in (inp,out,err)]
        si=subprocess.STARTUPINFO()
        si.dwFlags|=subprocess.STARTF_USESTDHANDLES
        si.hStdInput,si.hStdOutput,si.hStdError=handles
        si.lpAttributeList={"handle_list":handles}
        args=[str(exe),"-I","-S","-c","import sys; sys.stdout.buffer.write(sys.stdin.buffer.read(65537))"]
        with launch_lock:
            try:
                for h in handles:
                    os.set_handle_inheritable(h,True)
                p,t,_,_=_winapi.CreateProcess(str(exe),subprocess.list2cmdline(args),None,None,True,0x4|0x80000,env,str(cwd),si)
            finally:
                for h in handles:
                    os.set_handle_inheritable(h,False)
        with attached_process(job,p,t):
            if _winapi.WaitForSingleObject(p,timeout*1000)!=0:
                raise RuntimeError("Fixture deadline exceeded")
            if _winapi.GetExitCodeProcess(p)!=0:
                raise RuntimeError("Fixture failed")
            out.seek(0)
            result=out.read(65537)
            if len(result)>65536:
                raise RuntimeError("Fixture output exceeded limit")
            return result
