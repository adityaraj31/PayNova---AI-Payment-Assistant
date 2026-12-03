"""In-memory transaction store (swap for DB later)."""

from datetime import datetime, timezone
from decimal import Decimal

from app.schemas.transaction import (
    PaymentMethod,
    Transaction,
    TransactionStatus,
)

_SEED: list[Transaction] = [
    Transaction(
        transaction_id="txn_001",
        user_id="usr_001",
        merchant_id="mrc_001",
        amount=Decimal("499.00"),
        amount_minor=49900,
        status=TransactionStatus.COMPLETED,
        payment_method=PaymentMethod.UPI,
        timestamp=datetime(2026, 11, 28, 10, 15, 0, tzinfo=timezone.utc),
    ),
    Transaction(
        transaction_id="txn_002",
        user_id="usr_001",
        merchant_id="mrc_002",
        amount=Decimal("1299.50"),
        amount_minor=129950,
        status=TransactionStatus.PENDING,
        payment_method=PaymentMethod.CARD,
        timestamp=datetime(2026, 12, 1, 14, 30, 0, tzinfo=timezone.utc),
    ),
    Transaction(
        transaction_id="txn_003",
        user_id="usr_002",
        merchant_id="mrc_001",
        amount=Decimal("75.00"),
        amount_minor=7500,
        status=TransactionStatus.FAILED,
        payment_method=PaymentMethod.WALLET,
        timestamp=datetime(2026, 12, 2, 9, 5, 0, tzinfo=timezone.utc),
    ),
    Transaction(
        transaction_id="txn_004",
        user_id="usr_002",
        merchant_id="mrc_003",
        amount=Decimal("2500.00"),
        amount_minor=250000,
        status=TransactionStatus.REFUNDED,
        payment_method=PaymentMethod.NETBANKING,
        timestamp=datetime(2026, 12, 3, 18, 45, 0, tzinfo=timezone.utc),
    ),
]


class TransactionRepository:
    def __init__(self, records: list[Transaction] | None = None) -> None:
        self._items = list(records if records is not None else _SEED)

    def list(
        self,
        *,
        user_id: str | None = None,
        merchant_id: str | None = None,
        status: TransactionStatus | None = None,
    ) -> list[Transaction]:
        results = self._items
        if user_id is not None:
            results = [t for t in results if t.user_id == user_id]
        if merchant_id is not None:
            results = [t for t in results if t.merchant_id == merchant_id]
        if status is not None:
            results = [t for t in results if t.status == status]
        return sorted(results, key=lambda t: t.timestamp, reverse=True)

    def get_by_id(self, transaction_id: str) -> Transaction | None:
        for txn in self._items:
            if txn.transaction_id == transaction_id:
                return txn
        return None


transaction_repository = TransactionRepository()
