"""Read-only aggregate estimates from unified reservation and outcome records."""
from contextlib import closing
from decimal import Decimal, Context, localcontext
from unified_budget import UnifiedBudget
from cost_estimate import Rate
from provider_registry import _identifier

def report(budget):
    if not isinstance(budget,UnifiedBudget):
        raise ValueError("Invalid budget")
    total=Decimal(0)
    result=dict(requests=0,unresolved=0,missing_outcomes=0,incomplete=0,charged_output=0,reported_output=0)
    with closing(budget._connect()) as db, db:
        db.execute("BEGIN")
        if db.execute("PRAGMA integrity_check").fetchall()!=[("ok",)] or db.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError("Invalid database")
        tables={row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        outcomes=dict((row[0],row[1:]) for row in db.execute("SELECT id,status,input_tokens,output_tokens FROM outcomes")) if "outcomes" in tables else {}
        rates={row[0]:Rate(*row[1:]) for row in db.execute("SELECT id,input_rate,output_rate FROM request_rates")} if "request_rates" in tables else {}
        with localcontext(Context(prec=80)):
            for key,provider,amount,charged in db.execute("SELECT id,provider,amount,charged FROM requests"):
                _identifier(provider)
                if type(amount) is not int or not 1<=amount<=32768 or (charged is not None and (type(charged) is not int or charged<0)):
                    raise ValueError("Invalid reservation")
                result["requests"]+=1
                outcome=outcomes.get(key)
                if charged is None:
                    if outcome is not None:
                        raise ValueError("Unsettled request has outcome")
                    result["unresolved"]+=1
                    result["incomplete"]+=1
                    continue
                result["charged_output"]+=charged
                if outcome is None:
                    result["missing_outcomes"]+=1
                    result["incomplete"]+=1
                    continue
                status,i,o=outcome
                if status not in ("manual","succeeded","unavailable","failed","overage") or any(n is not None and (type(n) is not int or n<0) for n in (i,o)) or charged!=(amount if o is None else o):
                    raise ValueError("Invalid outcome")
                if status=="unavailable" and (i!=0 or o!=0):
                    raise ValueError("Invalid unavailable outcome")
                result["reported_output"]+=o or 0
                rate=rates.get(key)
                if status=="unavailable":
                    continue
                if rate is None or i is None or o is None or status=="manual":
                    result["incomplete"]+=1
                if rate is not None and status!="manual":
                    total+=(Decimal(rate.input_per_million)*(i or 0)+Decimal(rate.output_per_million)*(o or 0))/Decimal(1000000)
    result["known_usd"]=str(total)
    result["complete"]=result["incomplete"]==0
    return result
