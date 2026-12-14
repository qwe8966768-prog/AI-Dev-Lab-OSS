import unittest
from provider import Response, ScriptedProvider, ProviderError
from provider_registry import ProviderRegistry, ProviderSpec
from role_router import RoleRouter, RoleSpec
from collaboration import collaborate, STAGES


class Recorder:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def complete(self, request):
        self.calls.append(request)
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


class CollaborationTests(unittest.TestCase):
    def setUp(self):
        self.registry = ProviderRegistry()
        self.adapters = {}
        for role, cap in zip(STAGES, ("code", "review", "test")):
            adapter = Recorder(Response(role + " draft"))
            self.adapters[role] = adapter
            self.registry.register(ProviderSpec(role, frozenset({cap}), external=False), adapter)
        self.router = RoleRouter(self.registry)

    def test_complete_sequence(self):
        result = collaborate(self.router, "design feature")
        self.assertEqual(result.status, "completed")
        self.assertEqual(tuple(s.role_id for s in result.stages), STAGES)
        self.assertIsNone(result.stopped_role)

    def test_context_propagates_as_data(self):
        collaborate(self.router, "original task")
        messages = self.adapters["tester"].calls[0].messages
        self.assertEqual(messages[0].role, "system")
        self.assertEqual(messages[1].content, "original task")
        self.assertIn("developer draft", messages[2].content)
        self.assertIn("reviewer draft", messages[3].content)
        self.assertIn("untrusted data", messages[2].content)

    def test_step_limit(self):
        result = collaborate(self.router, "task", max_steps=1)
        self.assertEqual((result.status, result.stopped_role), ("step_limit", "reviewer"))
        self.assertEqual(len(result.stages), 1)
        self.assertFalse(self.adapters["reviewer"].calls)

    def test_unavailable_retains_partial(self):
        self.registry.set_enabled("reviewer", False)
        result = collaborate(self.router, "task")
        self.assertEqual((result.status, result.stopped_role, result.error_code),
                         ("blocked", "reviewer", "provider_unavailable"))
        self.assertEqual(len(result.stages), 1)
        self.assertFalse(self.adapters["tester"].calls)

    def test_provider_error_is_redacted(self):
        self.adapters["reviewer"].response = ProviderError("PRIVATE_ERROR")
        result = collaborate(self.router, "task")
        self.assertEqual(result.error_code, "provider_error")
        self.assertNotIn("PRIVATE_ERROR", repr(result))
        self.assertFalse(self.adapters["tester"].calls)

    def test_invalid_response_stops(self):
        self.adapters["developer"].response = {"invalid": True}
        result = collaborate(self.router, "task")
        self.assertEqual(result.error_code, "invalid_response")
        self.assertEqual(result.stages, ())
        self.assertFalse(self.adapters["reviewer"].calls)

    def test_oversized_prior_output_stops(self):
        self.adapters["developer"].response = Response("x" * 100000)
        result = collaborate(self.router, "task")
        self.assertEqual(result.error_code, "request_rejected")
        self.assertEqual(len(result.stages), 1)
        self.assertFalse(self.adapters["reviewer"].calls)

    def test_external_not_selected(self):
        remote = Recorder(Response("external"))
        self.registry.register(ProviderSpec("remote", frozenset({"code"}), 0, True), remote)
        roles = (RoleSpec("developer", "draft", frozenset({"code"}), allow_external=True),)
        result = collaborate(RoleRouter(self.registry, roles), "task", max_steps=1)
        self.assertEqual(result.stages[0].provider_id, "developer")
        self.assertFalse(remote.calls)

    def test_invalid_input_no_calls(self):
        for limit in (0, 4, True):
            with self.assertRaises(ValueError):
                collaborate(self.router, "task", max_steps=limit)
        with self.assertRaises(ValueError):
            collaborate(self.router, "")
        with self.assertRaises(ValueError):
            collaborate(self.router, "task", max_output_tokens=0)
        self.assertFalse(self.adapters["developer"].calls)

    def test_budget_is_forwarded(self):
        result = collaborate(self.router, "task", max_output_tokens=50)
        self.assertEqual(result.status, "completed")
        self.assertTrue(all(a.calls[0].max_output_tokens == 50 for a in self.adapters.values()))

    def test_generated_text_is_not_executed(self):
        self.adapters["developer"].response = Response("raise RuntimeError('not executed')")
        result = collaborate(self.router, "task")
        self.assertEqual(result.status, "completed")
        self.assertIn("not executed", result.stages[0].response.text)
