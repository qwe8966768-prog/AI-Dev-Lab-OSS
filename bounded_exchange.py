"""Bounded binary pipe exchange for trusted subprocess fixtures."""
import threading
import time

def exchange(stdin,stdout,payload,*,alive,terminate,timeout=10,limit=65536,cancel=None):
    if type(limit) is not int or not 1<=limit<=2097152 or not isinstance(payload,bytes) or len(payload)>limit or type(timeout) is not int or not 1<=timeout<=300:
        raise ValueError("Invalid exchange limits")
    if cancel is not None and not isinstance(cancel,threading.Event):
        raise ValueError("Invalid cancellation")
    output=bytearray()
    failed=threading.Event()
    def write():
        try:
            with stdin:
                if stdin.write(payload)!=len(payload):
                    raise RuntimeError("Short pipe write")
                stdin.flush()
        except Exception:
            failed.set()
    def read():
        try:
            with stdout:
                while True:
                    chunk=stdout.read(4096)
                    if not chunk:
                        return
                    if len(output)+len(chunk)>limit:
                        failed.set()
                        return
                    output.extend(chunk)
        except Exception:
            failed.set()
    threads=[threading.Thread(target=f,daemon=True) for f in (write,read)]
    deadline=time.monotonic()+timeout
    try:
        if cancel is not None and cancel.is_set():
            raise RuntimeError("Exchange cancelled")
        for t in threads:
            t.start()
        while True:
            if failed.is_set() or (cancel is not None and cancel.is_set()) or time.monotonic()>=deadline:
                raise RuntimeError("Exchange failed, cancelled or timed out")
            if not alive() and not any(t.is_alive() for t in threads):
                if failed.is_set() or (cancel is not None and cancel.is_set()) or time.monotonic()>=deadline:
                    raise RuntimeError("Exchange failed, cancelled or timed out")
                return bytes(output)
            time.sleep(.01)
    finally:
        try:
            terminate()
        finally:
            for t in threads:
                if t.ident is not None:
                    t.join(timeout=1)
            if any(t.is_alive() for t in threads):
                raise RuntimeError("Pipe cleanup uncertain")
            stdin.close()
            stdout.close()
