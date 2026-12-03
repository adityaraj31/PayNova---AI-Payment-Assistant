"""Seed demo transactions for local development and tests."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID

from app.models.enums import (
    PaymentMethod,
    TransactionCategory,
    TransactionDirection,
    TransactionStatus,
)
from app.models.transaction import Transaction
from app.repositories.transaction_repository import transaction_repository

DEMO_USER = "user_demo_001"
OTHER_USER = "user_demo_002"


def _dt(days_ago: int, hour: int = 12, minute: int = 0) -> datetime:
    base = datetime.now(timezone.utc).replace(second=0, microsecond=0)
    return base - timedelta(days=days_ago, hours=0) + timedelta(hours=hour - 12, minutes=minute)


def build_seed_transactions() -> list[Transaction]:
    """Realistic INR/UPI sample set spanning current and previous months."""
    rows: list[tuple] = [
        # id, user, amount, status, direction, category, method, merchant, counterparty, upi, ref, desc, days_ago
        ("11111111-1111-1111-1111-111111111101", DEMO_USER, "450.00", "success", "outgoing", "groceries", "upi", "Sharma Store", None, "sharmastore@upi", "REF1001", "Weekly groceries", 2),
        ("11111111-1111-1111-1111-111111111102", DEMO_USER, "1200.00", "success", "outgoing", "groceries", "upi", "Sharma Store", None, "sharmastore@upi", "REF1002", "Monthly staples", 35),
        ("11111111-1111-1111-1111-111111111103", DEMO_USER, "800.00", "success", "outgoing", "groceries", "upi", "BigBasket", None, "bigbasket@upi", "REF1003", "Groceries", 10),
        ("11111111-1111-1111-1111-111111111104", DEMO_USER, "500.00", "success", "outgoing", "transfer", "upi", None, "Rahul Sharma", "rahulsharma@oksbi", "REF1004", "Sent to Rahul", 5),
        ("11111111-1111-1111-1111-111111111105", DEMO_USER, "1500.00", "success", "outgoing", "transfer", "upi", None, "Rahul Sharma", "rahulsharma@oksbi", "REF1005", "Rent share", 40),
        ("11111111-1111-1111-1111-111111111106", DEMO_USER, "250.00", "success", "outgoing", "food", "upi", "Swiggy", None, "swiggy@upi", "REF1006", "Dinner", 1),
        ("11111111-1111-1111-1111-111111111107", DEMO_USER, "250.00", "failed", "outgoing", "food", "upi", "Swiggy", None, "swiggy@upi", "REF1007", "Dinner retry failed", 1),
        ("11111111-1111-1111-1111-111111111108", DEMO_USER, "250.00", "success", "outgoing", "food", "upi", "Swiggy", None, "swiggy@upi", "REF1008", "Dinner retry success", 1),
        ("11111111-1111-1111-1111-111111111109", DEMO_USER, "999.00", "pending", "outgoing", "shopping", "card", "Amazon", None, None, "REF1009", "Pending order", 0),
        ("11111111-1111-1111-1111-111111111110", DEMO_USER, "2000.00", "success", "incoming", "transfer", "upi", None, "Priya Patel", "priya@oksbi", "REF1010", "Received from Priya", 3),
        ("11111111-1111-1111-1111-111111111111", DEMO_USER, "750.00", "failed", "outgoing", "travel", "upi", "IRCTC", None, "irctc@upi", "REF1011", "Train booking failed", 7),
        ("11111111-1111-1111-1111-111111111112", DEMO_USER, "3200.00", "success", "outgoing", "travel", "upi", "IRCTC", None, "irctc@upi", "REF1012", "Train tickets", 20),
        ("11111111-1111-1111-1111-111111111113", DEMO_USER, "149.00", "success", "outgoing", "entertainment", "upi", "Netflix", None, "netflix@upi", "REF1013", "Subscription", 8),
        ("11111111-1111-1111-1111-111111111114", DEMO_USER, "149.00", "success", "outgoing", "entertainment", "upi", "Netflix", None, "netflix@upi", "REF1014", "Subscription", 38),
        ("11111111-1111-1111-1111-111111111115", DEMO_USER, "600.00", "refunded", "incoming", "shopping", "upi", "Flipkart", None, "flipkart@upi", "REF1015", "Refund credited", 12),
        ("11111111-1111-1111-1111-111111111116", DEMO_USER, "600.00", "reversed", "outgoing", "shopping", "upi", "Flipkart", None, "flipkart@upi", "REF1016", "Order reversed", 15),
        ("11111111-1111-1111-1111-111111111117", DEMO_USER, "85.00", "success", "outgoing", "utilities", "upi", "BESCOM", None, "bescom@upi", "REF1017", "Electricity", 4),
        ("11111111-1111-1111-1111-111111111118", DEMO_USER, "85.00", "success", "outgoing", "utilities", "upi", "BESCOM", None, "bescom@upi", "REF1018", "Electricity previous", 34),
        ("11111111-1111-1111-1111-111111111119", DEMO_USER, "1800.00", "success", "outgoing", "health", "card", "Apollo Pharmacy", None, None, "REF1019", "Medicines", 6),
        ("11111111-1111-1111-1111-111111111120", DEMO_USER, "50.00", "success", "outgoing", "food", "upi", "Tea Stall", None, "teastall@upi", "REF1020", "Chai", 0),
        # Other user's private transactions (isolation tests)
        ("22222222-2222-2222-2222-222222222201", OTHER_USER, "99999.00", "success", "outgoing", "transfer", "upi", None, "Secret Person", "secret@upi", "REF9001", "Should never leak", 1),
        ("22222222-2222-2222-2222-222222222202", OTHER_USER, "10.00", "success", "outgoing", "food", "upi", "Other Cafe", None, "othercafe@upi", "REF9002", "Other user spend", 2),
    ]

    txns: list[Transaction] = []
    for row in rows:
        tid, user, amount, status, direction, category, method, merchant, counterparty, upi, ref, desc, days = row
        created = _dt(days)
        txns.append(
            Transaction(
                id=UUID(tid),
                user_id=user,
                amount=Decimal(amount),
                currency="INR",
                status=TransactionStatus(status),
                direction=TransactionDirection(direction),
                category=TransactionCategory(category),
                payment_method=PaymentMethod(method),
                merchant_name=merchant,
                counterparty_name=counterparty,
                upi_id=upi,
                reference_number=ref,
                description=desc,
                created_at=created,
                updated_at=created,
            )
        )
    return txns


def seed_transactions(*, reset: bool = True) -> int:
    if reset:
        transaction_repository.clear()
    txns = build_seed_transactions()
    transaction_repository.seed(txns)
    return len(txns)
