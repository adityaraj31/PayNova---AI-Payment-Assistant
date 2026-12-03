"""Deterministic transaction business logic — used by APIs and agent tools."""

from __future__ import annotations

from collections import defaultdict
from copy import deepcopy
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from app.core.masking import mask_upi_id
from app.models.enums import (
    TransactionDirection,
    TransactionStatus,
)
from app.models.transaction import Transaction
from app.repositories.transaction_repository import TransactionRepository, transaction_repository
from app.schemas.transaction import (
    AggregateParams,
    AggregateResult,
    CompareParams,
    ComparePeriodResult,
    CompareResult,
    CounterpartyCandidate,
    GroupBucket,
    GroupParams,
    GroupResult,
    PaginationMeta,
    ResolveCounterpartyParams,
    ResolveCounterpartyResult,
    TransactionFilters,
    TransactionListResponse,
    TransactionOut,
    TransactionSearchParams,
)


class TransactionService:
    """Read-only transaction operations with strict user isolation."""

    def __init__(self, repo: TransactionRepository | None = None) -> None:
        self._repo = repo or transaction_repository

    def search(self, user_id: str, params: TransactionSearchParams) -> TransactionListResponse:
        items, total = self._repo.search(
            user_id,
            params.filters,
            sort_by=params.sort_by,
            sort_order=params.sort_order,
            limit=params.limit,
            offset=params.offset,
        )
        return TransactionListResponse(
            items=[self.to_out(t) for t in items],
            pagination=PaginationMeta(
                total=total,
                limit=params.limit,
                offset=params.offset,
                has_more=params.offset + params.limit < total,
            ),
            applied_filters=self._serialize_filters(params.filters),
        )

    def get_details(self, user_id: str, transaction_id: UUID) -> TransactionOut | None:
        txn = self._repo.get_by_id(user_id, transaction_id)
        return self.to_out(txn) if txn else None

    def get_status(self, user_id: str, transaction_id: UUID) -> dict | None:
        txn = self._repo.get_by_id(user_id, transaction_id)
        if txn is None:
            return None
        return {
            "id": str(txn.id),
            "status": txn.status.value,
            "direction": txn.direction.value,
            "amount": str(txn.amount),
            "currency": txn.currency,
            "updated_at": txn.updated_at.isoformat(),
            "reference_number": txn.reference_number,
        }

    def aggregate(self, user_id: str, params: AggregateParams) -> AggregateResult:
        filters = self._apply_spend_semantics(params.filters, params.include_failed_in_spend)
        txns = self._repo.filter_all(user_id, filters)
        metrics = self._repo.compute_metrics(txns, params.metrics)
        sample_ids = [t.id for t in sorted(txns, key=lambda x: x.created_at, reverse=True)[:5]]
        return AggregateResult(
            metrics=metrics,
            applied_filters=self._serialize_filters(filters),
            sample_transaction_ids=sample_ids,
        )

    def group(self, user_id: str, params: GroupParams) -> GroupResult:
        filters = self._apply_spend_semantics(params.filters, include_failed=False)
        txns = self._repo.filter_all(user_id, filters)
        buckets_map: dict[str, list[Transaction]] = defaultdict(list)
        for txn in txns:
            buckets_map[self._repo.group_key(txn, params.group_by)].append(txn)

        buckets: list[GroupBucket] = []
        for key, group_txns in buckets_map.items():
            buckets.append(
                GroupBucket(
                    key=key,
                    metrics=self._repo.compute_metrics(group_txns, params.metrics),
                    transaction_ids=[t.id for t in group_txns[:10]],
                )
            )

        # Prefer highest sum, then count
        def sort_key(b: GroupBucket) -> tuple:
            s = b.metrics.get("sum")
            c = b.metrics.get("count") or 0
            amount = s if isinstance(s, Decimal) else Decimal("0")
            return (amount, int(c))

        buckets.sort(key=sort_key, reverse=True)
        buckets = buckets[: params.limit]
        return GroupResult(
            group_by=params.group_by,
            buckets=buckets,
            applied_filters=self._serialize_filters(filters),
        )

    def compare(self, user_id: str, params: CompareParams) -> CompareResult:
        base = self._apply_spend_semantics(params.filters, include_failed=False)

        def period(label: str, start: datetime, end: datetime) -> ComparePeriodResult:
            f = deepcopy(base)
            f.date_from = start
            f.date_to = end
            txns = self._repo.filter_all(user_id, f)
            metrics = self._repo.compute_metrics(txns, params.metrics)
            buckets: list[GroupBucket] = []
            if params.group_by:
                grouped = self.group(
                    user_id,
                    GroupParams(filters=f, group_by=params.group_by, metrics=params.metrics),
                )
                buckets = grouped.buckets
            return ComparePeriodResult(
                label=label,
                date_from=start,
                date_to=end,
                metrics=metrics,
                buckets=buckets,
            )

        period_a = period("period_a", params.period_a_from, params.period_a_to)
        period_b = period("period_b", params.period_b_from, params.period_b_to)
        deltas: dict[str, Decimal | int | None] = {}
        for key in set(period_a.metrics) | set(period_b.metrics):
            a = period_a.metrics.get(key)
            b = period_b.metrics.get(key)
            if a is None or b is None:
                deltas[key] = None
            elif isinstance(a, int) and isinstance(b, int):
                deltas[key] = a - b
            else:
                deltas[key] = Decimal(str(a)) - Decimal(str(b))

        return CompareResult(
            period_a=period_a,
            period_b=period_b,
            deltas=deltas,
            applied_filters=self._serialize_filters(base),
        )

    def resolve_counterparty(
        self, user_id: str, params: ResolveCounterpartyParams
    ) -> ResolveCounterpartyResult:
        query = params.query.strip()
        txns = self._repo.list_for_user(user_id)
        scores: dict[str, CounterpartyCandidate] = {}

        for txn in txns:
            names = [
                (txn.counterparty_name, "name"),
                (txn.merchant_name, "merchant"),
                (txn.upi_id, "upi"),
            ]
            for value, kind in names:
                if not value:
                    continue
                score = self._match_score(query, value, exact_upi=(kind == "upi"))
                if score <= 0:
                    continue
                key = value.lower()
                existing = scores.get(key)
                if existing is None or score > existing.match_score:
                    scores[key] = CounterpartyCandidate(
                        name=txn.counterparty_name or txn.merchant_name or value,
                        upi_id_masked=mask_upi_id(txn.upi_id),
                        merchant_name=txn.merchant_name,
                        match_score=score,
                        transaction_count=1,
                        last_transaction_at=txn.created_at,
                    )
                else:
                    existing.transaction_count += 1
                    if txn.created_at and (
                        existing.last_transaction_at is None
                        or txn.created_at > existing.last_transaction_at
                    ):
                        existing.last_transaction_at = txn.created_at

        candidates = sorted(scores.values(), key=lambda c: c.match_score, reverse=True)[
            : params.limit
        ]
        exact = bool(candidates) and candidates[0].match_score >= 1.0 and (
            len(candidates) == 1 or candidates[1].match_score < 1.0
        )
        needs_clarification = bool(candidates) and not exact and len(candidates) > 1
        return ResolveCounterpartyResult(
            query=query,
            exact_match=exact,
            candidates=candidates,
            needs_clarification=needs_clarification or (not candidates),
        )

    def extrema(
        self,
        user_id: str,
        filters: TransactionFilters,
        *,
        which: str = "highest",
    ) -> TransactionOut | None:
        txns = self._repo.filter_all(user_id, filters)
        if not txns:
            return None
        if which == "highest":
            txn = max(txns, key=lambda t: t.amount)
        elif which == "lowest":
            txn = min(txns, key=lambda t: t.amount)
        elif which == "latest":
            txn = max(txns, key=lambda t: t.created_at)
        elif which == "oldest":
            txn = min(txns, key=lambda t: t.created_at)
        else:
            raise ValueError(f"Unsupported extrema: {which}")
        return self.to_out(txn)

    @staticmethod
    def to_out(txn: Transaction) -> TransactionOut:
        return TransactionOut(
            id=txn.id,
            amount=txn.amount,
            currency=txn.currency,
            status=txn.status,
            direction=txn.direction,
            category=txn.category,
            payment_method=txn.payment_method,
            merchant_name=txn.merchant_name,
            counterparty_name=txn.counterparty_name,
            upi_id_masked=mask_upi_id(txn.upi_id),
            reference_number=txn.reference_number,
            description=txn.description,
            created_at=txn.created_at,
            updated_at=txn.updated_at,
        )

    @staticmethod
    def _serialize_filters(filters: TransactionFilters) -> dict:
        data = filters.model_dump(mode="json", exclude_none=True)
        return data

    @staticmethod
    def _apply_spend_semantics(
        filters: TransactionFilters, include_failed: bool
    ) -> TransactionFilters:
        """
        For spending queries (outgoing), exclude failed/pending/reversed by default.
        Callers that already set status keep their intent.
        """
        f = deepcopy(filters)
        if f.direction == TransactionDirection.OUTGOING and f.status is None and not include_failed:
            f.status = TransactionStatus.SUCCESS
        if f.direction == TransactionDirection.INCOMING and f.status is None:
            f.status = [TransactionStatus.SUCCESS, TransactionStatus.REFUNDED]
        return f

    @staticmethod
    def _match_score(query: str, value: str, *, exact_upi: bool) -> float:
        q = query.strip().lower()
        v = value.strip().lower()
        if not q or not v:
            return 0.0
        if exact_upi and q == v:
            return 1.0
        if q == v:
            return 1.0
        if q in v or v in q:
            return 0.85
        q_tokens = set(q.split())
        v_tokens = set(v.split())
        if q_tokens & v_tokens:
            return 0.7
        return 0.0


transaction_service = TransactionService()
