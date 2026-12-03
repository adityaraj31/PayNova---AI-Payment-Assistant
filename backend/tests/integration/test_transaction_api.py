"""Integration tests for transaction REST APIs."""

from uuid import UUID

from app.data.seed import DEMO_USER, OTHER_USER


def test_list_requires_auth(client):
    resp = client.get("/api/v1/transactions")
    assert resp.status_code == 401


def test_list_transactions(client, demo_user):
    resp = client.get(
        "/api/v1/transactions",
        headers={"X-User-Id": demo_user},
        params={"direction": "outgoing", "limit": 50},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["pagination"]["total"] >= 5
    assert "upi_id_masked" in body["items"][0]


def test_cross_user_detail_404(client, demo_user):
    resp = client.get(
        "/api/v1/transactions/22222222-2222-2222-2222-222222222201",
        headers={"X-User-Id": demo_user},
    )
    assert resp.status_code == 404


def test_aggregate_endpoint(client, demo_user):
    resp = client.post(
        "/api/v1/transactions/aggregate",
        headers={"X-User-Id": demo_user},
        json={
            "filters": {"direction": "outgoing", "category": "groceries"},
            "metrics": ["sum", "count"],
        },
    )
    assert resp.status_code == 200
    assert resp.json()["metrics"]["count"] >= 1


def test_group_endpoint(client, demo_user):
    resp = client.post(
        "/api/v1/transactions/group",
        headers={"X-User-Id": demo_user},
        json={"filters": {"direction": "outgoing"}, "group_by": "category"},
    )
    assert resp.status_code == 200
    assert resp.json()["buckets"]


def test_status_endpoint(client, demo_user):
    resp = client.get(
        "/api/v1/transactions/11111111-1111-1111-1111-111111111101/status",
        headers={"X-User-Id": demo_user},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "success"
