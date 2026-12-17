"""CLI adapter contract. No executable is launched by this module."""
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
import json
from provider import Request,Response,ProviderError,ProviderUnavailable,InvalidResponse

@dataclass(frozen=True)
class CLIConfig:
    executable: str
    workspace: str
    timeout: int=60
    enabled: bool=False
    def __post_init__(self):
        for value in (self.executable,self.workspace):
            if not isinstance(value,str) or not Path(value).is_absolute() or "\x00" in value:
                raise ValueError("Absolute paths required")
        if type(self.timeout) is not int or not 1<=self.timeout<=300 or type(self.enabled) is not bool:
            raise ValueError("Invalid CLI configuration")

class CLIRunner(Protocol):
    def run(self,config: CLIConfig,payload: bytes)->tuple[int,bytes]:
        """Trusted runner must enforce isolation, deadline and bounded output."""
        ...

class CLIProvider:
    def __init__(self,config,runner):
        if not isinstance(config,CLIConfig) or not callable(getattr(runner,"run",None)):
            raise ValueError("Invalid CLI adapter")
        self._config=config
        self._runner=runner
    def complete(self,request):
        if not isinstance(request,Request):
            raise ValueError("Invalid request")
        if not self._config.enabled:
            raise ProviderUnavailable("CLI disabled")
        payload=json.dumps({"messages":[{"role":m.role,"content":m.content} for m in request.messages],"max_output_tokens":request.max_output_tokens},ensure_ascii=False).encode("utf-8")
        try:
            status,body=self._runner.run(self._config,payload)
        except Exception:
            raise ProviderError("CLI outcome uncertain") from None
        if type(status) is not int or status!=0:
            raise ProviderError("CLI failed")
        if not isinstance(body,bytes) or len(body)>2*1024*1024:
            raise InvalidResponse("Invalid CLI output size")
        try:
            data=json.loads(body)
            if not isinstance(data,dict) or set(data)!={"text","input_tokens","output_tokens"}:
                raise ValueError()
            return Response(**data)
        except (ValueError,TypeError,RecursionError):
            raise InvalidResponse("Malformed CLI output") from None
