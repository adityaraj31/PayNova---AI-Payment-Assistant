"""Shared API / agent schemas."""

from pydantic import BaseModel, Field


class Message(BaseModel):
    role: str = Field(..., description="user | assistant | system")
    content: str


class ChatRequest(BaseModel):
    messages: list[Message]
    session_id: str | None = None


class ChatResponse(BaseModel):
    reply: str
    session_id: str | None = None
