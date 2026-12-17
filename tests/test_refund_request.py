"""Refund execution through Invoke: every Invoke outcome maps to an honest status."""

import logging

from invokehq import (
    ApprovalRequiredError,
    DeniedError,
    InvokeError,
    OutcomeUnknownError,
)

from app.execution import request_demo_refund


def test_unknown_order_is_rejected_without_calling_invoke(use_invoke):
    fake = use_invoke()

    result = request_demo_refund("ORD-0000")

    assert result["status"] == "rejected"
    assert fake.calls == []


def test_refund_is_sent_to_invoke_with_fixed_demo_values(use_invoke):
    fake = use_invoke(output={"provider_ref": "sim_1", "status": "succeeded"})

    result = request_demo_refund("ORD-1042")

    assert result["status"] == "committed"
    assert result["receipt_number"] == "#rcpt01"
    assert result["receipt_verified"] is True
    assert result["provider_result"] == {"provider_ref": "sim_1", "status": "succeeded"}

    call = fake.calls[0]
    assert call["tool"] == "pay.create_refund"
    # Amount and charge come from the demo dataset, never from the customer.
    assert call["params"] == {
        "refund_ref": "rf_ORD-1042",
        "charge": "ch_ORD-1042",
        "amount": "2000.00",
        "currency": "INR",
    }


def test_retries_reuse_one_idempotency_key(use_invoke):
    fake = use_invoke(output={})

    request_demo_refund("ORD-1042")
    request_demo_refund("ORD-1042")

    keys = {call["idempotency_key"] for call in fake.calls}
    assert keys == {"recalldesk:refund:ORD-1042"}


def test_approval_required_is_pending_approval(use_invoke):
    use_invoke(
        error=ApprovalRequiredError(
            "held for review",
            approval_id="apr_1",
            decision="approval_required",
            effect_id="eff_1",
        )
    )

    result = request_demo_refund("ORD-1042")

    assert result["status"] == "pending_approval"
    assert result["approval_id"] == "apr_1"
    assert result["effect_id"] == "eff_1"


def test_unknown_outcome_tells_caller_not_to_resubmit(use_invoke):
    use_invoke(
        error=OutcomeUnknownError(
            "provider response lost",
            safe_to_retry=False,
            resolve_url="http://invoke.local/effects/eff_2",
            decision="unknown",
            effect_id="eff_2",
        )
    )

    result = request_demo_refund("ORD-1042")

    assert result["status"] == "unknown"
    assert result["resolve_url"].endswith("eff_2")
    assert "Do not submit a new refund" in result["message"]


def test_policy_denial_is_denied(use_invoke):
    use_invoke(error=DeniedError("Denied by refund policy", decision="deny"))

    result = request_demo_refund("ORD-1042")

    assert result["status"] == "denied"
    assert result["decision"] == "deny"


def test_other_invoke_errors_are_logged_not_leaked(use_invoke, caplog):
    secret = "internal-detail-SECRET-xyz"
    use_invoke(error=InvokeError(secret, decision="error"))

    with caplog.at_level(logging.ERROR, logger="app.execution"):
        result = request_demo_refund("ORD-1042")

    assert result["status"] == "error"
    assert secret not in str(result)
    assert secret in caplog.text
