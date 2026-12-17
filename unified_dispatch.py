"""Dispatch with one atomic global/provider reservation."""
from provider import Request, _complete, _SettledOverage, InvalidResponse, ProviderUnavailable
from unified_budget import UnifiedBudget
import sqlite3
from provider import ProviderError

def complete_unified(adapter,request,budget,provider_id,*,rate=None):
    if not isinstance(request,Request) or not isinstance(budget,UnifiedBudget):
        raise ValueError("Invalid unified dispatch")
    key=budget.reserve(provider_id,request.max_output_tokens,rate=rate)
    def settle(*args,**kwargs):
        try:
            budget.settle(key,*args,**kwargs)
        except (sqlite3.Error,ValueError) as exc:
            raise ProviderError("Unified settlement failed; reconcile before retry") from None
    # Capture overage without writing inside the adapter exception boundary.
    overage=[]
    try:
        result=_complete(adapter,request,usage_callback=overage.append)
    except _SettledOverage:
        settle(overage[0],status='overage')
        raise InvalidResponse("Reported output exceeds requested budget") from None
    except ProviderUnavailable:
        settle(0,status='unavailable',input_tokens=0)
        raise
    except BaseException:
        settle(status='failed')
        raise
    settle(result.output_tokens,status='succeeded',input_tokens=result.input_tokens)
    return result
