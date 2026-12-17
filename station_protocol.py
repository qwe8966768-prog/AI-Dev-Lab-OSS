"""Authenticated request envelopes; not encryption or a network service."""
import hashlib
import hmac
import json
import re
from provider_registry import _identifier

def canonical(station,sequence,action,payload):
    _identifier(station)
    if type(sequence) is not int or not 1<=sequence<=2**63-1:
        raise ValueError("Invalid sequence")
    if action not in ("heartbeat","claim","finish","status"):
        raise ValueError("Invalid action")
    if not isinstance(payload,bytes) or len(payload)>65536:
        raise ValueError("Invalid payload")
    return json.dumps(["station-v1",station,sequence,action,hashlib.sha256(payload).hexdigest()],separators=(",",":"),ensure_ascii=True).encode("ascii")

def sign(key,station,sequence,action,payload):
    if not isinstance(key,bytes) or len(key)!=32:
        raise ValueError("Invalid key")
    return hmac.new(key,canonical(station,sequence,action,payload),hashlib.sha256).hexdigest()

def verify(key,station,sequence,action,payload,signature):
    if not isinstance(signature,str) or not re.fullmatch("[0-9a-f]{64}",signature):
        return False
    return hmac.compare_digest(sign(key,station,sequence,action,payload),signature)
