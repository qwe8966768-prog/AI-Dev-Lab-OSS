"""Loopback-only HTTP transport. No redirects, proxies, or credentials."""
import http.client

class LoopbackTransport:
    def __init__(self,port,*,host="127.0.0.1"):
        if host not in ("127.0.0.1","::1") or type(port) is not int or not 1<=port<=65535:
            raise ValueError("Expected literal loopback endpoint")
        self._host=host
        self._port=port

    def _exchange(self,method,path,payload,timeout):
        if type(timeout) is not int or not 1<=timeout<=300:
            raise ValueError("Invalid timeout")
        conn=http.client.HTTPConnection(self._host,self._port,timeout=timeout)
        try:
            conn.request(method,path,body=payload,headers={"Content-Type":"application/json","Accept":"application/json","Accept-Encoding":"identity","Connection":"close"})
            response=conn.getresponse()
            if response.getheader("Content-Encoding","identity").lower()!="identity":
                raise ValueError("Unsupported content encoding")
            body=response.read(2*1024*1024+1)
            if len(body)>2*1024*1024:
                raise ValueError("Response exceeds limit")
            return response.status,body
        finally:
            conn.close()

    def send(self,payload,*,timeout):
        if not isinstance(payload,bytes) or len(payload)>2*1024*1024:
            raise ValueError("Invalid payload")
        return self._exchange("POST","/v1/chat/completions",payload,timeout)

    def probe(self,*,timeout=5):
        """Reachability only; does not prove model readiness."""
        try:
            status,_=self._exchange("GET","/v1/models",None,timeout)
            return status==200
        except (OSError,http.client.HTTPException,ValueError):
            return False
