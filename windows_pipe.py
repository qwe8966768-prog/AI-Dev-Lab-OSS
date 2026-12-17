"""Windows suspended pipe fixture, fixed trusted Python commands only."""
import os
import sys
import subprocess
import threading
from contextlib import ExitStack
from windows_job import WindowsJob
from windows_lifecycle import attached_process,launch_lock
from bounded_exchange import exchange

def suspended_pipe(payload,*,mode="echo",timeout=10,limit=65536,cancel=None):
    if os.name!="nt":
        raise OSError("Windows required")
    scripts={"echo":"import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())",
             "overflow":"import sys; sys.stdin.buffer.read(); sys.stdout.buffer.write(b'x'*2097153)",
             "wait":"import sys,time; sys.stdin.buffer.read(); time.sleep(60)"}
    if mode not in scripts or type(limit) is not int or not 1<=limit<=2097152 or not isinstance(payload,bytes) or len(payload)>limit or type(timeout) is not int or not 1<=timeout<=30:
        raise ValueError("Invalid fixture configuration")
    if cancel is not None and not isinstance(cancel,threading.Event):
        raise ValueError("Invalid cancellation")
    if cancel is not None and cancel.is_set():
        raise RuntimeError("Fixture cancelled")
    import _winapi
    import msvcrt
    with ExitStack() as stack:
        def pipe():
            r,w=os.pipe()
            rf=stack.enter_context(os.fdopen(r,"rb"))
            wf=stack.enter_context(os.fdopen(w,"wb"))
            return rf,wf
        child_in,parent_in=pipe()
        parent_out,child_out=pipe()
        err=stack.enter_context(open(os.devnull,"wb"))
        job=stack.enter_context(WindowsJob())
        handles=[msvcrt.get_osfhandle(f.fileno()) for f in (child_in,child_out,err)]
        si=subprocess.STARTUPINFO()
        si.dwFlags|=subprocess.STARTF_USESTDHANDLES
        si.hStdInput,si.hStdOutput,si.hStdError=handles
        si.lpAttributeList={"handle_list":handles}
        args=[sys.executable,"-I","-S","-c",scripts[mode]]
        env={k:os.environ[k] for k in ("SYSTEMROOT","WINDIR") if k in os.environ}
        with launch_lock:
            try:
                for h in handles:
                    os.set_handle_inheritable(h,True)
                p,t,_,_=_winapi.CreateProcess(sys.executable,subprocess.list2cmdline(args),None,None,True,0x4|0x80000,env,None,si)
            finally:
                for h in handles:
                    os.set_handle_inheritable(h,False)
        with attached_process(job,p,t):
            child_in.close()
            child_out.close()
            def alive():
                return _winapi.WaitForSingleObject(p,0)!=0
            result=exchange(parent_in,parent_out,payload,alive=alive,terminate=job.terminate,timeout=timeout,limit=limit,cancel=cancel)
            if _winapi.GetExitCodeProcess(p)!=0:
                raise RuntimeError("Fixture failed")
            return result
