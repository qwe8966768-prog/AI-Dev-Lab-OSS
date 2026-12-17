"""Local adapter construction; no automatic discovery or service startup."""
from compatible_provider import AdapterConfig,CompatibleProvider
from loopback_transport import LoopbackTransport
from provider_registry import ProviderSpec

def register_local(registry,provider_id,model,port,*,capabilities=frozenset(),enabled=False,timeout=30):
    config=AdapterConfig(model,timeout,enabled)
    transport=LoopbackTransport(port)
    adapter=CompatibleProvider(config,transport)
    registry.register(ProviderSpec(provider_id,capabilities,external=False),adapter)
    if not enabled:
        registry.set_enabled(provider_id,False)
    return transport
