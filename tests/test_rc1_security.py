import unittest
from provider import Message, Request, Response, ProviderError, ProviderUnavailable, InvalidResponse, complete
from provider_registry import ProviderRegistry, ProviderSpec
from role_router import RoleRouter, RoleSpec

class Adapter:
    def __init__(self, result):
        self.result = result
        self.calls = 0

    def complete(self, request):
        self.calls += 1
        if isinstance(self.result, Exception):
            raise self.result
        return self.result

class RC1SecurityTests(unittest.TestCase):
    def test_adapter_errors_sanitized(self):
        request = Request((Message("user", "task"),))
        for kind in (ProviderError, ProviderUnavailable, InvalidResponse):
            with self.assertRaises(kind) as caught:
                complete(Adapter(kind("PRIVATE_SECRET")), request)
            self.assertNotIn("PRIVATE_SECRET", str(caught.exception))
            self.assertIsNone(caught.exception.__context__)

    def test_no_external_fallback(self):
        registry = ProviderRegistry()
        local = Adapter(ProviderUnavailable("private"))
        remote = Adapter(Response("remote"))
        registry.register(ProviderSpec("local", frozenset({"code"}), 0, False), local)
        registry.register(ProviderSpec("remote", frozenset({"code"}), 1, True), remote)
        router = RoleRouter(registry, (RoleSpec("developer", "draft", frozenset({"code"}), allow_external=True),))
        with self.assertRaises(ProviderUnavailable):
            router.dispatch("developer", Request((Message("user", "task"),)), allow_external=True, max_attempts=2)
        self.assertEqual(remote.calls, 0)
