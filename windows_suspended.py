"""Windows suspended trusted Python fixture launcher, without shell or inherited handles."""
import os
import subprocess
from pathlib import Path
from windows_job import WindowsJob
from windows_lifecycle import attached_process,launch_lock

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
        with launch_lock:
            process,thread,pid,tid=_winapi.CreateProcess(str(exe),subprocess.list2cmdline([str(exe),"-I","-S","-c",script]),None,None,False,0x4,env,str(cwd),subprocess.STARTUPINFO())
        with attached_process(job,process,thread):
            if _winapi.WaitForSingleObject(process,timeout*1000)!=0:
                raise RuntimeError("Fixture deadline exceeded")
            return _winapi.GetExitCodeProcess(process)
