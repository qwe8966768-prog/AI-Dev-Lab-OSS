"""Domain-separated response signatures bound to original request."""
import hashlib
import hmac
import json
from station_protocol import canonical

def response_mac(key,station,sequence,action,payload,response):
    if not isinstance(key,bytes) or len(key)!=32 or not isinstance(response,bytes) or len(response)>65536:
        raise ValueError("Invalid response")
    message=b"station-response-v1\x00"+canonical(station,sequence,action,payload)+b"\x00"+hashlib.sha256(response).digest()
    return hmac.new(key,message,hashlib.sha256).hexdigest()

def verify_response(key,station,sequence,action,payload,response,signature):
    if not isinstance(signature,str) or len(signature)!=64 or any(c not in "0123456789abcdef" for c in signature):
        return False
    return hmac.compare_digest(response_mac(key,station,sequence,action,payload,response),signature)

def encode_response(result):
    return json.dumps(result,separators=(",",":"),sort_keys=True,allow_nan=False).encode("utf-8")
