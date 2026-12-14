import unittest
from provider import ScriptedProvider, Response, ProviderUnavailable
from provider_registry import ProviderSpec, ProviderRegistry


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = ProviderRegistry()
        self.adapter = ScriptedProvider([Response("offline")])

    def register(self, name, priority=100, external=False, caps=frozenset({"code"})):
        self.registry.register(ProviderSpec(name, caps, priority, external), self.adapter)

    def test_default_excludes_external(self):
        self.register("remote", 0, True)
        self.register("local", 10)
        self.assertEqual(self.registry.select()[0].provider_id, "local")
        self.assertEqual(self.registry.select(allow_external=True)[0].provider_id, "remote")

    def test_external_only_rejected(self):
        self.registry.register(ProviderSpec("remote"), self.adapter)
        with self.assertRaises(ProviderUnavailable):
            self.registry.select()

    def test_capability_filter(self):
        self.register("code")
        self.register("review", caps=frozenset({"code", "review"}))
        self.assertEqual(self.registry.select(frozenset({"review"}))[0].provider_id, "review")

    def test_deterministic_priority_and_tie(self):
        self.register("z", 1)
        self.register("a", 1)
        self.register("b", 2)
        self.assertEqual([s.provider_id for s in self.registry.candidates()], ["a", "z", "b"])

    def test_disable_and_enable(self):
        self.register("local")
        self.registry.set_enabled("local", False)
        with self.assertRaises(ProviderUnavailable):
            self.registry.select()
        self.registry.set_enabled("local", True)
        self.assertIs(self.registry.select()[1], self.adapter)

    def test_duplicate_rejected(self):
        self.register("local")
        with self.assertRaises(ValueError):
            self.register("local")

    def test_invalid_spec(self):
        for args in [("Bad ID",), ("ok", {"code"}), ("ok", frozenset({"bad label"})),
                     ("ok", frozenset(), True), ("ok", frozenset(), 0, "false")]:
            with self.assertRaises(ValueError):
                ProviderSpec(*args)

    def test_no_eligible_provider(self):
        self.register("local")
        with self.assertRaises(ProviderUnavailable):
            self.registry.select(frozenset({"review"}))

    def test_invalid_adapter_and_opt_in(self):
        with self.assertRaises(ValueError):
            self.registry.register(ProviderSpec("local"), object())
        with self.assertRaises(ValueError):
            self.registry.select(allow_external="yes")

    def test_select_does_not_execute(self):
        self.register("local")
        self.registry.select()
        self.registry.select()
        from provider import Request, Message, complete
        self.assertEqual(complete(self.adapter, Request((Message("user", "test"),))).text, "offline")
