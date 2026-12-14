import unittest
from provider import (Message, Request, Response, ScriptedProvider,
                      ProviderError, ProviderUnavailable, InvalidResponse, complete)


class ProviderTests(unittest.TestCase):
    def setUp(self):
        self.request = Request((Message("user", "PRIVATE_INPUT"),), 10)

    def test_scripted_order(self):
        p = ScriptedProvider([Response("first"), Response("second")])
        self.assertEqual(complete(p, self.request).text, "first")
        self.assertEqual(complete(p, self.request).text, "second")
        with self.assertRaises(ProviderUnavailable):
            complete(p, self.request)

    def test_invalid_message(self):
        for role, content in (("tool", "x"), ("user", ""), ("user", "x"*100001)):
            with self.assertRaises(ValueError):
                Message(role, content)

    def test_invalid_request(self):
        for messages in ([], (), ("x",), (Message("user", "x"),)*101):
            with self.assertRaises(ValueError):
                Request(messages)
        with self.assertRaises(ValueError):
            Request((Message("user", "x"*100000),)*3)

    def test_invalid_budget(self):
        for budget in (True, 0, -1, 32769):
            with self.assertRaises(ValueError):
                Request(self.request.messages, budget)

    def test_unknown_usage(self):
        result = complete(ScriptedProvider([Response("fixed")]), self.request)
        self.assertIsNone(result.input_tokens)
        self.assertIsNone(result.output_tokens)
        self.assertNotIn("PRIVATE_INPUT", result.text)

    def test_invalid_usage(self):
        for count in (True, -1, 1.5):
            with self.assertRaises(ValueError):
                Response("x", output_tokens=count)

    def test_output_budget(self):
        with self.assertRaises(InvalidResponse):
            complete(ScriptedProvider([Response("x", output_tokens=11)]), self.request)

    def test_bad_adapter_response(self):
        class Broken:
            def complete(self, request):
                return {"text": "x"}
        with self.assertRaises(InvalidResponse):
            complete(Broken(), self.request)

    def test_error_redaction(self):
        class Broken:
            def complete(self, request):
                raise RuntimeError(request.messages[0].content)
        with self.assertRaisesRegex(ProviderError, "^Provider failed$"):
            complete(Broken(), self.request)

    def test_invalid_script(self):
        with self.assertRaises(ValueError):
            ScriptedProvider(["not a Response"])
