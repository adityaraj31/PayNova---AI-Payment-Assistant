"""Strongly typed transaction tools mapped to TransactionService."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import (
    AggregationMetric,
    GroupByPeriod,
    SortField,
    SortOrder,
    TransactionCategory,
    TransactionDirection,
    TransactionStatus,
    PaymentMethod,
)
from app.schemas.transaction import (
    AggregateParams,
    CompareParams,
    GroupParams,
    ResolveCounterpartyParams,
    TransactionFilters,
    TransactionSearchParams,
)
from app.services.transaction_service import TransactionService, transaction_service
from app.tools.base import BaseTool, ToolContext
from app.tools.registry import ToolRegistry


class TransactionFilterArgs(BaseModel):
    merchant_name: str | None = None
    counterparty_name: str | None = None
    upi_id: str | None = None
    transaction_id: str | None = None
    reference_number: str | None = None
    category: TransactionCategory | None = None
    payment_method: PaymentMethod | None = None
    direction: TransactionDirection | None = None
    status: TransactionStatus | list[TransactionStatus] | None = None
    min_amount: float | None = None
    max_amount: float | None = None
    date_from: str | None = Field(default=None, description="ISO-8601 datetime")
    date_to: str | None = Field(default=None, description="ISO-8601 datetime")
    query: str | None = None
    find_duplicates: bool = False


def _to_filters(args: TransactionFilterArgs | None) -> TransactionFilters:
    if args is None:
        return TransactionFilters()
    payload = args.model_dump(exclude_none=True)
    return TransactionFilters.model_validate(payload)


class SearchTransactionsArgs(BaseModel):
    filters: TransactionFilterArgs = Field(default_factory=TransactionFilterArgs)
    sort_by: SortField = SortField.CREATED_AT
    sort_order: SortOrder = SortOrder.DESC
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class TransactionIdArgs(BaseModel):
    transaction_id: str


class AggregateArgs(BaseModel):
    filters: TransactionFilterArgs = Field(default_factory=TransactionFilterArgs)
    metrics: list[AggregationMetric] = Field(
        default_factory=lambda: [AggregationMetric.SUM, AggregationMetric.COUNT]
    )
    include_failed_in_spend: bool = False


class GroupArgs(BaseModel):
    filters: TransactionFilterArgs = Field(default_factory=TransactionFilterArgs)
    group_by: GroupByPeriod = GroupByPeriod.DAY
    metrics: list[AggregationMetric] = Field(
        default_factory=lambda: [AggregationMetric.SUM, AggregationMetric.COUNT]
    )
    limit: int = Field(default=50, ge=1, le=200)


class CompareArgs(BaseModel):
    filters: TransactionFilterArgs = Field(default_factory=TransactionFilterArgs)
    period_a_from: str
    period_a_to: str
    period_b_from: str
    period_b_to: str
    group_by: GroupByPeriod | None = None
    metrics: list[AggregationMetric] = Field(
        default_factory=lambda: [AggregationMetric.SUM, AggregationMetric.COUNT]
    )


class ResolveCounterpartyArgs(BaseModel):
    query: str
    limit: int = Field(default=5, ge=1, le=20)


class ExtremaArgs(BaseModel):
    filters: TransactionFilterArgs = Field(default_factory=TransactionFilterArgs)
    which: str = Field(description="highest | lowest | latest | oldest")


class SearchTransactionsTool(BaseTool):
    name = "search_transactions"
    description = (
        "Search and list the authenticated user's transactions with composable filters, "
        "sorting, and pagination. Use for history, merchant/UPI/reference lookups, "
        "failed/pending filters, and duplicate-looking payments."
    )
    parameters_model = SearchTransactionsArgs

    def __init__(self, service: TransactionService | None = None) -> None:
        self._service = service or transaction_service

    async def execute(self, params: SearchTransactionsArgs, context: ToolContext) -> dict[str, Any]:
        result = self._service.search(
            context.user_id,
            TransactionSearchParams(
                filters=_to_filters(params.filters),
                sort_by=params.sort_by,
                sort_order=params.sort_order,
                limit=params.limit,
                offset=params.offset,
            ),
        )
        return result.model_dump(mode="json")


class GetTransactionDetailsTool(BaseTool):
    name = "get_transaction_details"
    description = "Get a single transaction's full details by transaction ID for the authenticated user."
    parameters_model = TransactionIdArgs

    def __init__(self, service: TransactionService | None = None) -> None:
        self._service = service or transaction_service

    async def execute(self, params: TransactionIdArgs, context: ToolContext) -> dict[str, Any]:
        try:
            tid = UUID(params.transaction_id)
        except ValueError:
            return {"found": False, "error": "invalid_transaction_id"}
        details = self._service.get_details(context.user_id, tid)
        if details is None:
            return {"found": False}
        return {"found": True, "transaction": details.model_dump(mode="json")}


class GetTransactionStatusTool(BaseTool):
    name = "get_transaction_status"
    description = "Get the current status of a transaction by ID."
    parameters_model = TransactionIdArgs

    def __init__(self, service: TransactionService | None = None) -> None:
        self._service = service or transaction_service

    async def execute(self, params: TransactionIdArgs, context: ToolContext) -> dict[str, Any]:
        try:
            tid = UUID(params.transaction_id)
        except ValueError:
            return {"found": False, "error": "invalid_transaction_id"}
        status = self._service.get_status(context.user_id, tid)
        if status is None:
            return {"found": False}
        return {"found": True, **status}


class AggregateTransactionsTool(BaseTool):
    name = "aggregate_transactions"
    description = (
        "Compute deterministic totals, averages, counts, min/max over filtered transactions. "
        "For spending questions set direction=outgoing (failed/pending excluded by default). "
        "For money received set direction=incoming."
    )
    parameters_model = AggregateArgs

    def __init__(self, service: TransactionService | None = None) -> None:
        self._service = service or transaction_service

    async def execute(self, params: AggregateArgs, context: ToolContext) -> dict[str, Any]:
        result = self._service.aggregate(
            context.user_id,
            AggregateParams(
                filters=_to_filters(params.filters),
                metrics=params.metrics,
                include_failed_in_spend=params.include_failed_in_spend,
            ),
        )
        return result.model_dump(mode="json")


class GroupTransactionsTool(BaseTool):
    name = "group_transactions"
    description = (
        "Group filtered transactions by day, week, month, merchant, category, "
        "payment_method, status, or counterparty for summaries and charts."
    )
    parameters_model = GroupArgs

    def __init__(self, service: TransactionService | None = None) -> None:
        self._service = service or transaction_service

    async def execute(self, params: GroupArgs, context: ToolContext) -> dict[str, Any]:
        result = self._service.group(
            context.user_id,
            GroupParams(
                filters=_to_filters(params.filters),
                group_by=params.group_by,
                metrics=params.metrics,
                limit=params.limit,
            ),
        )
        return result.model_dump(mode="json")


class CompareTransactionsTool(BaseTool):
    name = "compare_transactions"
    description = (
        "Compare two absolute date periods (e.g. this month vs last month) with optional grouping. "
        "Pass ISO-8601 datetimes resolved in the user's timezone."
    )
    parameters_model = CompareArgs

    def __init__(self, service: TransactionService | None = None) -> None:
        self._service = service or transaction_service

    async def execute(self, params: CompareArgs, context: ToolContext) -> dict[str, Any]:
        result = self._service.compare(
            context.user_id,
            CompareParams(
                filters=_to_filters(params.filters),
                period_a_from=params.period_a_from,
                period_a_to=params.period_a_to,
                period_b_from=params.period_b_from,
                period_b_to=params.period_b_to,
                group_by=params.group_by,
                metrics=params.metrics,
            ),
        )
        return result.model_dump(mode="json")


class ResolveCounterpartyTool(BaseTool):
    name = "resolve_counterparty"
    description = (
        "Resolve ambiguous merchant or person names to known counterparties. "
        "Exact UPI IDs take priority. If multiple candidates match, ask the user to clarify."
    )
    parameters_model = ResolveCounterpartyArgs

    def __init__(self, service: TransactionService | None = None) -> None:
        self._service = service or transaction_service

    async def execute(self, params: ResolveCounterpartyArgs, context: ToolContext) -> dict[str, Any]:
        result = self._service.resolve_counterparty(
            context.user_id,
            ResolveCounterpartyParams(query=params.query, limit=params.limit),
        )
        return result.model_dump(mode="json")


def build_transaction_tool_registry(service: TransactionService | None = None) -> ToolRegistry:
    svc = service or transaction_service
    registry = ToolRegistry()
    for tool in (
        SearchTransactionsTool(svc),
        GetTransactionDetailsTool(svc),
        GetTransactionStatusTool(svc),
        AggregateTransactionsTool(svc),
        GroupTransactionsTool(svc),
        CompareTransactionsTool(svc),
        ResolveCounterpartyTool(svc),
    ):
        registry.register(tool)
    return registry
