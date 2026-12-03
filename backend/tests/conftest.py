"""Shared test fixtures."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.data.seed import DEMO_USER, OTHER_USER, seed_transactions
from app.integrations.llm import MockLLMClient
from app.main import app
from app.repositories.session_repository import session_repository
from app.repositories.transaction_repository import transaction_repository
from app.services.transaction_service import TransactionService


@pytest.fixture(autouse=True)
def _reset_stores():
    seed_transactions(reset=True)
    session_repository.clear()
    yield
    session_repository.clear()


@pytest.fixture
def demo_user() -> str:
    return DEMO_USER


@pytest.fixture
def other_user() -> str:
    return OTHER_USER


@pytest.fixture
def txn_service() -> TransactionService:
    return TransactionService(transaction_repository)


@pytest.fixture
def mock_llm() -> MockLLMClient:
    return MockLLMClient()


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as test_client:
        yield test_client
