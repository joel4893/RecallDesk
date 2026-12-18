"""HTTP API: status codes, input validation and no leaked error details."""

import logging

import pytest
from fastapi.testclient import TestClient

from app import main

SECRET = "internal-detail-SECRET-xyz"


@pytest.fixture
def client():
    return TestClient(main.app, raise_server_exceptions=False)


def explode(*args, **kwargs):
    raise RuntimeError(SECRET)


def test_health(client):
    assert client.get("/health").json() == {"status": "healthy", "service": "RecallDesk"}


@pytest.mark.parametrize(
    ("method", "url", "body"),
    [
        ("post", "/chat", {"message": ""}),
        ("post", "/chat", {"message": "x" * 2001}),
        ("post", "/chat", {}),
        ("post", "/demo/refunds/request", {"order_id": ""}),
        ("post", "/demo/refunds/request", {"order_id": "x" * 65}),
    ],
    ids=["empty-message", "long-message", "no-message", "empty-order", "long-order"],
)
def test_invalid_input_is_rejected(client, method, url, body):
    assert getattr(client, method)(url, json=body).status_code == 422


def test_chat_returns_the_agent_response(client, monkeypatch):
    monkeypatch.setattr(main, "respond_to_customer", lambda message: {"answer": f"echo {message}"})

    assert client.post("/chat", json={"message": "hi"}).json() == {"answer": "echo hi"}


def test_unknown_order_is_404_without_calling_invoke(client, use_invoke):
    fake = use_invoke()

    response = client.post("/demo/refunds/request", json={"order_id": "ORD-0000"})

    assert response.status_code == 404
    assert response.json()["status"] == "rejected"
    assert fake.calls == []


@pytest.mark.parametrize(
    ("status", "code"),
    [
        ("committed", 200),
        ("pending_approval", 202),
        ("unknown", 202),
        ("rejected", 404),
        ("denied", 403),
        ("error", 502),
        ("something-new", 500),
    ],
)
def test_refund_status_maps_to_http_code(client, monkeypatch, status, code):
    monkeypatch.setattr(main, "request_demo_refund", lambda order_id: {"status": status})

    response = client.post("/demo/refunds/request", json={"order_id": "ORD-1042"})

    assert response.status_code == code
    assert response.json()["status"] == status  # body is passed through


@pytest.mark.parametrize(
    ("status", "code"),
    [
        ("confirmed", 200),
        ("not_happened", 200),
        ("unknown", 202),
        ("rejected", 404),
        ("something-new", 500),
    ],
)
def test_verify_status_maps_to_http_code(client, monkeypatch, status, code):
    monkeypatch.setattr(main, "verify_demo_refund", lambda order_id: {"status": status})

    assert client.get("/demo/refunds/ORD-1042/verify").status_code == code


@pytest.mark.parametrize(
    ("target", "method", "url", "body"),
    [
        ("respond_to_customer", "post", "/chat", {"message": "hi"}),
        ("generate_customer_brief", "get", "/customer-brief", None),
        ("request_demo_refund", "post", "/demo/refunds/request", {"order_id": "ORD-1042"}),
        ("verify_demo_refund", "get", "/demo/refunds/ORD-1042/verify", None),
        ("get_refund_status", "get", "/demo/refunds/ORD-1042/status", None),
    ],
    ids=["chat", "customer-brief", "refund-request", "refund-verify", "refund-status"],
)
def test_failures_are_502_and_never_leak_details(client, monkeypatch, caplog, target, method, url, body):
    monkeypatch.setattr(main, target, explode)

    with caplog.at_level(logging.ERROR, logger="app.main"):
        kwargs = {"json": body} if body is not None else {}
        response = getattr(client, method)(url, **kwargs)

    assert response.status_code == 502
    assert SECRET not in response.text
    assert SECRET in caplog.text  # the details are in the server log instead
