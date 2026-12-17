"""Refund verification: only a verified, matching provider record counts as truth."""

import sqlite3
from contextlib import contextmanager

import pytest
from invokehq import InvokeError

from app import execution, memory
from app.execution import verify_demo_refund

GOOD_RECORD = {
    "found": True,
    "refund_ref": "rf_ORD-1042",
    "charge": "ch_ORD-1042",
    "amount": "2000",
    "currency": "INR",
    "provider_ref": "sim_123",
    "status": "succeeded",
}


def rows(root):
    conn = sqlite3.connect(root / "data" / "recalldesk.sqlite3")
    try:
        return conn.execute(
            "SELECT event_key, status FROM verified_memory_events"
        ).fetchall()
    finally:
        conn.close()


def age_claim(root, age):
    """Pretend an earlier attempt claimed the event `age` ago and stopped."""
    conn = sqlite3.connect(root / "data" / "recalldesk.sqlite3")
    try:
        with conn:
            conn.execute(
                "UPDATE verified_memory_events "
                "SET status = 'retaining', updated_at = datetime('now', ?)",
                (age,),
            )
    finally:
        conn.close()


@contextmanager
def locked_db():
    raise sqlite3.OperationalError("database is locked")
    yield  # pragma: no cover


def test_confirmed_refund_is_saved_to_memory_once(use_invoke, memory_store, tmp_path):
    use_invoke(output=dict(GOOD_RECORD))

    first = verify_demo_refund("ORD-1042")
    second = verify_demo_refund("ORD-1042")

    assert first["status"] == "confirmed"
    assert first["provider_ref"] == "sim_123"
    assert first["memory_persisted"] is True
    assert second["memory_persisted"] is True  # already saved earlier
    assert len(memory_store.saved) == 1
    assert "VERIFIED PAYMENT PROVIDER EVENT" in memory_store.saved[0]
    assert rows(tmp_path) == [("refund:ORD-1042:sim_123:succeeded", "retained")]


@pytest.mark.usefixtures("memory_store")
def test_verification_uses_read_only_tool_without_cached_key(use_invoke):
    fake = use_invoke(output=dict(GOOD_RECORD))

    verify_demo_refund("ORD-1042")

    assert fake.calls[0]["tool"] == "pay.get_refund"
    assert fake.calls[0]["params"] == {"ref": "rf_ORD-1042"}
    # No fixed key: every check must fetch the provider's current state.
    assert "idempotency_key" not in fake.calls[0]


@pytest.mark.usefixtures("memory_store")
def test_provider_rejection_is_not_happened(use_invoke):
    use_invoke(output={**GOOD_RECORD, "status": "rejected"})

    assert verify_demo_refund("ORD-1042")["status"] == "not_happened"


@pytest.mark.usefixtures("memory_store")
def test_unknown_order_is_rejected(use_invoke):
    fake = use_invoke()

    assert verify_demo_refund("ORD-0000")["status"] == "rejected"
    assert fake.calls == []


@pytest.mark.parametrize(
    ("invoke_kwargs", "reason"),
    [
        (dict(output=dict(GOOD_RECORD), verified=False), "unverified_invoke_receipt"),
        (dict(output={**GOOD_RECORD, "found": False}), "provider_record_not_found"),
        (dict(output=None), "provider_record_not_found"),
        (dict(output={**GOOD_RECORD, "amount": "abc"}), "invalid_provider_amount"),
        (dict(output={**GOOD_RECORD, "amount": "1999.99"}), "provider_identity_mismatch"),
        (dict(output={**GOOD_RECORD, "charge": "ch_OTHER"}), "provider_identity_mismatch"),
        (dict(output={**GOOD_RECORD, "currency": "USD"}), "provider_identity_mismatch"),
        (dict(output={**GOOD_RECORD, "refund_ref": "rf_OTHER"}), "provider_identity_mismatch"),
        (dict(output={**GOOD_RECORD, "provider_ref": ""}), "provider_identity_mismatch"),
        (dict(output={**GOOD_RECORD, "status": "processing"}), "provider_outcome_unsettled"),
        (dict(error=InvokeError("boom", decision="error")), "invoke_verification_failed"),
    ],
    ids=[
        "unverified-receipt", "not-found", "no-record", "bad-amount",
        "wrong-amount", "wrong-charge", "wrong-currency", "wrong-ref",
        "empty-provider-ref", "still-processing", "invoke-error",
    ],
)
def test_anything_unproven_stays_unknown(use_invoke, memory_store, invoke_kwargs, reason):
    use_invoke(**invoke_kwargs)

    result = verify_demo_refund("ORD-1042")

    assert (result["status"], result["reason"]) == ("unknown", reason)
    assert memory_store.saved == []


