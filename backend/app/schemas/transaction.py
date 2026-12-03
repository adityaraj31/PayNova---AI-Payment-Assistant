"""Transaction schemas — PK: transaction_id; FKs: user_id, merchant_id."""

from datetime import datetime
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class TransactionStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    REFUNDED = "refunded"


class PaymentMethod(str, Enum):
    CARD = "card"
    UPI = "upi"
    NETBANKING = "netbanking"
    WALLET = "wallet"
    BANK_TRANSFER = "bank_transfer"


class TransactionBase(BaseModel):
    user_id: str = Field(..., description="Foreign key → user")
    merchant_id: str = Field(..., description="Foreign key → merchant")
    amount: Decimal = Field(..., ge=0, decimal_places=2, description="Amount in major units")
    amount_minor: int = Field(..., ge=0, description="Amount in minor units (e.g. cents/paise)")
    status: TransactionStatus
    payment_method: PaymentMethod
    timestamp: datetime


class TransactionCreate(TransactionBase):
    """Payload for creating a transaction (ID assigned by the system)."""


class Transaction(TransactionBase):
    """Full transaction record."""

    model_config = ConfigDict(from_attributes=True)

    transaction_id: str = Field(..., description="Primary key")


class TransactionResponse(Transaction):
    """API response for a single transaction."""


class TransactionListResponse(BaseModel):
    items: list[TransactionResponse]
    total: int
