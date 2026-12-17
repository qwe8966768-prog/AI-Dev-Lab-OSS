"""Dispatch with one atomic global/provider reservation."""
from provider import Request, _complete, _SettledOverage, InvalidResponse, ProviderUnavailable
from unified_budget import UnifiedBudget

def complete_unified(adapter,request,budget,provider_id):
    if not isinstance(request,Request) or not isinstance(budget,UnifiedBudget):
        raise ValueError("Invalid unified dispatch")
    key=budget.reserve(provider_id,request.max_output_tokens)
    def settle(n=None):
        budget.settle(key,n)
    # Capture overage without writing inside the adapter exception boundary.
    overage=[]
    try:
        result=_complete(adapter,request,usage_callback=overage.append)
    except _SettledOverage:
        settle(overage[0])
        raise InvalidResponse("Reported output exceeds requested budget") from None
    except ProviderUnavailable:
        settle(0)
        raise
    except BaseException:
        settle()
        raise
    settle(result.output_tokens)
    return result
