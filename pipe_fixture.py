"""Fixed trusted Python pipe fixtures; no external AI or arbitrary command."""
import subprocess
import sys
import threading
from bounded_exchange import exchange

def pipe_fixture(payload,*,mode="echo",timeout=10,limit=65536,cancel=None):
    scripts={
        "echo":"import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())",
        "overflow":"import sys; sys.stdin.buffer.read(); sys.stdout.buffer.write(b'x'*2097153)",
        "wait":"import sys,time; sys.stdin.buffer.read(); time.sleep(60)",
    }
    if mode not in scripts or not isinstance(payload,bytes) or type(limit) is not int or not 1<=limit<=2097152 or len(payload)>limit or type(timeout) is not int or not 1<=timeout<=300:
        raise ValueError("Invalid fixture configuration")
    if cancel is not None and not isinstance(cancel,threading.Event):
        raise ValueError("Invalid cancellation")
    if cancel is not None and cancel.is_set():
        raise RuntimeError("Fixture cancelled")
    p=subprocess.Popen([sys.executable,"-I","-S","-c",scripts[mode]],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,shell=False)
    def terminate():
        if p.poll() is None:
            p.kill()
        p.wait(timeout=5)
    try:
        result=exchange(p.stdin,p.stdout,payload,alive=lambda:p.poll() is None,terminate=terminate,timeout=timeout,limit=limit,cancel=cancel)
        if p.returncode!=0:
            raise RuntimeError("Fixture failed")
        return result
    finally:
        terminate()
