"""Unit tests for transaction tools including security guards."""

import pytest

from app.data.seed import DEMO_USER, OTHER_USER
from app.tools.base import ToolContext
from app.tools.transaction_tools import build_transaction_tool_registry


@pytest.fixture
def registry():
    return build_transaction_tool_registry()


@pytest.mark.asyncio
async def test_tool_strips_llm_user_id(registry):
    ctx = ToolContext(user_id=DEMO_USER)
    result = await registry.execute(
        "search_transactions",
        {"user_id": OTHER_USER, "filters": {"upi_id": "secret@upi"}, "limit": 10},
        ctx,
    )
    assert result["ok"] is True
    # Demo user cannot see other user's UPI
    assert result["data"]["pagination"]["total"] == 0


@pytest.mark.asyncio
async def test_unknown_tool_rejected(registry):
    ctx = ToolContext(user_id=DEMO_USER)
    result = await registry.execute("drop_database", {}, ctx)
    assert result["ok"] is False
    assert result["error"]["code"] == "unknown_tool"


@pytest.mark.asyncio
async def test_invalid_arguments(registry):
    ctx = ToolContext(user_id=DEMO_USER)
    result = await registry.execute(
        "aggregate_transactions",
        {"metrics": ["not_a_metric"]},
        ctx,
    )
    assert result["ok"] is False
    assert result["error"]["code"] == "invalid_arguments"


@pytest.mark.asyncio
async def test_aggregate_tool(registry):
    ctx = ToolContext(user_id=DEMO_USER)
    result = await registry.execute(
        "aggregate_transactions",
        {
            "filters": {"direction": "outgoing", "category": "groceries"},
            "metrics": ["sum", "count"],
        },
        ctx,
    )
    assert result["ok"] is True
    assert result["data"]["metrics"]["count"] >= 1


@pytest.mark.asyncio
async def test_get_details_cross_user(registry):
    ctx = ToolContext(user_id=DEMO_USER)
    result = await registry.execute(
        "get_transaction_details",
        {"transaction_id": "22222222-2222-2222-2222-222222222201"},
        ctx,
    )
    assert result["ok"] is True
    assert result["data"]["found"] is False
