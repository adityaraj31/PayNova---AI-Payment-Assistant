"""In-memory transaction repository with user-scoped isolation."""

from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from uuid import UUID

from app.models.enums import (
    AggregationMetric,
    GroupByPeriod,
    SortField,
    SortOrder,
)
from app.models.transaction import Transaction
from app.schemas.transaction import TransactionFilters


class TransactionRepository:
    """Read-only store of transactions keyed by user_id."""

    def __init__(self) -> None:
        self._by_user: dict[str, list[Transaction]] = defaultdict(list)
        self._by_id: dict[UUID, Transaction] = {}

    def clear(self) -> None:
        self._by_user.clear()
        self._by_id.clear()

    def seed(self, transactions: list[Transaction]) -> None:
        for txn in transactions:
            self._by_id[txn.id] = txn
            self._by_user[txn.user_id].append(txn)

    def get_by_id(self, user_id: str, transaction_id: UUID) -> Transaction | None:
        txn = self._by_id.get(transaction_id)
        if txn is None or txn.user_id != user_id:
            return None
        return txn

    def list_for_user(self, user_id: str) -> list[Transaction]:
        return list(self._by_user.get(user_id, []))

    def search(
        self,
        user_id: str,
        filters: TransactionFilters,
        *,
        sort_by: SortField = SortField.CREATED_AT,
        sort_order: SortOrder = SortOrder.DESC,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Transaction], int]:
        matched = self._filter(user_id, filters)
        reverse = sort_order == SortOrder.DESC
        if sort_by == SortField.AMOUNT:
            matched.sort(key=lambda t: t.amount, reverse=reverse)
        else:
            matched.sort(key=lambda t: t.created_at, reverse=reverse)
        total = len(matched)
        return matched[offset : offset + limit], total

    def filter_all(self, user_id: str, filters: TransactionFilters) -> list[Transaction]:
        return self._filter(user_id, filters)

    def _filter(self, user_id: str, filters: TransactionFilters) -> list[Transaction]:
        results: list[Transaction] = []
        for txn in self._by_user.get(user_id, []):
            if not self._matches(txn, filters):
                continue
            results.append(txn)

        if filters.find_duplicates:
            results = self._duplicate_looking(results)
        return results

    def _matches(self, txn: Transaction, filters: TransactionFilters) -> bool:
        if filters.transaction_id:
            try:
                if txn.id != UUID(str(filters.transaction_id)):
                    return False
            except ValueError:
                return False
        if filters.reference_number and filters.reference_number.lower() not in txn.reference_number.lower():
            return False
        if filters.upi_id and (not txn.upi_id or filters.upi_id.lower() != txn.upi_id.lower()):
            return False
        if filters.merchant_name and not self._fuzzy(
            filters.merchant_name, txn.merchant_name or ""
        ):
            return False
        if filters.counterparty_name and not self._fuzzy(
            filters.counterparty_name, txn.counterparty_name or ""
        ):
            return False
        if filters.category and txn.category != filters.category:
            return False
        if filters.payment_method and txn.payment_method != filters.payment_method:
            return False
        if filters.direction and txn.direction != filters.direction:
            return False
        if filters.status is not None:
            statuses = (
                filters.status if isinstance(filters.status, list) else [filters.status]
            )
            if txn.status not in statuses:
                return False
        if filters.min_amount is not None and txn.amount < filters.min_amount:
            return False
        if filters.max_amount is not None and txn.amount > filters.max_amount:
            return False
        if filters.date_from and txn.created_at < filters.date_from:
            return False
        if filters.date_to and txn.created_at > filters.date_to:
            return False
        if filters.query:
            haystack = " ".join(
                filter(
                    None,
                    [
                        txn.merchant_name,
                        txn.counterparty_name,
                        txn.upi_id,
                        txn.reference_number,
                        txn.description,
                    ],
                )
            ).lower()
            if filters.query.lower() not in haystack and not any(
                self._fuzzy(filters.query, part or "")
                for part in [
                    txn.merchant_name,
                    txn.counterparty_name,
                    txn.upi_id,
                    txn.description,
                ]
            ):
                return False
        return True

    @staticmethod
    def _fuzzy(needle: str, haystack: str) -> bool:
        n = needle.strip().lower()
        h = haystack.strip().lower()
        if not n:
            return True
        if not h:
            return False
        if n == h or n in h:
            return True
        n_tokens = set(n.split())
        h_tokens = set(h.split())
        return bool(n_tokens & h_tokens)

    @staticmethod
    def _duplicate_looking(txns: list[Transaction]) -> list[Transaction]:
        buckets: dict[tuple[str, str, str, str], list[Transaction]] = defaultdict(list)
        for txn in txns:
            key = (
                str(txn.amount),
                (txn.upi_id or txn.merchant_name or txn.counterparty_name or "").lower(),
                txn.direction.value,
                txn.created_at.date().isoformat(),
            )
            buckets[key].append(txn)
        duplicates: list[Transaction] = []
        for group in buckets.values():
            if len(group) >= 2:
                duplicates.extend(group)
        return duplicates

    @staticmethod
    def compute_metrics(
        transactions: list[Transaction],
        metrics: list[AggregationMetric],
    ) -> dict[str, Decimal | int | None]:
        amounts = [t.amount for t in transactions]
        out: dict[str, Decimal | int | None] = {}
        for metric in metrics:
            if metric == AggregationMetric.COUNT:
                out["count"] = len(transactions)
            elif metric == AggregationMetric.SUM:
                out["sum"] = sum(amounts, Decimal("0.00")) if amounts else Decimal("0.00")
            elif metric == AggregationMetric.AVG:
                out["avg"] = (
                    (sum(amounts, Decimal("0.00")) / len(amounts)).quantize(Decimal("0.01"))
                    if amounts
                    else None
                )
            elif metric == AggregationMetric.MIN:
                out["min"] = min(amounts) if amounts else None
            elif metric == AggregationMetric.MAX:
                out["max"] = max(amounts) if amounts else None
        return out

    @staticmethod
    def group_key(txn: Transaction, group_by: GroupByPeriod) -> str:
        if group_by == GroupByPeriod.DAY:
            return txn.created_at.date().isoformat()
        if group_by == GroupByPeriod.WEEK:
            iso = txn.created_at.isocalendar()
            return f"{iso.year}-W{iso.week:02d}"
        if group_by == GroupByPeriod.MONTH:
            return txn.created_at.strftime("%Y-%m")
        if group_by == GroupByPeriod.MERCHANT:
            return txn.merchant_name or txn.counterparty_name or "unknown"
        if group_by == GroupByPeriod.CATEGORY:
            return txn.category.value
        if group_by == GroupByPeriod.PAYMENT_METHOD:
            return txn.payment_method.value
        if group_by == GroupByPeriod.STATUS:
            return txn.status.value
        if group_by == GroupByPeriod.COUNTERPARTY:
            return txn.counterparty_name or txn.merchant_name or txn.upi_id or "unknown"
        return "unknown"


transaction_repository = TransactionRepository()
