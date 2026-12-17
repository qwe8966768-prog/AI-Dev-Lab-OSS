"""In-memory registry of explicitly registered, trusted provider adapters."""
from dataclasses import dataclass
import re
from provider import Provider, ProviderUnavailable


def _identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", value):
        raise ValueError("Invalid identifier")


def _capabilities(values):
    if not isinstance(values, frozenset) or len(values) > 32:
        raise ValueError("Expected at most 32 immutable capability labels")
    for value in values:
        _identifier(value)


@dataclass(frozen=True)
class ProviderSpec:
    provider_id: str
    capabilities: frozenset[str] = frozenset()
    priority: int = 100
    external: bool = True

    def __post_init__(self):
        _identifier(self.provider_id)
        _capabilities(self.capabilities)
        if type(self.priority) is not int or not 0 <= self.priority <= 10000:
            raise ValueError("Invalid priority")
        if type(self.external) is not bool:
            raise ValueError("Invalid external flag")


class ProviderRegistry:
    """Single-threaded selection only; labels are not verified capabilities."""

    def __init__(self):
        self._entries: dict[str, tuple[ProviderSpec, Provider]] = {}
        self._disabled: set[str] = set()

    def register(self, spec: ProviderSpec, adapter: Provider):
        if not isinstance(spec, ProviderSpec) or not callable(getattr(adapter, "complete", None)):
            raise ValueError("Invalid provider registration")
        if spec.provider_id in self._entries:
            raise ValueError("Duplicate provider ID")
        self._entries[spec.provider_id] = (spec, adapter)

    def set_enabled(self, provider_id: str, enabled: bool):
        _identifier(provider_id)
        if type(enabled) is not bool:
            raise ValueError("Invalid enabled flag")
        if provider_id not in self._entries:
            raise ProviderUnavailable("Provider not registered")
        if enabled:
            self._disabled.discard(provider_id)
        else:
            self._disabled.add(provider_id)

    def candidates(self, required=frozenset(), *, allow_external=False):
        _capabilities(required)
        if type(allow_external) is not bool:
            raise ValueError("Invalid external opt-in")
        matches = [spec for spec, _ in self._entries.values()
                   if spec.provider_id not in self._disabled
                   and (allow_external or not spec.external)
                   and required <= spec.capabilities]
        return tuple(sorted(matches, key=lambda s: (s.priority, s.provider_id)))

    def eligible_adapters(self, required=frozenset(), *, allow_external=False):
        """Snapshot eligible adapters in deterministic priority order."""
        return tuple(self._entries[s.provider_id] for s in
                     self.candidates(required, allow_external=allow_external))

    def select(self, required=frozenset(), *, allow_external=False):
        matches = self.candidates(required, allow_external=allow_external)
        if not matches:
            raise ProviderUnavailable("No eligible provider")
        spec = matches[0]
        return self._entries[spec.provider_id]
