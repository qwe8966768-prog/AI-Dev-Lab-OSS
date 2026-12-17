import unittest
import json
from pathlib import Path
from cli_provider import CLIConfig,CLIProvider
from provider import Request,Message,ProviderUnavailable,ProviderError,InvalidResponse,complete
from output_budget import OutputBudget

class FakeRunner:
    def __init__(self,status=0):
        self.status=status
        self.calls=[]
    def run(self,config,payload):
        self.calls.append((config,json.loads(payload)))
        return self.status,b'{"text":"draft","input_tokens":2,"output_tokens":3}'

class CLITests(unittest.TestCase):
    def config(self,enabled=False):
        return CLIConfig(str(Path.cwd()/"fake-cli"),str(Path.cwd()),enabled=enabled)
    def request(self):
        return Request((Message("user","Task"),),10)
    def test_disabled(self):
        f=FakeRunner()
        with self.assertRaises(ProviderUnavailable):
            CLIProvider(self.config(),f).complete(self.request())
        self.assertEqual(f.calls,[])
    def test_budget(self):
        f=FakeRunner()
        budget=OutputBudget(20)
        self.assertEqual(complete(CLIProvider(self.config(True),f),self.request(),budget=budget).text,"draft")
        self.assertEqual(budget.snapshot().charged,3)
        self.assertEqual(f.calls[0][1]["max_output_tokens"],10)
    def test_failure(self):
        f=FakeRunner(1)
        budget=OutputBudget(20)
        with self.assertRaises(ProviderError):
            complete(CLIProvider(self.config(True),f),self.request(),budget=budget)
        self.assertEqual(budget.snapshot().charged,10)
        self.assertEqual(len(f.calls),1)
    def test_relative_path(self):
        with self.assertRaises(ValueError):
            CLIConfig("cli",str(Path.cwd()))
    def test_bad_output(self):
        class Bad:
            def run(self,config,payload):
                return 0,b'{}'
        with self.assertRaises(InvalidResponse):
            CLIProvider(self.config(True),Bad()).complete(self.request())
