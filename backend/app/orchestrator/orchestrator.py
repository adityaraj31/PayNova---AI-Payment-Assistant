"""Coordinates agents within a single process (modular monolith)."""

from __future__ import annotations

import json
from typing import Any

from app.agents.base import BaseAgent
from app.agents.instructions import ORCHESTRATOR_ROUTE_INSTRUCTIONS
from app.core.logging import get_logger
from app.integrations.llm import LLMClient

logger = get_logger(__name__)


class Orchestrator:
    def __init__(self, llm: LLMClient | None = None) -> None:
        self._agents: dict[str, BaseAgent] = {}
        self._llm = llm
        self._agent_descriptions: dict[str, str] = {}

    def register(self, agent: BaseAgent, *, description: str | None = None) -> None:
        self._agents[agent.name] = agent
        if description:
            self._agent_descriptions[agent.name] = description

    def get_agent(self, name: str) -> BaseAgent | None:
        return self._agents.get(name)

    @property
    def agent_names(self) -> list[str]:
        return list(self._agents.keys())

    async def dispatch(self, agent_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        agent = self._agents.get(agent_name)
        if agent is None:
            raise KeyError(f"Unknown agent: {agent_name}")
        return await agent.run(payload)

    async def handle(self, payload: dict[str, Any]) -> dict[str, Any]:
        """
        Route a chat payload to the appropriate agent.

        Prefer session continuity (last_agent) when available. Otherwise use LLM
        routing when configured; fall back to transaction_agent when registered.
        """
        preferred = payload.get("preferred_agent")
        last_agent = payload.get("last_agent")
        query = payload.get("query") or ""

        agent_name = await self._resolve_agent(query, preferred=preferred, last_agent=last_agent)
        if agent_name not in self._agents:
            return {
                "reply": (
                    f"I understood this as a '{agent_name}' request, but that agent "
                    "is not available yet. I can help with transaction history lookups."
                ),
                "session_id": payload.get("session_id"),
                "agent": None,
                "data": None,
                "error": None,
                "handoff": agent_name,
            }

        result = await self.dispatch(agent_name, payload)
        return result

    async def _resolve_agent(
        self,
        query: str,
        *,
        preferred: str | None,
        last_agent: str | None,
    ) -> str:
        if preferred and preferred in self._agents:
            return preferred

        # Continuity for short follow-ups without an extra LLM hop when possible
        if last_agent and last_agent in self._agents and self._looks_like_followup(query):
            return last_agent

        if self._llm is not None and len(self._agents) > 1:
            routed = await self._llm_route(query)
            if routed:
                return routed

        if "transaction_agent" in self._agents:
            # Single-agent or default path — no unnecessary LLM routing call
            if self._clearly_other_domain(query):
                if "refund" in query.lower():
                    return "refund_agent"
                if "dispute" in query.lower() or "chargeback" in query.lower():
                    return "dispute_agent"
                if any(k in query.lower() for k in ("send money", "pay to", "bhej do", "paise bhejo")):
                    return "payment_agent"
            return "transaction_agent"

        # Fallback to first registered agent
        return next(iter(self._agents))

    async def _llm_route(self, query: str) -> str | None:
        assert self._llm is not None
        catalog = {
            name: self._agent_descriptions.get(name, name) for name in self._agents
        }
        messages = [
            {"role": "system", "content": ORCHESTRATOR_ROUTE_INSTRUCTIONS},
            {
                "role": "user",
                "content": json.dumps({"query": query, "available_agents": catalog}),
            },
        ]
        try:
            response = await self._llm.chat(messages=messages, tools=None, temperature=0)
            content = (response.get("content") or "").strip()
            start = content.find("{")
            end = content.rfind("}")
            if start >= 0 and end > start:
                data = json.loads(content[start : end + 1])
                agent = data.get("agent")
                if isinstance(agent, str):
                    return agent
        except Exception:  # noqa: BLE001
            logger.exception("orchestrator_route_failed")
        return None

    @staticmethod
    def _looks_like_followup(query: str) -> bool:
        q = query.strip().lower()
        if len(q.split()) <= 8:
            cues = (
                "what about",
                "previous",
                "last month",
                "and before",
                "same for",
                "uske pehle",
                "pichle",
                "aur",
                "that person",
                "this person",
                "same merchant",
            )
            return any(c in q for c in cues)
        return False

    @staticmethod
    def _clearly_other_domain(query: str) -> bool:
        q = query.lower()
        history_cues = ("how much", "kitna", "show", "history", "status", "last", "failed", "spent", "kharch")
        if any(c in q for c in history_cues):
            return False
        return any(
            c in q
            for c in (
                "refund",
                "dispute",
                "chargeback",
                "send money",
                "pay to",
                "bhej do",
                "paise bhejo",
            )
        )
