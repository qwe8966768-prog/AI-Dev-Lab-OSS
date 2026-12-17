"""Explicitly enabled OpenAI-compatible adapter; transport injected by caller."""
from dataclasses import dataclass
from typing import Protocol
import json
from provider import Request,Response,ProviderUnavailable,ProviderError,InvalidResponse,validate_text

@dataclass(frozen=True)
class AdapterConfig:
    model: str
    timeout: int=30
    enabled: bool=False
    def __post_init__(self):
        validate_text(self.model,"Model",256)
        if type(self.timeout) is not int or not 1<=self.timeout<=300 or type(self.enabled) is not bool:
            raise ValueError("Invalid adapter configuration")

class Transport(Protocol):
    def send(self,payload: bytes,*,timeout: int)->tuple[int,bytes]:
        ...

class CompatibleProvider:
    def __init__(self,config,transport):
        if not isinstance(config,AdapterConfig) or not callable(getattr(transport,"send",None)):
            raise ValueError("Invalid adapter")
        self._config=config
        self._transport=transport
    def complete(self,request):
        if not isinstance(request,Request):
            raise ValueError("Invalid request")
        if not self._config.enabled:
            raise ProviderUnavailable("Adapter disabled")
        payload=json.dumps(dict(model=self._config.model,messages=[dict(role=m.role,content=m.content) for m in request.messages],max_tokens=request.max_output_tokens,stream=False),ensure_ascii=False).encode("utf-8")
        try:
            status,body=self._transport.send(payload,timeout=self._config.timeout)
        except Exception:
            raise ProviderError("Transport outcome uncertain") from None
        # No retry or zero-charge assumption for HTTP failures.
        if type(status) is not int or status!=200:
            raise ProviderError("Service request failed")
        if not isinstance(body,bytes) or len(body)>2*1024*1024:
            raise InvalidResponse("Invalid response size")
        try:
            data=json.loads(body)
            choices=data["choices"]
            if not isinstance(choices,list) or len(choices)!=1:
                raise ValueError()
            choice=choices[0]
            if choice.get("finish_reason")!="stop" or choice["message"].get("tool_calls"):
                raise ValueError()
            usage=data.get("usage")
            if usage is None:
                usage={}
            if not isinstance(usage,dict):
                raise ValueError()
            return Response(choice["message"]["content"],usage.get("prompt_tokens"),usage.get("completion_tokens"))
        except (ValueError,KeyError,TypeError,AttributeError,RecursionError):
            raise InvalidResponse("Malformed service response") from None
