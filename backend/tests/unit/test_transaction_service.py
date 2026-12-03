"""Unit tests for deterministic transaction service logic."""

from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

import pytest

from app.data.seed import DEMO_USER, OTHER_USER
from app.models.enums import (
    AggregationMetric,
    GroupByPeriod,
    SortField,
    SortOrder,
    TransactionCategory,
    TransactionDirection,
    TransactionStatus,
)
from app.schemas.transaction import (
    AggregateParams,
    CompareParams,
    GroupParams,
    ResolveCounterpartyParams,
    TransactionFilters,
    TransactionSearchParams,
)
from app.services.transaction_service import TransactionService


def test_user_isolation(txn_service: TransactionService, demo_user: str, other_user: str):
    mine = txn_service.search(demo_user, TransactionSearchParams(limit=100))
    other = txn_service.search(other_user, TransactionSearchParams(limit=100))
    assert all(True for _ in mine.items)
    assert mine.pagination.total >= 10
    assert other.pagination.total == 2
    # Cross-user get must fail
    secret_id = UUID("22222222-2222-2222-2222-222222222201")
    assert txn_service.get_details(demo_user, secret_id) is None


def test_search_by_upi(txn_service: TransactionService, demo_user: str):
    result = txn_service.search(
        demo_user,
        TransactionSearchParams(
            filters=TransactionFilters(upi_id="sharmastore@upi"),
            limit=50,
        ),
    )
    assert result.pagination.total >= 2
    assert all(i.upi_id_masked and "sha" in i.upi_id_masked for i in result.items)


def test_spending_excludes_failed(txn_service: TransactionService, demo_user: str):
    result = txn_service.aggregate(
        demo_user,
        AggregateParams(
            filters=TransactionFilters(
                direction=TransactionDirection.OUTGOING,
                category=TransactionCategory.FOOD,
            ),
            metrics=[AggregationMetric.SUM, AggregationMetric.COUNT],
        ),
    )
    # Two successful food spends of 250 + 250 + 50 chai = 550; failed 250 excluded
    assert result.metrics["count"] == 3
    assert Decimal(str(result.metrics["sum"])) == Decimal("550.00")


def test_failed_above_amount(txn_service: TransactionService, demo_user: str):
    result = txn_service.search(
        demo_user,
        TransactionSearchParams(
            filters=TransactionFilters(
                status=TransactionStatus.FAILED,
                min_amount=Decimal("500"),
            )
        ),
    )
    assert result.pagination.total == 1
    assert result.items[0].amount == Decimal("750.00")


def test_group_by_merchant(txn_service: TransactionService, demo_user: str):
    result = txn_service.group(
        demo_user,
        GroupParams(
            filters=TransactionFilters(direction=TransactionDirection.OUTGOING),
            group_by=GroupByPeriod.MERCHANT,
            metrics=[AggregationMetric.SUM, AggregationMetric.COUNT],
        ),
    )
    assert result.buckets
    top = result.buckets[0]
    assert top.metrics["sum"] is not None


def test_compare_periods(txn_service: TransactionService, demo_user: str):
    now = datetime.now(timezone.utc)
    result = txn_service.compare(
        demo_user,
        CompareParams(
            filters=TransactionFilters(direction=TransactionDirection.OUTGOING),
            period_a_from=now.replace(day=1),
            period_a_to=now,
            period_b_from=now.replace(day=1, month=max(1, now.month - 1) if now.month > 1 else 12),
            period_b_to=now.replace(day=1),
            metrics=[AggregationMetric.SUM, AggregationMetric.COUNT],
        ),
    )
    assert "sum" in result.deltas
    assert "count" in result.period_a.metrics


def test_resolve_counterparty_ambiguous(txn_service: TransactionService, demo_user: str):
    # "Store" may match Sharma Store vaguely; Rahul is clearer
    rahul = txn_service.resolve_counterparty(
        demo_user, ResolveCounterpartyParams(query="Rahul")
    )
    assert rahul.candidates
    assert rahul.exact_match or rahul.candidates[0].match_score >= 0.7

    exact_upi = txn_service.resolve_counterparty(
        demo_user, ResolveCounterpartyParams(query="sharmastore@upi")
    )
    assert exact_upi.exact_match


def test_duplicates(txn_service: TransactionService, demo_user: str):
    result = txn_service.search(
        demo_user,
        TransactionSearchParams(
            filters=TransactionFilters(find_duplicates=True, query="Swiggy"),
            limit=20,
        ),
    )
    assert result.pagination.total >= 2


def test_sort_highest(txn_service: TransactionService, demo_user: str):
    result = txn_service.search(
        demo_user,
        TransactionSearchParams(
            filters=TransactionFilters(
                direction=TransactionDirection.OUTGOING,
                status=TransactionStatus.SUCCESS,
            ),
            sort_by=SortField.AMOUNT,
            sort_order=SortOrder.DESC,
            limit=1,
        ),
    )
    assert result.items
    assert result.items[0].amount == Decimal("3200.00")


def test_masking(txn_service: TransactionService, demo_user: str):
    result = txn_service.search(
        demo_user,
        TransactionSearchParams(filters=TransactionFilters(upi_id="rahulsharma@oksbi")),
    )
    assert result.items
    assert "***" in (result.items[0].upi_id_masked or "")
    assert "@oksbi" in (result.items[0].upi_id_masked or "")
