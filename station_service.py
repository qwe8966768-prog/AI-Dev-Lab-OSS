"""Explicitly enabled bounded loopback coordinator service."""
import socket
import ipaddress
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

def serve(listener,context,commands,stop,*,workers=4,timeout=10,enabled=False,metrics=None,allow_lan=False,allowed_peers=()):
    if enabled is not True or type(workers) is not int or not 1<=workers<=32 or type(timeout) is not int or not 1<=timeout<=60:
        raise ValueError("Invalid or disabled service")
    if listener.family not in (socket.AF_INET,socket.AF_INET6):
        raise ValueError("IP listener required")
    address=ipaddress.ip_address(listener.getsockname()[0])
    private=tuple(ipaddress.ip_network(x) for x in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"))
    peers=frozenset(ipaddress.ip_address(x) for x in allowed_peers)
    if not address.is_loopback:
        if allow_lan is not True or not any(address in net for net in private) or not peers or any(not any(p in net for net in private) for p in peers):
            raise ValueError("Explicit private LAN binding and peer allowlist required")
    elif allow_lan or peers:
        raise ValueError("LAN options require private binding")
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
                conn,peer=listener.accept()
            except socket.timeout:
                continue
            if stop.is_set() or (peers and ipaddress.ip_address(peer[0]) not in peers) or not slots.acquire(blocking=False):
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
