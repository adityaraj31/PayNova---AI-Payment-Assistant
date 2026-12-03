"""Shared API / agent schemas."""

from pydantic import BaseModel, Field


class Message(BaseModel):
    role: str = Field(..., description="user | assistant | system")
    content: str
