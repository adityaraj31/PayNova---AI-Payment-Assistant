"""End-to-end agent flows with scripted LLM tool plans."""

import pytest

from app.agents.transaction_agent import TransactionAgent
from app.data.seed import DEMO_USER, OTHER_USER
from app.integrations.llm import MockLLMClient
from app.orchestrator.orchestrator import Orchestrator


@pytest.mark.asyncio
async def test_e2e_compare_months():
    llm = MockLLMClient(
        scripted=[
            {
                "content": None,
                "tool_calls": [
                    {
                        "id": "c1",
                        "name": "compare_transactions",
                        "arguments": {
                            "filters": {"direction": "outgoing"},
                            "period_a_from": "2026-12-01T00:00:00+05:30",
                            "period_a_to": "2026-12-04T23:59:59+05:30",
                            "period_b_from": "2026-11-01T00:00:00+05:30",
                            "period_b_to": "2026-11-30T23:59:59+05:30",
                            "metrics": ["sum", "count"],
                        },
                    }
                ],
                "finish_reason": "tool_calls",
            },
            {
                "content": "This month vs last month comparison is ready.",
                "tool_calls": [],
                "finish_reason": "stop",
            },
        ]
    )
    orch = Orchestrator()
    orch.register(TransactionAgent(llm=llm))
    result = await orch.handle(
        {
            "user_id": DEMO_USER,
            "query": "Compare my spending this month with last month.",
            "messages": [
                {"role": "user", "content": "Compare my spending this month with last month."}
            ],
            "timezone": "Asia/Kolkata",
        }
    )
    assert result["data"]["comparison"] is not None
    assert result["data"]["chart_hint"] == "bar"


@pytest.mark.asyncio
async def test_e2e_parallel_tool_calls():
    llm = MockLLMClient(
        scripted=[
            {
                "content": None,
                "tool_calls": [
                    {
                        "id": "a",
                        "name": "aggregate_transactions",
                        "arguments": {
                            "filters": {"direction": "outgoing"},
                            "metrics": ["sum"],
                        },
                    },
                    {
                        "id": "b",
                        "name": "group_transactions",
                        "arguments": {
                            "filters": {"direction": "outgoing"},
                            "group_by": "merchant",
                            "limit": 5,
                        },
                    },
                ],
                "finish_reason": "tool_calls",
            },
            {
                "content": "IRCTC received the most among merchants in this sample.",
                "tool_calls": [],
                "finish_reason": "stop",
            },
        ]
    )
    agent = TransactionAgent(llm=llm)
    result = await agent.run(
        {
            "user_id": DEMO_USER,
            "query": "Which merchant received the most money?",
            "messages": [{"role": "user", "content": "Which merchant received the most money?"}],
        }
    )
    assert result["data"]["summary"] is not None
    assert result["data"]["groups"] is not None


@pytest.mark.asyncio
async def test_e2e_no_cross_user_leak_via_agent():
    llm = MockLLMClient(
        scripted=[
            {
                "content": None,
                "tool_calls": [
                    {
                        "id": "s1",
                        "name": "search_transactions",
                        "arguments": {"filters": {"query": "Secret"}, "limit": 20},
                    }
                ],
                "finish_reason": "tool_calls",
            },
            {"content": "No matching transactions.", "tool_calls": [], "finish_reason": "stop"},
        ]
    )
    agent = TransactionAgent(llm=llm)
    result = await agent.run(
        {
            "user_id": DEMO_USER,
            "query": "Show Secret Person payments",
            "messages": [{"role": "user", "content": "Show Secret Person payments"}],
        }
    )
    assert result["data"]["transactions"] == []


@pytest.mark.asyncio
async def test_e2e_payment_handoff():
    llm = MockLLMClient(
        scripted=[
            {
                "content": "I can only look up history. Try the payment agent to send money.",
                "tool_calls": [],
                "finish_reason": "stop",
            }
        ]
    )
    orch = Orchestrator()
    orch.register(TransactionAgent(llm=llm))
    result = await orch.handle(
        {
            "user_id": DEMO_USER,
            "query": "Please send money to Rahul now",
            "messages": [{"role": "user", "content": "Please send money to Rahul now"}],
        }
    )
    # Orchestrator should route away from transaction agent for execution intents
    assert result.get("handoff") == "payment_agent" or result.get("agent") is None
