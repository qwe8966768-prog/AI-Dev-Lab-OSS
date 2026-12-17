"""Explicit environment credential lookup; never serialize credential values."""
import os
import re

def read_credential(name):
    if not isinstance(name,str) or not re.fullmatch(r"[A-Z][A-Z0-9_]{0,127}",name):
        raise ValueError("Invalid credential variable")
    value=os.environ.get(name)
    if not value or len(value)>8192 or any(ord(c)<33 or ord(c)>126 for c in value):
        raise ValueError("Credential missing or invalid")
    return value
