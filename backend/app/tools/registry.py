"""Tool registry for agent function calling."""

from __future__ import annotations

from typing import Any

from app.tools.base import BaseTool, ToolContext


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool | None:
        return self._tools.get(name)

    def openai_tools(self) -> list[dict[str, Any]]:
        return [tool.openai_schema() for tool in self._tools.values()]

    async def execute(self, name: str, arguments: dict[str, Any], context: ToolContext) -> dict[str, Any]:
        tool = self._tools.get(name)
        if tool is None:
            return {
                "ok": False,
                "error": {"code": "unknown_tool", "message": f"Tool not allowed: {name}"},
            }
        return await tool.run(arguments, context)

    @property
    def names(self) -> list[str]:
        return list(self._tools.keys())
