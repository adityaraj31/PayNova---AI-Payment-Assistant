"""Chat and agent response schemas."""

from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import Message
from app.schemas.transaction import (
    AggregateResult,
    CompareResult,
    GroupResult,
    PaginationMeta,
    TransactionOut,
)


class ChatRequest(BaseModel):
    messages: list[Message]
    session_id: str | None = None
    timezone: str = Field(default="Asia/Kolkata", description="IANA timezone for relative dates")


class ClarificationOption(BaseModel):
    id: str
    label: str


class Clarification(BaseModel):
    question: str
    field: str
    options: list[ClarificationOption] = Field(default_factory=list)


class AgentErrorInfo(BaseModel):
    code: str
    message: str
    retryable: bool = False


class TransactionAgentPayload(BaseModel):
    """Structured payload for transaction cards, tables, and charts."""

    transactions: list[TransactionOut] = Field(default_factory=list)
    summary: AggregateResult | None = None
    groups: GroupResult | None = None
    comparison: CompareResult | None = None
    applied_filters: dict[str, Any] = Field(default_factory=dict)
    date_range: dict[str, str | None] = Field(default_factory=dict)
    transaction_references: list[UUID] = Field(default_factory=list)
    pagination: PaginationMeta | None = None
    clarification: Clarification | None = None
    chart_hint: str | None = Field(
        default=None,
        description="Suggested visualization: table | bar | line | none",
    )


class ChatResponse(BaseModel):
    reply: str
    session_id: str
    agent: str | None = None
    data: TransactionAgentPayload | None = None
    error: AgentErrorInfo | None = None
    handoff: str | None = Field(
        default=None,
        description="Suggested agent name when query is out of scope",
    )
