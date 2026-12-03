"""Domain enums for PayNova transactions."""

from enum import StrEnum


class TransactionStatus(StrEnum):
    SUCCESS = "success"
    PENDING = "pending"
    FAILED = "failed"
    REVERSED = "reversed"
    REFUNDED = "refunded"


class TransactionDirection(StrEnum):
    OUTGOING = "outgoing"
    INCOMING = "incoming"


class TransactionCategory(StrEnum):
    GROCERIES = "groceries"
    FOOD = "food"
    TRAVEL = "travel"
    SHOPPING = "shopping"
    UTILITIES = "utilities"
    ENTERTAINMENT = "entertainment"
    TRANSFER = "transfer"
    HEALTH = "health"
    EDUCATION = "education"
    OTHER = "other"


class PaymentMethod(StrEnum):
    UPI = "upi"
    CARD = "card"
    NETBANKING = "netbanking"
    WALLET = "wallet"
    IMPS = "imps"
    NEFT = "neft"


class AggregationMetric(StrEnum):
    SUM = "sum"
    AVG = "avg"
    COUNT = "count"
    MIN = "min"
    MAX = "max"


class GroupByPeriod(StrEnum):
    DAY = "day"
    WEEK = "week"
    MONTH = "month"
    MERCHANT = "merchant"
    CATEGORY = "category"
    PAYMENT_METHOD = "payment_method"
    STATUS = "status"
    COUNTERPARTY = "counterparty"


class SortField(StrEnum):
    AMOUNT = "amount"
    CREATED_AT = "created_at"


class SortOrder(StrEnum):
    ASC = "asc"
    DESC = "desc"
