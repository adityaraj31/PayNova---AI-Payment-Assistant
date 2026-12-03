"""Chat facade — wires auth identity, sessions, and orchestrator."""

from __future__ import annotations

from typing import Any

from app.core.security import AuthenticatedUser
from app.orchestrator.orchestrator import Orchestrator
from app.repositories.session_repository import SessionRepository, session_repository
from app.schemas.chat import ChatRequest, ChatResponse, TransactionAgentPayload, AgentErrorInfo
from app.schemas.common import Message


class ChatService:
    def __init__(
        self,
        orchestrator: Orchestrator,
        sessions: SessionRepository | None = None,
    ) -> None:
        self._orchestrator = orchestrator
        self._sessions = sessions or session_repository

    async def chat(self, user: AuthenticatedUser, request: ChatRequest) -> ChatResponse:
        query = self._latest_user_message(request.messages)
        last_agent = None
        if request.session_id:
            existing = self._sessions.get(request.session_id)
            if existing and existing.user_id == user.user_id:
                last_agent = existing.last_agent

        timezone = request.timezone or user.timezone
        payload: dict[str, Any] = {
            "user_id": user.user_id,  # server-injected only
            "timezone": timezone,
            "session_id": request.session_id,
            "messages": [m.model_dump() for m in request.messages],
            "query": query,
            "last_agent": last_agent,
        }

        result = await self._orchestrator.handle(payload)
        data = None
        if result.get("data"):
            try:
                data = TransactionAgentPayload.model_validate(result["data"])
            except Exception:  # noqa: BLE001
                data = None

        error = None
        if result.get("error"):
            try:
                error = AgentErrorInfo.model_validate(result["error"])
            except Exception:  # noqa: BLE001
                error = AgentErrorInfo(code="unknown", message=str(result["error"]))

        return ChatResponse(
            reply=result.get("reply") or "",
            session_id=result.get("session_id") or request.session_id or "",
            agent=result.get("agent"),
            data=data,
            error=error,
            handoff=result.get("handoff"),
        )

    @staticmethod
    def _latest_user_message(messages: list[Message]) -> str:
        for msg in reversed(messages):
            if msg.role == "user":
                return msg.content
        return ""
