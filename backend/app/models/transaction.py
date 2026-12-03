"""Transaction domain model."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    PaymentMethod,
    TransactionCategory,
    TransactionDirection,
    TransactionStatus,
)


class Transaction(BaseModel):
    """Canonical transaction entity owned by a single user."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: str
    amount: Decimal = Field(..., ge=0)
    currency: str = "INR"
    status: TransactionStatus
    direction: TransactionDirection
    category: TransactionCategory
    payment_method: PaymentMethod
    merchant_name: str | None = None
    counterparty_name: str | None = None
    upi_id: str | None = None
    reference_number: str
    description: str | None = None
    created_at: datetime
    updated_at: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)

    @property
    def is_spending(self) -> bool:
        """Successful outgoing payments count toward spending."""
        return (
            self.direction == TransactionDirection.OUTGOING
            and self.status == TransactionStatus.SUCCESS
        )

    @property
    def is_received(self) -> bool:
        """Successful incoming payments (includes refunds credited)."""
        return (
            self.direction == TransactionDirection.INCOMING
            and self.status in {TransactionStatus.SUCCESS, TransactionStatus.REFUNDED}
        )
