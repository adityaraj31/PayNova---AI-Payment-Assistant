"""Integration tests for chat endpoint with mocked LLM."""

from app.agents.transaction_agent import TransactionAgent
from app.data.seed import DEMO_USER
from app.integrations.llm import MockLLMClient
from app.main import app
from app.orchestrator.orchestrator import Orchestrator
from app.services.chat_service import ChatService


def _wire_mock_chat(scripted):
    llm = MockLLMClient(scripted=scripted)
    orchestrator = Orchestrator(llm=None)
    orchestrator.register(TransactionAgent(llm=llm), description="transactions")
    app.state.orchestrator = orchestrator
    app.state.chat_service = ChatService(orchestrator)
    return llm


def test_chat_requires_auth(client):
    resp = client.post("/api/v1/chat", json={"messages": [{"role": "user", "content": "hi"}]})
    assert resp.status_code == 401


def test_chat_transaction_query(client, demo_user):
    _wire_mock_chat(
        [
            {
                "content": None,
                "tool_calls": [
                    {
                        "id": "t1",
                        "name": "search_transactions",
                        "arguments": {
                            "filters": {"status": "failed", "min_amount": 500},
                            "limit": 20,
                        },
                    }
                ],
                "finish_reason": "tool_calls",
            },
            {
                "content": "You have 1 failed transaction above ₹500.",
                "tool_calls": [],
                "finish_reason": "stop",
            },
        ]
    )
    resp = client.post(
        "/api/v1/chat",
        headers={"X-User-Id": demo_user},
        json={
            "messages": [{"role": "user", "content": "Show failed transactions above ₹500."}],
            "timezone": "Asia/Kolkata",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["agent"] == "transaction_agent"
    assert body["data"]["transactions"]
    assert body["session_id"]


def test_chat_hindi_query_path(client, demo_user):
    _wire_mock_chat(
        [
            {
                "content": None,
                "tool_calls": [
                    {
                        "id": "t1",
                        "name": "aggregate_transactions",
                        "arguments": {
                            "filters": {"direction": "outgoing"},
                            "metrics": ["sum", "count"],
                        },
                    }
                ],
                "finish_reason": "tool_calls",
            },
            {
                "content": "Kal aapne itne paise kharch kiye.",
                "tool_calls": [],
                "finish_reason": "stop",
            },
        ]
    )
    resp = client.post(
        "/api/v1/chat",
        headers={"X-User-Id": demo_user},
        json={
            "messages": [{"role": "user", "content": "Maine kal kitne paise kharch kiye?"}],
        },
    )
    assert resp.status_code == 200
    assert "paise" in resp.json()["reply"].lower() or resp.json()["data"]["summary"]
