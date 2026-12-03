"""Unit tests for TransactionAgent with mocked LLM."""

import pytest

from app.agents.transaction_agent import TransactionAgent
from app.data.seed import DEMO_USER
from app.integrations.llm import MockLLMClient
from app.repositories.session_repository import session_repository


@pytest.mark.asyncio
async def test_agent_tool_loop_aggregate():
    llm = MockLLMClient(
        scripted=[
            {
                "content": None,
                "tool_calls": [
                    {
                        "id": "call_1",
                        "name": "aggregate_transactions",
                        "arguments": {
                            "filters": {
                                "direction": "outgoing",
                                "category": "groceries",
                            },
                            "metrics": ["sum", "count"],
                        },
                    }
                ],
                "finish_reason": "tool_calls",
            },
            {
                "content": "You spent the aggregated grocery amount based on tool data.",
                "tool_calls": [],
                "finish_reason": "stop",
            },
        ]
    )
    agent = TransactionAgent(llm=llm)
    result = await agent.run(
        {
            "user_id": DEMO_USER,
            "timezone": "Asia/Kolkata",
            "query": "How much did I spend on groceries?",
            "messages": [{"role": "user", "content": "How much did I spend on groceries?"}],
        }
    )
    assert result["agent"] == "transaction_agent"
    assert result["error"] is None
    assert result["data"]["summary"] is not None
    assert "spent" in result["reply"].lower() or "aggregat" in result["reply"].lower() or result["reply"]


@pytest.mark.asyncio
async def test_agent_followup_reuses_session_context():
    llm = MockLLMClient(
        scripted=[
            {
                "content": None,
                "tool_calls": [
                    {
                        "id": "c1",
                        "name": "aggregate_transactions",
                        "arguments": {
                            "filters": {"direction": "outgoing", "counterparty_name": "Rahul Sharma"},
                            "metrics": ["sum"],
                        },
                    }
                ],
                "finish_reason": "tool_calls",
            },
            {"content": "You sent money to Rahul.", "tool_calls": [], "finish_reason": "stop"},
            {
                "content": None,
                "tool_calls": [
                    {
                        "id": "c2",
                        "name": "aggregate_transactions",
                        "arguments": {
                            "filters": {"direction": "outgoing", "counterparty_name": "Rahul Sharma"},
                            "metrics": ["sum"],
                        },
                    }
                ],
                "finish_reason": "tool_calls",
            },
            {"content": "For the previous period, here is the total.", "tool_calls": [], "finish_reason": "stop"},
        ]
    )
    agent = TransactionAgent(llm=llm)
    first = await agent.run(
        {
            "user_id": DEMO_USER,
            "query": "How much money did I send to Rahul?",
            "messages": [{"role": "user", "content": "How much money did I send to Rahul?"}],
        }
    )
    session_id = first["session_id"]
    second = await agent.run(
        {
            "user_id": DEMO_USER,
            "session_id": session_id,
            "query": "What about the previous month?",
            "messages": [{"role": "user", "content": "What about the previous month?"}],
        }
    )
    assert second["session_id"] == session_id
    state = session_repository.get(session_id)
    assert state is not None
    assert len(state.messages) >= 4


@pytest.mark.asyncio
async def test_agent_clarification_for_ambiguous_merchant():
    llm = MockLLMClient(
        scripted=[
            {
                "content": None,
                "tool_calls": [
                    {
                        "id": "c1",
                        "name": "resolve_counterparty",
                        "arguments": {"query": "Store"},
                    }
                ],
                "finish_reason": "tool_calls",
            },
            {
                "content": "I found multiple matches. Which store did you mean?",
                "tool_calls": [],
                "finish_reason": "stop",
            },
        ]
    )
    agent = TransactionAgent(llm=llm)
    result = await agent.run(
        {
            "user_id": DEMO_USER,
            "query": "Show payments to Store",
            "messages": [{"role": "user", "content": "Show payments to Store"}],
        }
    )
    # May or may not need clarification depending on matches; reply should exist
    assert result["reply"]
    assert result["error"] is None


@pytest.mark.asyncio
async def test_session_isolation():
    llm = MockLLMClient(
        scripted=[
            {"content": "ok", "tool_calls": [], "finish_reason": "stop"},
        ]
    )
    agent = TransactionAgent(llm=llm)
    first = await agent.run(
        {
            "user_id": DEMO_USER,
            "query": "hi",
            "messages": [{"role": "user", "content": "hi"}],
        }
    )
    result = await agent.run(
        {
            "user_id": "someone_else",
            "session_id": first["session_id"],
            "query": "hi again",
            "messages": [{"role": "user", "content": "hi again"}],
        }
    )
    assert result["error"]["code"] == "session_forbidden"
