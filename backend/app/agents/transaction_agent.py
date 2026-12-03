"""Production Transaction Agent with LLM tool calling."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from typing import Any
from zoneinfo import ZoneInfo

from app.agents.base import BaseAgent
from app.agents.instructions import TRANSACTION_AGENT_INSTRUCTIONS
from app.core.config import settings
from app.core.logging import get_logger, log_operation
from app.integrations.llm import LLMClient, OpenAILLMClient
from app.repositories.session_repository import SessionRepository, session_repository
from app.schemas.chat import (
    AgentErrorInfo,
    Clarification,
    ClarificationOption,
    TransactionAgentPayload,
)
from app.schemas.transaction import (
    AggregateResult,
    CompareResult,
    GroupResult,
    PaginationMeta,
    TransactionOut,
)
from app.tools.base import ToolContext
from app.tools.registry import ToolRegistry
from app.tools.transaction_tools import build_transaction_tool_registry

logger = get_logger(__name__)


class TransactionAgent(BaseAgent):
    name = "transaction_agent"

    def __init__(
        self,
        *,
        llm: LLMClient | None = None,
        tools: ToolRegistry | None = None,
        sessions: SessionRepository | None = None,
        max_rounds: int | None = None,
    ) -> None:
        self._llm = llm or OpenAILLMClient()
        self._tools = tools or build_transaction_tool_registry()
        self._sessions = sessions or session_repository
        self._max_rounds = max_rounds or settings.agent_max_tool_rounds

    async def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        user_id = payload["user_id"]
        timezone_name = payload.get("timezone") or settings.default_timezone
        session_id = payload.get("session_id")
        messages = payload.get("messages") or []
        query = payload.get("query") or self._last_user_text(messages)

        with log_operation(logger, "transaction_agent.run", user_id=user_id, session_id=session_id):
            try:
                state = self._sessions.get_or_create(user_id, session_id)
            except PermissionError:
                return self._error_result(
                    session_id or "",
                    "session_forbidden",
                    "Session does not belong to the authenticated user",
                )

            now_local = self._now(timezone_name)
            system = self._build_system_prompt(timezone_name, now_local, state.last_filters, state.last_counterparty)
            llm_messages: list[dict[str, Any]] = [{"role": "system", "content": system}]
            llm_messages.extend(self._normalize_history(state.messages, messages, query))

            tool_context = ToolContext(
                user_id=user_id,
                timezone=timezone_name,
                session_id=state.session_id,
            )

            collected: dict[str, Any] = {
                "transactions": [],
                "summary": None,
                "groups": None,
                "comparison": None,
                "applied_filters": dict(state.last_filters or {}),
                "date_range": dict(state.last_date_range or {}),
                "transaction_references": [],
                "pagination": None,
                "clarification": None,
                "chart_hint": None,
            }

            try:
                final_text = await self._tool_loop(llm_messages, tool_context, collected)
            except Exception as exc:  # noqa: BLE001
                logger.exception("transaction_agent_failed")
                return self._error_result(
                    state.session_id,
                    "agent_failure",
                    str(exc),
                    retryable=True,
                )

            # Persist conversation context
            state.messages.append({"role": "user", "content": query})
            state.messages.append({"role": "assistant", "content": final_text})
            state.messages = state.messages[-20:]
            state.last_agent = self.name
            if collected.get("applied_filters"):
                state.last_filters = collected["applied_filters"]
            if collected.get("date_range"):
                state.last_date_range = collected["date_range"]
            cp = collected.get("resolved_counterparty")
            if cp:
                state.last_counterparty = cp
            self._sessions.save(state)

            data = self._build_payload(collected)
            return {
                "reply": final_text,
                "session_id": state.session_id,
                "agent": self.name,
                "data": data.model_dump(mode="json") if data else None,
                "error": None,
                "handoff": self._detect_handoff(query, final_text),
            }

    async def _tool_loop(
        self,
        messages: list[dict[str, Any]],
        context: ToolContext,
        collected: dict[str, Any],
    ) -> str:
        tools = self._tools.openai_tools()
        for _round in range(self._max_rounds):
            response = await self._llm.chat(messages=messages, tools=tools, tool_choice="auto")
            tool_calls = response.get("tool_calls") or []
            content = response.get("content")

            if not tool_calls:
                return (content or "").strip() or self._fallback_from_collected(collected)

            assistant_msg: dict[str, Any] = {
                "role": "assistant",
                "content": content,
                "tool_calls": [
                    {
                        "id": call["id"],
                        "type": "function",
                        "function": {
                            "name": call["name"],
                            "arguments": json.dumps(call.get("arguments") or {}),
                        },
                    }
                    for call in tool_calls
                ],
            }
            messages.append(assistant_msg)

            # Parallel execution of independent tool calls
            results = await asyncio.gather(
                *[
                    self._tools.execute(call["name"], call.get("arguments") or {}, context)
                    for call in tool_calls
                ]
            )

            for call, result in zip(tool_calls, results, strict=True):
                self._ingest_tool_result(call["name"], result, collected)
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call["id"],
                        "content": json.dumps(result, default=str),
                    }
                )

        # Force a closing natural-language answer without more tools
        response = await self._llm.chat(messages=messages, tools=None, temperature=0.1)
        return (response.get("content") or "").strip() or self._fallback_from_collected(collected)

    def _ingest_tool_result(self, name: str, result: dict[str, Any], collected: dict[str, Any]) -> None:
        if not result.get("ok"):
            return
        data = result.get("data") or {}

        if name == "search_transactions":
            items = data.get("items") or []
            collected["transactions"] = items
            collected["pagination"] = data.get("pagination")
            if data.get("applied_filters"):
                collected["applied_filters"] = data["applied_filters"]
                self._update_date_range(collected, data["applied_filters"])
            collected["transaction_references"] = [i.get("id") for i in items if i.get("id")]
            collected["chart_hint"] = "table"

        elif name == "get_transaction_details" and data.get("found"):
            txn = data.get("transaction")
            if txn:
                collected["transactions"] = [txn]
                collected["transaction_references"] = [txn.get("id")]
                collected["chart_hint"] = "none"

        elif name == "get_transaction_status" and data.get("found"):
            collected["transaction_references"] = [data.get("id")]

        elif name == "aggregate_transactions":
            collected["summary"] = data
            if data.get("applied_filters"):
                collected["applied_filters"] = data["applied_filters"]
                self._update_date_range(collected, data["applied_filters"])
            refs = data.get("sample_transaction_ids") or []
            collected["transaction_references"] = list(
                dict.fromkeys([*collected.get("transaction_references", []), *refs])
            )
            collected["chart_hint"] = "none"

        elif name == "group_transactions":
            collected["groups"] = data
            if data.get("applied_filters"):
                collected["applied_filters"] = data["applied_filters"]
                self._update_date_range(collected, data["applied_filters"])
            collected["chart_hint"] = "bar"

        elif name == "compare_transactions":
            collected["comparison"] = data
            if data.get("applied_filters"):
                collected["applied_filters"] = data["applied_filters"]
            collected["date_range"] = {
                "period_a_from": data.get("period_a", {}).get("date_from"),
                "period_a_to": data.get("period_a", {}).get("date_to"),
                "period_b_from": data.get("period_b", {}).get("date_from"),
                "period_b_to": data.get("period_b", {}).get("date_to"),
            }
            collected["chart_hint"] = "bar"

        elif name == "resolve_counterparty":
            if data.get("needs_clarification") and data.get("candidates"):
                options = [
                    ClarificationOption(
                        id=str(i),
                        label=f"{c.get('name')} ({c.get('upi_id_masked') or 'no UPI'})",
                    )
                    for i, c in enumerate(data.get("candidates") or [])
                ]
                collected["clarification"] = Clarification(
                    question=f"Which one did you mean by '{data.get('query')}'?",
                    field="counterparty",
                    options=options,
                ).model_dump(mode="json")
            elif data.get("exact_match") and data.get("candidates"):
                collected["resolved_counterparty"] = data["candidates"][0].get("name")

    @staticmethod
    def _update_date_range(collected: dict[str, Any], filters: dict[str, Any]) -> None:
        collected["date_range"] = {
            "from": filters.get("date_from"),
            "to": filters.get("date_to"),
        }

    def _build_payload(self, collected: dict[str, Any]) -> TransactionAgentPayload:
        transactions = []
        for item in collected.get("transactions") or []:
            try:
                transactions.append(TransactionOut.model_validate(item))
            except Exception:  # noqa: BLE001
                continue

        summary = None
        if collected.get("summary"):
            try:
                summary = AggregateResult.model_validate(collected["summary"])
            except Exception:  # noqa: BLE001
                summary = None

        groups = None
        if collected.get("groups"):
            try:
                groups = GroupResult.model_validate(collected["groups"])
            except Exception:  # noqa: BLE001
                groups = None

        comparison = None
        if collected.get("comparison"):
            try:
                comparison = CompareResult.model_validate(collected["comparison"])
            except Exception:  # noqa: BLE001
                comparison = None

        pagination = None
        if collected.get("pagination"):
            try:
                pagination = PaginationMeta.model_validate(collected["pagination"])
            except Exception:  # noqa: BLE001
                pagination = None

        clarification = None
        if collected.get("clarification"):
            try:
                clarification = Clarification.model_validate(collected["clarification"])
            except Exception:  # noqa: BLE001
                clarification = None

        refs = []
        for ref in collected.get("transaction_references") or []:
            if ref:
                refs.append(ref)

        return TransactionAgentPayload(
            transactions=transactions,
            summary=summary,
            groups=groups,
            comparison=comparison,
            applied_filters=collected.get("applied_filters") or {},
            date_range=collected.get("date_range") or {},
            transaction_references=refs,
            pagination=pagination,
            clarification=clarification,
            chart_hint=collected.get("chart_hint"),
        )

    def _build_system_prompt(
        self,
        timezone_name: str,
        now_local: datetime,
        last_filters: dict[str, Any],
        last_counterparty: str | None,
    ) -> str:
        context_bits = [
            f"User timezone: {timezone_name}",
            f"Current local datetime: {now_local.isoformat()}",
        ]
        if last_filters:
            context_bits.append(f"Prior applied filters: {json.dumps(last_filters, default=str)}")
        if last_counterparty:
            context_bits.append(f"Prior counterparty focus: {last_counterparty}")
        return TRANSACTION_AGENT_INSTRUCTIONS + "\n\n" + "\n".join(context_bits)

    @staticmethod
    def _normalize_history(
        stored: list[dict[str, str]],
        incoming: list[dict[str, Any]],
        query: str,
    ) -> list[dict[str, Any]]:
        history: list[dict[str, Any]] = []
        for msg in stored[-10:]:
            history.append({"role": msg["role"], "content": msg["content"]})
        if incoming:
            for msg in incoming:
                role = msg.get("role") if isinstance(msg, dict) else getattr(msg, "role", None)
                content = msg.get("content") if isinstance(msg, dict) else getattr(msg, "content", None)
                if role in {"user", "assistant"} and content:
                    # Avoid duplicating the latest user turn if already in stored
                    history.append({"role": role, "content": content})
        elif query:
            history.append({"role": "user", "content": query})

        # Ensure the latest query is present once at the end
        if not history or history[-1].get("content") != query:
            if query:
                history.append({"role": "user", "content": query})
        return history[-12:]

    @staticmethod
    def _last_user_text(messages: list[Any]) -> str:
        for msg in reversed(messages or []):
            role = msg.get("role") if isinstance(msg, dict) else getattr(msg, "role", None)
            content = msg.get("content") if isinstance(msg, dict) else getattr(msg, "content", None)
            if role == "user" and content:
                return str(content)
        return ""

    @staticmethod
    def _now(timezone_name: str) -> datetime:
        try:
            tz = ZoneInfo(timezone_name)
        except Exception:  # noqa: BLE001
            tz = ZoneInfo("Asia/Kolkata")
        return datetime.now(timezone.utc).astimezone(tz)

    @staticmethod
    def _fallback_from_collected(collected: dict[str, Any]) -> str:
        if collected.get("summary"):
            metrics = collected["summary"].get("metrics") or {}
            return f"Here are the computed metrics: {metrics}"
        if collected.get("transactions"):
            return f"Found {len(collected['transactions'])} transaction(s)."
        if collected.get("clarification"):
            return collected["clarification"].get("question") or "Could you clarify?"
        return "I could not find matching transactions."

    @staticmethod
    def _detect_handoff(query: str, reply: str) -> str | None:
        q = query.lower()
        if any(k in q for k in ("refund", "वापस", "refund karo")):
            return "refund_agent"
        if any(k in q for k in ("dispute", "chargeback", "fraud")):
            return "dispute_agent"
        if any(k in q for k in ("send money", "pay ", "transfer to", "bhej do", "paise bhejo")):
            # Only hand off when clearly an execution request, not history
            if any(k in q for k in ("how much", "kitna", "history", "last", "show", "status")):
                return None
            return "payment_agent"
        return None

    @staticmethod
    def _error_result(
        session_id: str,
        code: str,
        message: str,
        *,
        retryable: bool = False,
    ) -> dict[str, Any]:
        return {
            "reply": "Sorry — I hit a problem while looking up your transactions. Please try again.",
            "session_id": session_id,
            "agent": "transaction_agent",
            "data": None,
            "error": AgentErrorInfo(code=code, message=message, retryable=retryable).model_dump(),
            "handoff": None,
        }
