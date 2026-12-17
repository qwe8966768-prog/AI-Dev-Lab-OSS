"""Dispatch with one atomic global/provider reservation."""
from provider import Request, _complete, _SettledOverage, InvalidResponse, ProviderUnavailable
from unified_budget import UnifiedBudget

def complete_unified(adapter,request,budget,provider_id,*,rate=None):
    if not isinstance(request,Request) or not isinstance(budget,UnifiedBudget):
        raise ValueError("Invalid unified dispatch")
    key=budget.reserve(provider_id,request.max_output_tokens,rate=rate)
    # Capture overage without writing inside the adapter exception boundary.
    overage=[]
    try:
        result=_complete(adapter,request,usage_callback=overage.append)
    except _SettledOverage:
        budget.settle(key,overage[0],status='overage')
        raise InvalidResponse("Reported output exceeds requested budget") from None
    except ProviderUnavailable:
        budget.settle(key,0,status='unavailable',input_tokens=0)
        raise
    except BaseException:
        budget.settle(key,status='failed')
        raise
    budget.settle(key,result.output_tokens,status='succeeded',input_tokens=result.input_tokens)
    return result
