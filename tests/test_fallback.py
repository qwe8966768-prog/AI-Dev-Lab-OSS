import unittest
from provider import Message, Request, Response, ProviderUnavailable, ProviderError
from provider_registry import ProviderRegistry, ProviderSpec
from role_router import RoleRouter, RoleSpec
from collaboration import collaborate

class Adapter:
    def __init__(self, result):
        self.result = result
        self.calls = 0

    def complete(self, request):
        self.calls += 1
        if isinstance(self.result, Exception):
            raise self.result
        return self.result

class FallbackTests(unittest.TestCase):
    def setUp(self):
        self.registry = ProviderRegistry()
        self.first = Adapter(ProviderUnavailable("private"))
        self.second = Adapter(Response("backup"))
        self.registry.register(ProviderSpec("first", frozenset({"code"}), 0, False), self.first)
        self.registry.register(ProviderSpec("second", frozenset({"code"}), 1, False), self.second)
        self.router = RoleRouter(self.registry)
        self.request = Request((Message("user", "task"),))

    def test_default_no_fallback(self):
        with self.assertRaises(ProviderUnavailable):
            self.router.dispatch("developer", self.request)
        self.assertEqual(self.second.calls, 0)

    def test_explicit_fallback(self):
        result = self.router.dispatch("developer", self.request, max_attempts=2)
        self.assertEqual(result.provider_id, "second")
        self.assertEqual((self.first.calls, self.second.calls), (1, 1))

    def test_ambiguous_failure_not_retried(self):
        self.first.result = ProviderError("ambiguous")
        with self.assertRaises(ProviderError):
            self.router.dispatch("developer", self.request, max_attempts=3)
        self.assertEqual(self.second.calls, 0)

    def test_disabled_backup(self):
        self.registry.set_enabled("second", False)
        with self.assertRaises(ProviderUnavailable):
            self.router.dispatch("developer", self.request, max_attempts=2)
        self.assertEqual(self.second.calls, 0)

    def test_invalid_limit(self):
        for limit in (True, 0, 4):
            with self.assertRaises(ValueError):
                self.router.dispatch("developer", self.request, max_attempts=limit)
        self.assertEqual(self.first.calls, 0)

    def test_collaboration_fallback(self):
        result = collaborate(self.router, "task", max_steps=1, max_attempts=2)
        self.assertEqual(result.stages[0].provider_id, "second")

    def test_external_failure_stops(self):
        remote = Adapter(ProviderUnavailable("private"))
        self.registry.register(ProviderSpec("aaa", frozenset({"code"}), 0, True), remote)
        router = RoleRouter(self.registry, (RoleSpec("developer", "draft", frozenset({"code"}), allow_external=True),))
        with self.assertRaises(ProviderUnavailable):
            router.dispatch("developer", self.request, allow_external=True, max_attempts=3)
        self.assertEqual(self.first.calls, 0)
