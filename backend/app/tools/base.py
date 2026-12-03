"""Typed tool abstractions for agent function calling."""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from typing import Any

from pydantic import BaseModel, ValidationError

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class ToolContext(BaseModel):
    """Server-side context injected into every tool call — never from the LLM."""

    user_id: str
    timezone: str = "Asia/Kolkata"
    session_id: str | None = None


class BaseTool(ABC):
    name: str
    description: str
    parameters_model: type[BaseModel]

    @abstractmethod
    async def execute(self, params: BaseModel, context: ToolContext) -> dict[str, Any]:
        raise NotImplementedError

    def openai_schema(self) -> dict[str, Any]:
        schema = self.parameters_model.model_json_schema()
        # Remove title noise for cleaner tool defs
        schema.pop("title", None)
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": schema,
            },
        }

    async def run(self, raw_args: dict[str, Any], context: ToolContext) -> dict[str, Any]:
        # Strip any attempted user_id injection from the model
        raw_args = {k: v for k, v in raw_args.items() if k not in {"user_id", "userId"}}
        try:
            params = self.parameters_model.model_validate(raw_args)
        except ValidationError as exc:
            return {
                "ok": False,
                "error": {
                    "code": "invalid_arguments",
                    "message": exc.errors(),
                },
            }

        try:
            result = await asyncio.wait_for(
                self.execute(params, context),
                timeout=settings.agent_tool_timeout_seconds,
            )
            return {"ok": True, "data": result}
        except TimeoutError:
            logger.error("tool_timeout name=%s user_id=%s", self.name, context.user_id)
            return {
                "ok": False,
                "error": {"code": "timeout", "message": f"Tool {self.name} timed out", "retryable": True},
            }
        except Exception as exc:  # noqa: BLE001 — surfaced to agent as structured error
            logger.exception("tool_error name=%s", self.name)
            return {
                "ok": False,
                "error": {"code": "tool_failure", "message": str(exc), "retryable": True},
            }


ToolHandler = Callable[[dict[str, Any], ToolContext], Awaitable[dict[str, Any]]]
