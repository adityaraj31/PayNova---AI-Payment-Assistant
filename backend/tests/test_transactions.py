from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_list_transactions() -> None:
    response = client.get("/api/v1/transactions")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 1
    assert len(body["items"]) == body["total"]
    assert "transaction_id" in body["items"][0]


def test_list_transactions_filter_user() -> None:
    response = client.get("/api/v1/transactions", params={"user_id": "usr_001"})
    assert response.status_code == 200
    body = response.json()
    assert body["total"] >= 1
    assert all(item["user_id"] == "usr_001" for item in body["items"])


def test_get_transaction() -> None:
    response = client.get("/api/v1/transactions/txn_001")
    assert response.status_code == 200
    body = response.json()
    assert body["transaction_id"] == "txn_001"
    assert body["amount_minor"] == 49900


def test_get_transaction_not_found() -> None:
    response = client.get("/api/v1/transactions/txn_missing")
    assert response.status_code == 404
