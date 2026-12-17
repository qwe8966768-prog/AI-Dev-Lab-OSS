import tempfile
import unittest
from pathlib import Path
from durable_usage import initialize,record
from resource_report import DurableLedger,report
from cost_estimate import Rate
from provider import Request,Message,Response,ScriptedProvider
from provider_registry import ProviderRegistry,ProviderSpec
from role_router import RoleRouter

class ResourceReportTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"usage.db"
        initialize(self.path)

    def test_router_persistence(self):
        registry=ProviderRegistry()
        registry.register(ProviderSpec("local",frozenset({"code"}),external=False),ScriptedProvider([Response("draft",100,20)]))
        RoleRouter(registry,usage=DurableLedger(self.path,{"local":Rate("1","2")})).dispatch("developer",Request((Message("user","task"),)))
        result=report(self.path)
        self.assertEqual(result["events"],1)
        self.assertEqual(result["providers"]["local"].output_tokens,20)
        self.assertTrue(result["complete"])

    def test_unknown(self):
        record(self.path,"a","local","failed")
        self.assertEqual(report(self.path)["incomplete_events"],1)

    def test_empty(self):
        self.assertEqual(report(self.path)["events"],0)

    def test_historical_total(self):
        record(self.path,"a","local","succeeded",1000000,0,rate=Rate("1","0"))
        record(self.path,"b","local","succeeded",1000000,0,rate=Rate("2","0"))
        from decimal import Decimal
        self.assertEqual(Decimal(report(self.path)["known_usd"]),3)
