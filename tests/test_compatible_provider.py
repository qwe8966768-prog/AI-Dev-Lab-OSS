import unittest
import json
from unittest.mock import patch
from provider import Request,Message,ProviderUnavailable,ProviderError,InvalidResponse
from compatible_provider import AdapterConfig,CompatibleProvider
from credentials import read_credential
from output_budget import OutputBudget
from provider import complete

class Fake:
    def __init__(self,status=200,body=None):
        self.status=status
        self.body=body if body is not None else json.dumps({"choices":[{"finish_reason":"stop","message":{"content":"draft"}}],"usage":{"prompt_tokens":2,"completion_tokens":3}}).encode()
        self.calls=[]
    def send(self,payload,*,timeout):
        self.calls.append((json.loads(payload),timeout))
        return self.status,self.body

class AdapterTests(unittest.TestCase):
    def setUp(self):
        self.req=Request((Message("user","Task"),),10)
    def test_disabled(self):
        f=Fake()
        with self.assertRaises(ProviderUnavailable):
            CompatibleProvider(AdapterConfig("local"),f).complete(self.req)
        self.assertEqual(f.calls,[])
    def test_budget(self):
        f=Fake()
        budget=OutputBudget(20)
        result=complete(CompatibleProvider(AdapterConfig("local",enabled=True),f),self.req,budget=budget)
        self.assertEqual(result.output_tokens,3)
        self.assertEqual(budget.snapshot().charged,3)
        self.assertEqual(f.calls[0][0]["max_tokens"],10)
    def test_http_failure(self):
        f=Fake(429)
        budget=OutputBudget(20)
        with self.assertRaises(ProviderError):
            complete(CompatibleProvider(AdapterConfig("local",enabled=True),f),self.req,budget=budget)
        self.assertEqual(budget.snapshot().charged,10)
        self.assertEqual(len(f.calls),1)
    def test_bad_response(self):
        with self.assertRaises(InvalidResponse):
            CompatibleProvider(AdapterConfig("local",enabled=True),Fake(body=b"{}")).complete(self.req)
    def test_credentials(self):
        with patch.dict("os.environ",{"TEST_AI_KEY":"dummy-secret"},clear=True):
            self.assertEqual(read_credential("TEST_AI_KEY"),"dummy-secret")
            with self.assertRaises(ValueError):
                read_credential("MISSING")
