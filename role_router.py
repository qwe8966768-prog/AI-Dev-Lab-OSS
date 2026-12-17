"""Role-based provider routing; never executes generated instructions."""
from dataclasses import dataclass
from provider import Message, Request, Response, complete, validate_text, ProviderUnavailable
from output_budget import OutputBudget, BudgetExceeded
from usage_ledger import UsageLedger
from unified_budget import UnifiedBudget
from cost_estimate import Rate
from unified_dispatch import complete_unified
from provider_registry import ProviderRegistry, _identifier, _capabilities


@dataclass(frozen=True)
class RoleSpec:
    role_id: str
    instruction: str
    required: frozenset[str]
    max_output_tokens: int = 1024
    allow_external: bool = False

    def __post_init__(self):
        _identifier(self.role_id)
        validate_text(self.instruction, "Role instruction", 10000)
        _capabilities(self.required)
        if type(self.max_output_tokens) is not int or not 1 <= self.max_output_tokens <= 32768:
            raise ValueError("Invalid role token budget")
        if type(self.allow_external) is not bool:
            raise ValueError("Invalid role external policy")


DEFAULT_ROLES = (
    RoleSpec("developer", "Propose code changes; explain limitations.", frozenset({"code"})),
    RoleSpec("reviewer", "Review changes and identify defects; do not approve automatically.", frozenset({"review"})),
    RoleSpec("tester", "Propose tests and distinguish executed tests from suggestions.", frozenset({"test"})),
    RoleSpec("manager", "Summarize progress and propose next steps; do not authorize actions.", frozenset({"planning"})),
)


@dataclass(frozen=True)
class RouteResult:
    role_id: str
    provider_id: str
    response: Response


class RoleRouter:
    """Single-threaded routing with explicit role and call-level external consent."""

    def __init__(self, registry: ProviderRegistry, roles=DEFAULT_ROLES, *, budget=None, usage=None, provider_budgets=None, unified_budget=None, unified_rates=None):
        if not isinstance(registry, ProviderRegistry):
            raise ValueError("Invalid registry")
        if budget is not None and not isinstance(budget, OutputBudget):
            raise ValueError("Invalid budget")
        if usage is not None and not isinstance(usage, UsageLedger):
            raise ValueError("Invalid usage ledger")
        if provider_budgets is not None and not isinstance(provider_budgets, dict):
            raise ValueError("Invalid provider budgets")
        self._provider_budgets = dict(provider_budgets or {})
        for key, ledger in self._provider_budgets.items():
            _identifier(key)
            if not isinstance(ledger, OutputBudget) or ledger is budget:
                raise ValueError("Invalid provider budget")
        if len({id(x) for x in self._provider_budgets.values()}) != len(self._provider_budgets):
            raise ValueError("Provider budgets must be independent")
        if unified_budget is not None and (not isinstance(unified_budget, UnifiedBudget) or budget is not None or self._provider_budgets):
            raise ValueError('Invalid or mixed unified budget')
        if unified_rates is not None and (unified_budget is None or not isinstance(unified_rates,dict)):
            raise ValueError('Invalid unified rates')
        self._unified_rates = dict(unified_rates or {})
        for key,rate in self._unified_rates.items():
            _identifier(key)
            if not isinstance(rate,Rate):
                raise ValueError('Invalid rate')
        self._unified = unified_budget
        self._usage = usage
        self._budget = budget
        self._registry = registry
        self._roles = {}
        for role in roles:
            if not isinstance(role, RoleSpec) or role.role_id in self._roles:
                raise ValueError("Invalid or duplicate role")
            self._roles[role.role_id] = role

    def dispatch(self, role_id, request, *, allow_external=False, max_attempts=1):
        _identifier(role_id)
        if role_id not in self._roles:
            raise ValueError("Unknown role")
        if type(allow_external) is not bool or not isinstance(request, Request):
            raise ValueError("Invalid routing request")
        if type(max_attempts) is not int or not 1 <= max_attempts <= 3:
            raise ValueError("Invalid attempt limit")
        role = self._roles[role_id]
        if request.max_output_tokens > role.max_output_tokens:
            raise ValueError("Request exceeds role budget")
        if any(m.role == "system" for m in request.messages):
            raise ValueError("Caller system messages are not accepted")
        prepared = Request((Message("system", role.instruction),) + request.messages,
                           request.max_output_tokens)
        candidates = self._registry.eligible_adapters(role.required,
            allow_external=role.allow_external and allow_external)
        # Only explicitly unavailable adapters permit fallback. No retries
        # on ambiguous failures, invalid responses or external requests.
        denied = False
        for index, (spec, adapter) in enumerate(candidates[:max_attempts]):
            if index and spec.external:
                continue
            if self._budget is not None and self._budget.snapshot().remaining < prepared.max_output_tokens:
                raise BudgetExceeded("Insufficient global budget")
            individual = self._provider_budgets.get(spec.provider_id)
            if individual is not None and individual.snapshot().remaining < prepared.max_output_tokens:
                denied = True
                if spec.external:
                    raise BudgetExceeded("Insufficient provider budget")
                continue
            try:
                if self._unified is not None:
                    response = complete_unified(adapter, prepared, self._unified, spec.provider_id, rate=self._unified_rates.get(spec.provider_id))
                else:
                    response = complete(adapter, prepared, budget=self._budget, provider_budget=individual)
            except BudgetExceeded:
                raise
            except ProviderUnavailable:
                if self._usage is not None:
                    self._usage.record(spec.provider_id, "unavailable")
                if spec.external or max_attempts == 1:
                    raise ProviderUnavailable("Provider unavailable") from None
            except BaseException:
                if self._usage is not None:
                    self._usage.record(spec.provider_id, "failed")
                raise
            else:
                if self._usage is not None:
                    self._usage.record(spec.provider_id, "succeeded", response.input_tokens, response.output_tokens)
                return RouteResult(role_id, spec.provider_id, response)
        if denied:
            raise BudgetExceeded("Insufficient provider budget")
        raise ProviderUnavailable("No available eligible provider")
