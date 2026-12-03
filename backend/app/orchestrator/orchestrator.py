"""Coordinates agents within a single process (modular monolith)."""

from typing import Any

from app.agents.base import BaseAgent


class Orchestrator:
    def __init__(self) -> None:
        self._agents: dict[str, BaseAgent] = {}

    def register(self, agent: BaseAgent) -> None:
        self._agents[agent.name] = agent

    async def dispatch(self, agent_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        agent = self._agents.get(agent_name)
        if agent is None:
            raise KeyError(f"Unknown agent: {agent_name}")
        return await agent.run(payload)
