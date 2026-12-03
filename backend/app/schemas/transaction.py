"""Transaction request/response schemas."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.models.enums import (
    AggregationMetric,
    GroupByPeriod,
    PaymentMethod,
    SortField,
    SortOrder,
    TransactionCategory,
    TransactionDirection,
    TransactionStatus,
)


class TransactionFilters(BaseModel):
    """Composable filters shared by tools, services, and APIs."""

    merchant_name: str | None = None
    counterparty_name: str | None = None
    upi_id: str | None = None
    transaction_id: str | None = None
    reference_number: str | None = None
    category: TransactionCategory | None = None
    payment_method: PaymentMethod | None = None
    direction: TransactionDirection | None = None
    status: TransactionStatus | list[TransactionStatus] | None = None
    min_amount: Decimal | None = None
    max_amount: Decimal | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None
    query: str | None = Field(
        default=None,
        description="Fuzzy text match across merchant, counterparty, UPI, reference",
    )
    find_duplicates: bool = False


class TransactionSearchParams(BaseModel):
    filters: TransactionFilters = Field(default_factory=TransactionFilters)
    sort_by: SortField = SortField.CREATED_AT
    sort_order: SortOrder = SortOrder.DESC
    limit: int = Field(default=20, ge=1, le=100)
    offset: int = Field(default=0, ge=0)


class TransactionOut(BaseModel):
    """Frontend-ready transaction card/table row with masked sensitive fields."""

    id: UUID
    amount: Decimal
    currency: str
    status: TransactionStatus
    direction: TransactionDirection
    category: TransactionCategory
    payment_method: PaymentMethod
    merchant_name: str | None = None
    counterparty_name: str | None = None
    upi_id_masked: str | None = None
    reference_number: str
    description: str | None = None
    created_at: datetime
    updated_at: datetime


class PaginationMeta(BaseModel):
    total: int
    limit: int
    offset: int
    has_more: bool


class TransactionListResponse(BaseModel):
    items: list[TransactionOut]
    pagination: PaginationMeta
    applied_filters: dict[str, Any] = Field(default_factory=dict)


class AggregateParams(BaseModel):
    filters: TransactionFilters = Field(default_factory=TransactionFilters)
    metrics: list[AggregationMetric] = Field(
        default_factory=lambda: [AggregationMetric.SUM, AggregationMetric.COUNT]
    )
    include_failed_in_spend: bool = False


class AggregateResult(BaseModel):
    metrics: dict[str, Decimal | int | None]
    currency: str = "INR"
    applied_filters: dict[str, Any] = Field(default_factory=dict)
    sample_transaction_ids: list[UUID] = Field(default_factory=list)


class GroupParams(BaseModel):
    filters: TransactionFilters = Field(default_factory=TransactionFilters)
    group_by: GroupByPeriod = GroupByPeriod.DAY
    metrics: list[AggregationMetric] = Field(
        default_factory=lambda: [AggregationMetric.SUM, AggregationMetric.COUNT]
    )
    limit: int = Field(default=50, ge=1, le=200)


class GroupBucket(BaseModel):
    key: str
    metrics: dict[str, Decimal | int | None]
    transaction_ids: list[UUID] = Field(default_factory=list)


class GroupResult(BaseModel):
    group_by: GroupByPeriod
    buckets: list[GroupBucket]
    currency: str = "INR"
    applied_filters: dict[str, Any] = Field(default_factory=dict)


class CompareParams(BaseModel):
    filters: TransactionFilters = Field(default_factory=TransactionFilters)
    period_a_from: datetime
    period_a_to: datetime
    period_b_from: datetime
    period_b_to: datetime
    group_by: GroupByPeriod | None = None
    metrics: list[AggregationMetric] = Field(
        default_factory=lambda: [AggregationMetric.SUM, AggregationMetric.COUNT]
    )


class ComparePeriodResult(BaseModel):
    label: str
    date_from: datetime
    date_to: datetime
    metrics: dict[str, Decimal | int | None]
    buckets: list[GroupBucket] = Field(default_factory=list)


class CompareResult(BaseModel):
    period_a: ComparePeriodResult
    period_b: ComparePeriodResult
    deltas: dict[str, Decimal | int | None]
    currency: str = "INR"
    applied_filters: dict[str, Any] = Field(default_factory=dict)


class CounterpartyCandidate(BaseModel):
    name: str
    upi_id_masked: str | None = None
    merchant_name: str | None = None
    match_score: float
    transaction_count: int
    last_transaction_at: datetime | None = None


class ResolveCounterpartyParams(BaseModel):
    query: str
    limit: int = Field(default=5, ge=1, le=20)


class ResolveCounterpartyResult(BaseModel):
    query: str
    exact_match: bool
    candidates: list[CounterpartyCandidate]
    needs_clarification: bool