def test_hindsight_failure_is_retried_on_next_check(use_invoke, memory_store, tmp_path):
    use_invoke(output=dict(GOOD_RECORD))
    memory_store.fail_next = True

    failed = verify_demo_refund("ORD-1042")

    assert failed["status"] == "confirmed"  # the provider truth still stands
    assert failed["memory_persisted"] is False
    assert rows(tmp_path)[0][1] == "pending"

    retried = verify_demo_refund("ORD-1042")

    assert retried["memory_persisted"] is True
    assert rows(tmp_path)[0][1] == "retained"
    assert len(memory_store.saved) == 1


@pytest.mark.usefixtures("memory_store")
def test_locked_local_db_does_not_hide_a_confirmed_refund(use_invoke, monkeypatch):
    use_invoke(output=dict(GOOD_RECORD))
    monkeypatch.setattr(execution, "_memory_events_db", locked_db)

    result = verify_demo_refund("ORD-1042")

    assert result["status"] == "confirmed"
    assert result["memory_persisted"] is False


@pytest.mark.usefixtures("memory_store")
def test_disk_error_does_not_hide_a_confirmed_refund(use_invoke, tmp_path):
    use_invoke(output=dict(GOOD_RECORD))
    (tmp_path / "data").write_text("a file where the folder should be")

    result = verify_demo_refund("ORD-1042")

    assert result["status"] == "confirmed"
    assert result["memory_persisted"] is False


def test_saved_memory_is_reported_even_if_marking_fails(use_invoke, memory_store, monkeypatch):
    use_invoke(output=dict(GOOD_RECORD))

    def retain_then_db_breaks(content):
        memory_store.saved.append(content)
        monkeypatch.setattr(execution, "_memory_events_db", locked_db)

    monkeypatch.setattr(memory, "retain_interaction", retain_then_db_breaks)

    result = verify_demo_refund("ORD-1042")

    assert result["memory_persisted"] is True
    assert len(memory_store.saved) == 1


def test_stale_claim_is_retried(use_invoke, memory_store, tmp_path):
    use_invoke(output=dict(GOOD_RECORD))
    verify_demo_refund("ORD-1042")
    age_claim(tmp_path, "-10 minutes")  # an attempt that crashed long ago

    result = verify_demo_refund("ORD-1042")

    assert result["memory_persisted"] is True
    assert len(memory_store.saved) == 2
    assert rows(tmp_path)[0][1] == "retained"


def test_recent_claim_is_left_alone(use_invoke, memory_store, tmp_path):
    use_invoke(output=dict(GOOD_RECORD))
    verify_demo_refund("ORD-1042")
    age_claim(tmp_path, "-1 minutes")  # may still be in progress

    result = verify_demo_refund("ORD-1042")

    assert result["memory_persisted"] is False
    assert len(memory_store.saved) == 1


@pytest.mark.usefixtures("memory_store")
def test_memory_event_connections_are_closed(use_invoke, monkeypatch):
    use_invoke(output=dict(GOOD_RECORD))
    opened = []
    real_connect = sqlite3.connect

    def tracking_connect(*args, **kwargs):
        conn = real_connect(*args, **kwargs)
        opened.append(conn)
        return conn

    monkeypatch.setattr(execution.sqlite3, "connect", tracking_connect)

    verify_demo_refund("ORD-1042")

    assert opened, "expected the memory-event store to be used"
    for conn in opened:
        with pytest.raises(sqlite3.ProgrammingError):
            conn.execute("SELECT 1")
