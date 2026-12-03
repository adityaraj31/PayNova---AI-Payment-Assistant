"""In-memory conversation session store for follow-up context."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


@dataclass
class SessionState:
    session_id: str
    user_id: str
    messages: list[dict[str, str]] = field(default_factory=list)
    last_agent: str | None = None
    last_filters: dict[str, Any] = field(default_factory=dict)
    last_date_range: dict[str, Any] = field(default_factory=dict)
    last_counterparty: str | None = None
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class SessionRepository:
    def __init__(self) -> None:
        self._sessions: dict[str, SessionState] = {}

    def clear(self) -> None:
        self._sessions.clear()

    def get(self, session_id: str) -> SessionState | None:
        return self._sessions.get(session_id)

    def get_or_create(self, user_id: str, session_id: str | None = None) -> SessionState:
        if session_id and session_id in self._sessions:
            state = self._sessions[session_id]
            if state.user_id != user_id:
                raise PermissionError("Session does not belong to authenticated user")
            return state
        new_id = session_id or str(uuid4())
        state = SessionState(session_id=new_id, user_id=user_id)
        self._sessions[new_id] = state
        return state

    def save(self, state: SessionState) -> None:
        state.updated_at = datetime.now(timezone.utc)
        self._sessions[state.session_id] = state


session_repository = SessionRepository()
