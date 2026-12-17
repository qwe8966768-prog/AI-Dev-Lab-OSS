"""Bounded direct-child runner for explicitly trusted executables, not a sandbox."""
import os
import hashlib
import signal
import subprocess
import threading
import time
from pathlib import Path
from cli_provider import CLIConfig

class TrustedRunner:
    def __init__(self,executable,workspace,*,approved=False):
        if approved is not True:
            raise ValueError("Explicit executable approval required")
        self._exe=Path(executable).resolve(strict=True)
        self._cwd=Path(workspace).resolve(strict=True)
        if not self._exe.is_file() or not self._cwd.is_dir():
            raise ValueError("Invalid executable or workspace")
        if os.name=="nt" and self._exe.suffix.lower()!=".exe":
            raise ValueError("Native executable required")
        self._digest=self._fingerprint()
        self._cancel=threading.Event()
        self._lock=threading.Lock()

    def _fingerprint(self):
        digest=hashlib.sha256()
        with self._exe.open("rb") as f:
            for chunk in iter(lambda:f.read(1024*1024),b""):
                digest.update(chunk)
        return digest.hexdigest()

    def cancel(self):
        self._cancel.set()

    def run(self,config,payload):
        if not isinstance(config,CLIConfig) or not config.enabled:
            raise ValueError("CLI not enabled")
        if Path(config.executable).resolve(strict=True)!=self._exe or Path(config.workspace).resolve(strict=True)!=self._cwd:
            raise ValueError("Unapproved paths")
        if not isinstance(payload,bytes) or len(payload)>2*1024*1024:
            raise ValueError("Invalid payload")
        if not self._lock.acquire(blocking=False):
            raise RuntimeError("Runner occupied")
        try:
            return self._execute(config,payload)
        finally:
            self._lock.release()

    def _execute(self,config,payload):
        if self._cancel.is_set():
            raise RuntimeError("Runner cancelled")
        if self._fingerprint()!=self._digest:
            raise RuntimeError("Executable changed since approval")
        env={k:os.environ[k] for k in ("SYSTEMROOT","WINDIR") if k in os.environ and os.name=="nt"}
        deadline=time.monotonic()+config.timeout
        proc=subprocess.Popen([str(self._exe)],cwd=self._cwd,env=env,shell=False,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,start_new_session=(os.name=="posix"))
        output=bytearray()
        failed=threading.Event()
        def write():
            try:
                with proc.stdin:
                    proc.stdin.write(payload)
            except (OSError,ValueError):
                failed.set()
        def read():
            try:
                while True:
                    chunk=proc.stdout.read1(65536)
                    if not chunk:
                        return
                    if len(output)+len(chunk)>2*1024*1024:
                        failed.set()
                        return
                    output.extend(chunk)
            except (OSError,ValueError):
                failed.set()
        threads=[threading.Thread(target=f,daemon=True) for f in (write,read)]
        try:
            for t in threads:
                t.start()
            while proc.poll() is None or any(t.is_alive() for t in threads):
                if failed.is_set() or self._cancel.is_set() or time.monotonic()>=deadline:
                    raise RuntimeError("CLI interrupted or output exceeded limit")
                time.sleep(.01)
            if failed.is_set() or self._cancel.is_set():
                raise RuntimeError("CLI interrupted")
            return proc.returncode,bytes(output)
        finally:
            if os.name=="posix":
                try:
                    os.killpg(proc.pid,signal.SIGKILL)
                except ProcessLookupError:
                    pass
            elif proc.poll() is None:
                proc.kill()
            proc.wait(timeout=5)
            for t in threads:
                if t.ident is not None:
                    t.join(timeout=.1)
            # Do not block closing a pipe held by an uncontained descendant.
            if not threads[0].is_alive():
                proc.stdin.close()
            if not threads[1].is_alive():
                proc.stdout.close()
