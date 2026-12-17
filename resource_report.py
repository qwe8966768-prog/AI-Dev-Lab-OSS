"""Opt-in durable routing statistics and read-only aggregate report."""
from contextlib import closing
from decimal import Decimal, Context, localcontext
from uuid import uuid4
from usage_ledger import UsageLedger
from cost_estimate import Rate, estimate
from durable_usage import connect, record

class DurableLedger(UsageLedger):
    def __init__(self,path,rates=None):
        super().__init__()
        self.path=path
        self.rates=dict(rates or {})
        if any(not isinstance(v,Rate) for v in self.rates.values()):
            raise ValueError("Invalid rate mapping")
        with closing(connect(path)) as db:
            db.execute("SELECT * FROM usage_events LIMIT 0")

    def record(self,provider_id,status,input_tokens=None,output_tokens=None):
        record(self.path,uuid4().hex,provider_id,status,input_tokens,output_tokens,
               rate=self.rates.get(provider_id))
        super().record(provider_id,status,input_tokens,output_tokens)

def report(path):
    ledger=UsageLedger()
    total=Decimal(0)
    incomplete=0
    count=0
    with closing(connect(path,True)) as db:
        db.execute("BEGIN")
        if db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)]:
            raise ValueError("Database integrity check failed")
        with localcontext(Context()) as ctx:
            ctx.prec=80
            for event_id,provider,status,i,o,ir,orr in db.execute("SELECT * FROM usage_events"):
                ledger.record(provider,status,i,o)
                single=UsageLedger()
                single.record(provider,status,i,o)
                rates={} if ir is None and orr is None else {provider:Rate(ir,orr)}
                cost=estimate(single,rates)
                total+=cost.known_usd
                incomplete+=not cost.complete
                count+=1
    return {"events":count,"providers":ledger.snapshot(),"known_usd":str(total),
            "incomplete_events":incomplete,"complete":incomplete==0}
