"""Bounded framed TLS client and single-connection coordinator handler."""
import base64
import json
import socket
import ssl
import struct
import time
from station_commands import StationCommands,unique

LIMIT=100000

def read_exact(sock,n,deadline):
    data=bytearray()
    while len(data)<n:
        remaining=deadline-time.monotonic()
        if remaining<=0:
            raise TimeoutError("Frame deadline")
        sock.settimeout(remaining)
        chunk=sock.recv(n-len(data))
        if not chunk:
            raise ValueError("Truncated frame")
        data.extend(chunk)
    return bytes(data)

def receive(sock,deadline):
    n=struct.unpack("!I",read_exact(sock,4,deadline))[0]
    if not 1<=n<=LIMIT:
        raise ValueError("Frame size")
    return json.loads(read_exact(sock,n,deadline).decode("utf-8"),object_pairs_hook=unique)

def send(sock,data,deadline):
    body=json.dumps(data,separators=(",",":"),allow_nan=False).encode("utf-8")
    if not 1<=len(body)<=LIMIT:
        raise ValueError("Frame size")
    remaining=deadline-time.monotonic()
    if remaining<=0:
        raise TimeoutError("Frame deadline")
    sock.settimeout(remaining)
    sock.sendall(struct.pack("!I",len(body))+body)

def unpack(data,fields):
    if not isinstance(data,dict) or set(data)!=set(fields):
        raise ValueError("Invalid envelope")
    return data

def encode(data):
    return base64.b64encode(data).decode("ascii")

def decode(data):
    if not isinstance(data,str):
        raise ValueError("Invalid payload")
    result=base64.b64decode(data,validate=True)
    if len(result)>65536:
        raise ValueError("Payload size")
    return result

class TLSTransport:
    def __init__(self,host,port,*,cafile,timeout=10,enabled=False):
        if not isinstance(host,str) or not host or type(port) is not int or not 1<=port<=65535 or type(timeout) is not int or not 1<=timeout<=60 or enabled is not True:
            raise ValueError("Invalid or disabled transport")
        self._host,self._port,self._timeout=host,port,timeout
        self._context=ssl.create_default_context(cafile=cafile)
        self._context.minimum_version=ssl.TLSVersion.TLSv1_2
    def __call__(self,station,sequence,action,payload,signature):
        with socket.create_connection((self._host,self._port),timeout=self._timeout) as raw:
            with self._context.wrap_socket(raw,server_hostname=self._host) as sock:
                deadline=time.monotonic()+self._timeout
                send(sock,dict(station=station,sequence=sequence,action=action,payload=encode(payload),signature=signature),deadline)
                result=unpack(receive(sock,deadline),("body","mac"))
                return decode(result["body"]),result["mac"]

def server_context(certfile,keyfile):
    context=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version=ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(certfile,keyfile)
    return context

def handle_connection(raw,context,commands,*,timeout=10):
    if not isinstance(commands,StationCommands) or not isinstance(context,ssl.SSLContext) or context.protocol!=ssl.PROTOCOL_TLS_SERVER or type(timeout) is not int or not 1<=timeout<=60:
        raise ValueError("Invalid handler")
    with raw:
        raw.settimeout(timeout)
        with context.wrap_socket(raw,server_side=True) as sock:
            deadline=time.monotonic()+timeout
            req=unpack(receive(sock,deadline),("station","sequence","action","payload","signature"))
            body,mac=commands.execute_signed(req["station"],req["sequence"],req["action"],decode(req["payload"]),req["signature"])
            send(sock,dict(body=encode(body),mac=mac),deadline)
