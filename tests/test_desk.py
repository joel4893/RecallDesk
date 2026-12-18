"""The support desk: its page, service status, refund status, and the
failures it shows instead of hiding."""

import logging
import threading
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from invokehq import DeniedError, InvokeError

from app import main, status
from app.agent import NO_MEMORY_CONTEXT, ServiceUnavailable
from app.execution import DEMO_ORDERS, get_refund_status, verify_demo_refund

SECRET = "internal-detail-SECRET-xyz"
KEY = "inv_live_EXAMPLEnotArealKEY0000"  # shaped like a key fragment in a trace

PROVIDER_RECORD = {
    "found": True,
    "refund_ref": "rf_ORD-1042",
    "charge": "ch_ORD-1042",
    "amount": "2000",
    "currency": "INR",
    "provider_ref": "sim_123",
    "status": "succeeded",
}


@pytest.fixture
def client():
    return TestClient(main.app, raise_server_exceptions=False)


def preview(effect_id="eff_1043", verdict="require_approval", message="Would pause for approval."):
    return SimpleNamespace(effect_id=effect_id, verdict=verdict, message=message)


def stage(key, value, state="ok", detail=""):
    return {"key": key, "label": key.title(), "value": value, "detail": detail, "state": state}


def trace(status, stages, events=(), run_id="eff_1043"):
    return SimpleNamespace(run_id=run_id, status=status, stages=list(stages), events=list(events))


# The page


def test_the_desk_page_and_its_assets_are_served(client):
    page = client.get("/")

    assert page.status_code == 200
    assert page.headers["content-type"].startswith("text/html")
    assert "/static/app.js" in page.text
    for asset in ("/static/app.js", "/static/app.css"):
        assert client.get(asset).status_code == 200


def test_demo_orders_are_listed_and_marked_synthetic(client):
    body = client.get("/demo/orders").json()

    assert body["synthetic"] is True
    assert [order["order_id"] for order in body["orders"]] == list(DEMO_ORDERS)
    assert set(body["orders"][0]) == {"order_id", "customer", "charge", "amount", "currency"}


# Service status


def test_service_status_reports_each_service_without_error_details(client, monkeypatch, caplog):
    def down():
        raise RuntimeError(SECRET)

    monkeypatch.setattr(
        status, "CHECKS", {"groq": ("Groq", lambda: True), "hindsight": ("Hindsight", down)}
    )

    with caplog.at_level(logging.WARNING, logger="app.status"):
        response = client.get("/demo/services")

    assert response.status_code == 200
    assert response.json()["services"] == [
        {"id": "groq", "name": "Groq", "ok": True},
        {"id": "hindsight", "name": "Hindsight", "ok": False},
    ]
    assert SECRET not in response.text
    assert SECRET in caplog.text


def test_a_check_that_hangs_counts_as_down(monkeypatch):
    release = threading.Event()
    monkeypatch.setattr(status, "TIMEOUT_SECONDS", 0.01)
    monkeypatch.setattr(status, "CHECKS", {"invoke": ("Invoke", lambda: release.wait(5))})

    try:
        result = status.check_services()
    finally:
        release.set()

    assert result["services"] == [{"id": "invoke", "name": "Invoke", "ok": False}]


# Refund status


def test_status_of_an_unknown_order_is_404_without_calling_invoke(client, use_invoke):
    fake = use_invoke()

    response = client.get("/demo/refunds/ORD-0000/status")

    assert response.status_code == 404
    assert fake.calls == []


def test_a_refund_never_requested_reads_as_not_requested(use_invoke):
    fake = use_invoke(
        preview=preview(), trace=DeniedError("Effect 'eff_1043' not found", decision="denied")
    )

    result = get_refund_status("ORD-1043")

    assert result["status"] == "not_requested"
    assert result["preview"] == {
        "verdict": "require_approval",
        "message": "Would pause for approval.",
    }
    # It asks about the exact call a request would make, then only reads.
    assert fake.calls[0]["preview"] == "pay.create_refund"
    assert fake.calls[0]["params"]["refund_ref"] == "rf_ORD-1043"
    assert fake.calls[0]["idempotency_key"] == "recalldesk:refund:ORD-1043"
    assert [next(iter(call)) for call in fake.calls] == ["preview", "trace"]


def test_without_an_effect_id_there_is_nothing_to_trace(use_invoke):
    fake = use_invoke(preview=preview(effect_id=None))

    assert get_refund_status("ORD-1043")["status"] == "not_requested"
    assert [next(iter(call)) for call in fake.calls] == ["preview"]


