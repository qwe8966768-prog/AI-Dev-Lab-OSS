"""Explicitly enabled bounded loopback coordinator service."""
import socket
import ssl
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore,Lock
from station_tls import handle_connection
from station_commands import StationCommands

class ServiceMetrics:
    def __init__(self):
        self._lock=Lock()
        self._counts={k:0 for k in ("accepted","completed","failed","rejected")}
    def record(self,event):
        with self._lock:
            self._counts[event]+=1
    def snapshot(self):
        with self._lock:
            return dict(self._counts)

def serve(listener,context,commands,stop,*,workers=4,timeout=10,enabled=False,metrics=None):
    if enabled is not True or type(workers) is not int or not 1<=workers<=32 or type(timeout) is not int or not 1<=timeout<=60:
        raise ValueError("Invalid or disabled service")
    if listener.family not in (socket.AF_INET,socket.AF_INET6) or listener.getsockname()[0] not in ("127.0.0.1","::1"):
        raise ValueError("Loopback listener required")
    if not isinstance(context,ssl.SSLContext) or context.protocol!=ssl.PROTOCOL_TLS_SERVER or not isinstance(commands,StationCommands):
        raise ValueError("Invalid service")
    if metrics is not None and not isinstance(metrics,ServiceMetrics):
        raise ValueError("Invalid metrics")
    metrics=metrics if metrics is not None else ServiceMetrics()
    slots=BoundedSemaphore(workers)
    def process(conn):
        try:
            handle_connection(conn,context,commands,timeout=timeout)
        except Exception:
            metrics.record("failed")
        else:
            metrics.record("completed")
        finally:
            conn.close()
            slots.release()
    listener.settimeout(0.2)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        while not stop.is_set():
            try:
                conn,_=listener.accept()
            except socket.timeout:
                continue
            if stop.is_set() or not slots.acquire(blocking=False):
                metrics.record("rejected")
                conn.close()
                continue
            try:
                metrics.record("accepted")
                pool.submit(process,conn)
            except BaseException:
                conn.close()
                slots.release()
                raise
