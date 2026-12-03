"""Base agent interface for PayNova agents."""

from abc import ABC, abstractmethod
from typing import Any


class BaseAgent(ABC):
    """Independent agent module within the modular monolith."""

    name: str = "base"

    @abstractmethod
    async def run(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Execute the agent and return a structured result."""