def test_a_held_refund_shows_its_stages_without_key_material(use_invoke):
    stages = [
        stage("identity", f"agent key {KEY}", detail=f"verified · {KEY}"),
        stage("policy", "approval pending", state="warn"),
        stage("receipt", "—", state="pending"),
    ]
    events = [
        {
            "at": "2026-12-18T10:00:00Z",
            "type": "approval.requested",
            "label": "Held",
            "effect_id": "eff_1043",
        },
        {
            "at": "2026-12-18T09:00:00Z",
            "type": "effect.committed",
            "label": "Another refund",
            "effect_id": "eff_other",
        },
    ]
    use_invoke(preview=preview(), trace=trace("pending_approval", stages, events))

    result = get_refund_status("ORD-1043")

    assert result["status"] == "pending_approval"
    assert result["receipt_number"] is None
    assert KEY not in str(result)
    assert result["stages"][0]["value"] == "agent key inv_…"
    assert result["stages"][1] == stage("policy", "approval pending", state="warn")
    # Only this refund's events, reduced to what the desk shows.
    assert result["events"] == [
        {"at": "2026-12-18T10:00:00Z", "type": "approval.requested", "label": "Held"}
    ]


def test_a_committed_refund_reports_its_receipt(use_invoke):
    stages = [
        stage("policy", "approved", detail="cleared by the owner"),
        stage("receipt", "#77912744"),
    ]
    use_invoke(preview=preview(verdict="duplicate"), trace=trace("committed", stages))

    result = get_refund_status("ORD-1043")

    assert result["status"] == "committed"
    assert result["receipt_number"] == "#77912744"


@pytest.mark.parametrize(
    ("failing", "reason"),
    [("preview", "invoke_unavailable"), ("trace", "trace_unavailable")],
)
def test_when_invoke_does_not_answer_the_status_is_unknown(use_invoke, caplog, failing, reason):
    error = InvokeError(SECRET, decision="error")
    answers = {"preview": error} if failing == "preview" else {"preview": preview(), "trace": error}
    use_invoke(**answers)

    with caplog.at_level(logging.ERROR, logger="app.execution"):
        result = get_refund_status("ORD-1043")

    assert result["status"] == "unknown"
    assert result["reason"] == reason
    assert SECRET not in str(result)
    assert SECRET in caplog.text


@pytest.mark.parametrize("state", ["not_requested", "pending_approval", "committed", "unknown"])
def test_any_state_invoke_reports_is_a_successful_lookup(client, monkeypatch, state):
    monkeypatch.setattr(main, "get_refund_status", lambda order_id: {"status": state})

    response = client.get("/demo/refunds/ORD-1043/status")

    assert response.status_code == 200
    assert response.json() == {"status": state}


# Provider check, field by field


def test_a_confirmed_refund_lists_every_field_it_compared(use_invoke, memory_store):
    use_invoke(output=PROVIDER_RECORD)

    result = verify_demo_refund("ORD-1042")

    assert result["status"] == "confirmed"
    assert [check["field"] for check in result["checks"]] == [
        "refund_ref",
        "charge",
        "amount",
        "currency",
    ]
    assert all(check["match"] for check in result["checks"])


def test_a_mismatch_shows_which_field_differs(use_invoke, memory_store):
    use_invoke(output={**PROVIDER_RECORD, "amount": "1999.99"})

    result = verify_demo_refund("ORD-1042")
    amount = next(check for check in result["checks"] if check["field"] == "amount")

    assert result["reason"] == "provider_identity_mismatch"
    assert amount == {
        "field": "amount",
        "expected": "2000.00",
        "provider": "1999.99",
        "match": False,
    }
    assert [check["match"] for check in result["checks"]] == [True, True, False, True]


# Chat when a service is down


def test_without_hindsight_the_agent_answers_but_is_told_it_has_no_memory(chat, caplog):
    with caplog.at_level(logging.ERROR, logger="app.agent"):
        response = chat("Let me check.", recall_error=RuntimeError("Hindsight is down"))

    assert response["answer"] == "Let me check."
    assert response["memory_recall_ok"] is False
    assert response["memories_used"] == []
    assert NO_MEMORY_CONTEXT in chat.prompts[0][0]["content"]
    assert "Hindsight recall failed" in caplog.text


def test_with_hindsight_the_reply_says_memory_was_recalled(chat):
    assert chat("Noted.")["memory_recall_ok"] is True


def test_without_groq_there_is_no_reply_and_nothing_is_saved(chat):
    with pytest.raises(ServiceUnavailable) as raised:
        chat("unused", groq_error=RuntimeError(SECRET))

    assert raised.value.service == "groq"
    assert SECRET not in raised.value.message
    assert chat.saved == []


def test_a_service_outage_is_a_502_that_names_the_service(client, monkeypatch):
    message = "Groq didn't answer, so there's no reply. Nothing was saved."

    def groq_down(customer_message):
        raise ServiceUnavailable("groq", message)

    monkeypatch.setattr(main, "respond_to_customer", groq_down)

    response = client.post("/chat", json={"message": "hi"})

    assert response.status_code == 502
    assert response.json()["detail"] == {"service": "groq", "message": message}
