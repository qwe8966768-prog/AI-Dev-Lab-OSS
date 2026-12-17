"""Provider-neutral AI request/response contract. No network or execution."""
from dataclasses import dataclass
from typing import Protocol
from collections import deque
from output_budget import OutputBudget


class ProviderError(RuntimeError):
    """Base provider failure."""


class ProviderUnavailable(ProviderError):
    """Provider cannot accept the request."""


class InvalidResponse(ProviderError):
    """Provider returned data outside the contract."""


def validate_text(value, name, limit):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(name + " must be nonempty text")
    if len(value.encode("utf-8")) > limit:
        raise ValueError(name + " exceeds size limit")


@dataclass(frozen=True)
class Message:
    role: str
    content: str

    def __post_init__(self):
        if self.role not in ("system", "user", "assistant"):
            raise ValueError("Unsupported message role")
        validate_text(self.content, "Message", 100000)


@dataclass(frozen=True)
class Request:
    messages: tuple[Message, ...]
    max_output_tokens: int = 1024

    def __post_init__(self):
        if not isinstance(self.messages, tuple) or not 1 <= len(self.messages) <= 100:
            raise ValueError("Expected 1 to 100 immutable messages")
        if any(not isinstance(m, Message) for m in self.messages):
            raise ValueError("Invalid message")
        if sum(len(m.content.encode("utf-8")) for m in self.messages) > 200000:
            raise ValueError("Request exceeds size limit")
        if type(self.max_output_tokens) is not int or not 1 <= self.max_output_tokens <= 32768:
            raise ValueError("Invalid output token budget")


@dataclass(frozen=True)
class Response:
    text: str
    input_tokens: int | None = None
    output_tokens: int | None = None

    def __post_init__(self):
        validate_text(self.text, "Response", 200000)
        for count in (self.input_tokens, self.output_tokens):
            if count is not None and (type(count) is not int or count < 0):
                raise ValueError("Invalid token usage")


class Provider(Protocol):
    def complete(self, request: Request) -> Response:
        ...


def complete(provider: Provider, request: Request, *, budget=None, provider_budget=None) -> Response:
    if not isinstance(request, Request):
        raise ValueError("Invalid request")
    budgets = tuple(x for x in (budget, provider_budget) if x is not None)
    if any(not isinstance(x, OutputBudget) for x in budgets) or len({id(x) for x in budgets}) != len(budgets):
        raise ValueError("Invalid or duplicate budget")
    from durable_budget import DurableBudget
    if len(budgets)>1 and any(isinstance(x, DurableBudget) for x in budgets):
        raise ValueError('Combined durable budgets are not supported')
    if not budgets:
        return _complete(provider, request)
    reservations = []
    try:
        for ledger in budgets:
            reservations.append((ledger, ledger.reserve(request.max_output_tokens)))
    except BaseException:
        for ledger, key in reservations:
            ledger.settle(key, 0)
        raise
    def settle(n=None):
        for ledger, key in reservations:
            ledger.settle(key, n)
    try:
        result = _complete(provider, request, usage_callback=settle)
    except _SettledOverage:
        raise InvalidResponse("Reported output exceeds requested budget") from None
    except ProviderUnavailable:
        settle(0)
        raise
    except BaseException:
        settle()
        raise
    settle(result.output_tokens)
    return result


class _SettledOverage(Exception):
    pass


def _complete(provider: Provider, request: Request, *, usage_callback=None) -> Response:
    if not isinstance(request, Request):
        raise ValueError("Invalid request")
    try:
        result = provider.complete(request)
    except ProviderUnavailable:
        failure = ProviderUnavailable("Provider unavailable")
    except InvalidResponse:
        failure = InvalidResponse("Invalid provider response")
    except Exception:
        failure = ProviderError("Provider failed")
    else:
        failure = None
    if failure is not None:
        raise failure
    if not isinstance(result, Response):
        raise InvalidResponse("Expected a Response")
    if result.output_tokens is not None and result.output_tokens > request.max_output_tokens:
        if usage_callback is not None:
            usage_callback(result.output_tokens)
            raise _SettledOverage()
        raise InvalidResponse("Reported output exceeds requested budget")
    return result


class ScriptedProvider:
    """Offline, single-threaded deterministic fixture; not a real AI."""

    def __init__(self, responses):
        self._responses = deque(responses)
        if any(not isinstance(r, Response) for r in self._responses):
            raise ValueError("Invalid scripted response")

    def complete(self, request: Request) -> Response:
        if not self._responses:
            raise ProviderUnavailable("Script exhausted")
        return self._responses.popleft()
