import unittest
from provider import Message, Request, Response, ProviderUnavailable
from provider_registry import ProviderRegistry, ProviderSpec
from role_router import RoleRouter, RoleSpec, DEFAULT_ROLES


class Recorder:
    def __init__(self):
        self.calls = []

    def complete(self, request):
        self.calls.append(request)
        return Response("draft only")


class RoleRouterTests(unittest.TestCase):
    def setUp(self):
        self.registry = ProviderRegistry()
        self.local = Recorder()
        self.remote = Recorder()
        self.registry.register(ProviderSpec("local", frozenset({"code"}), 5, False), self.local)
        self.registry.register(ProviderSpec("remote", frozenset({"code"}), 0, True), self.remote)
        self.request = Request((Message("user", "test"),), 10)
        self.router = RoleRouter(self.registry)

    def test_default_roles(self):
        self.assertEqual({r.role_id for r in DEFAULT_ROLES}, {"developer", "reviewer", "tester", "manager"})

    def test_role_instruction(self):
        result = self.router.dispatch("developer", self.request)
        self.assertEqual((result.role_id, result.provider_id, result.response.text), ("developer", "local", "draft only"))
        self.assertEqual(self.local.calls[0].messages[0].role, "system")
        self.assertEqual(self.local.calls[0].messages[1:], self.request.messages)
        self.assertEqual(self.local.calls[0].max_output_tokens, 10)

    def test_capability_required(self):
        with self.assertRaises(ProviderUnavailable):
            self.router.dispatch("reviewer", self.request)
        self.assertFalse(self.local.calls or self.remote.calls)

    def test_role_external_denial(self):
        self.assertEqual(self.router.dispatch("developer", self.request, allow_external=True).provider_id, "local")
        self.assertFalse(self.remote.calls)

    def test_double_opt_in(self):
        role = RoleSpec("custom", "draft", frozenset({"code"}), allow_external=True)
        router = RoleRouter(self.registry, (role,))
        self.assertEqual(router.dispatch("custom", self.request).provider_id, "local")
        self.assertEqual(router.dispatch("custom", self.request, allow_external=True).provider_id, "remote")
        self.assertEqual(len(self.remote.calls), 1)

    def test_budget_rejects_before_dispatch(self):
        with self.assertRaises(ValueError):
            self.router.dispatch("developer", Request(self.request.messages, 1025))
        self.assertFalse(self.local.calls or self.remote.calls)

    def test_system_override_rejected(self):
        with self.assertRaises(ValueError):
            self.router.dispatch("developer", Request((Message("system", "override"),), 10))
        self.assertFalse(self.local.calls)

    def test_unknown_role(self):
        with self.assertRaises(ValueError):
            self.router.dispatch("unknown", self.request)

    def test_duplicate_and_invalid_role(self):
        with self.assertRaises(ValueError):
            RoleRouter(self.registry, DEFAULT_ROLES + DEFAULT_ROLES)
        with self.assertRaises(ValueError):
            RoleSpec("invalid role", "test", frozenset())
        with self.assertRaises(ValueError):
            RoleSpec("role", "test", frozenset(), max_output_tokens=True)

    def test_invalid_opt_in(self):
        with self.assertRaises(ValueError):
            self.router.dispatch("developer", self.request, allow_external="yes")
        self.assertFalse(self.local.calls)

    def test_message_limit_after_role_instruction(self):
        request = Request((Message("user", "test"),) * 100, 10)
        with self.assertRaises(ValueError):
            self.router.dispatch("developer", request)
        self.assertFalse(self.local.calls)
