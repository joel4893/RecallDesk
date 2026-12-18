
import logging
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from dotenv import load_dotenv
from invokehq import (
    ApprovalRequiredError,
    DeniedError,
    Invoke,
    InvokeError,
    OutcomeUnknownError,
)

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

logger = logging.getLogger(__name__)

# Synthetic demo data. Never accept payment amounts or charge IDs
# directly from the customer's message or LLM output.
DEMO_ORDERS = {
    "ORD-1042": {
        "customer": "Priya Sharma",
        "charge": "ch_ORD-1042",
        "amount": "2000.00",
        "currency": "INR",
    },
    "ORD-1043": {
        "customer": "Priya Sharma",
        "charge": "ch_ORD-1043",
        "amount": "2000.00",
        "currency": "INR",
    },
    # Each order can be refunded once (one idempotency key per order), so
    # these two leave a fresh order for a rehearsal and for a final recording.
    "ORD-1044": {
        "customer": "Priya Sharma",
        "charge": "ch_ORD-1044",
        "amount": "2000.00",
        "currency": "INR",
    },
    "ORD-1045": {
        "customer": "Priya Sharma",
        "charge": "ch_ORD-1045",
        "amount": "2000.00",
        "currency": "INR",
    },
}


def get_invoke() -> Invoke:
    return Invoke.from_env()


def _refund_params(order_id: str, order: dict) -> dict:
    """The exact pay.create_refund arguments for a demo order.

    Requesting a refund and looking up its status both use this, so they
    always describe the same action.
    """
    return {
        "refund_ref": f"rf_{order_id}",
        "charge": order["charge"],
        "amount": order["amount"],
        "currency": order["currency"],
    }


def _refund_key(order_id: str) -> str:
    return f"recalldesk:refund:{order_id}"


def request_demo_refund(order_id: str) -> dict:
    order = DEMO_ORDERS.get(order_id)

    if order is None:
        return {
            "status": "rejected",
            "reason": "unknown_demo_order",
            "message": "This order is not available in the demo dataset.",
        }

    invoke = get_invoke()

    try:
        result = invoke.call(
            tool="pay.create_refund",
            params=_refund_params(order_id, order),
            idempotency_key=_refund_key(order_id),
            intent=f"Refund duplicate payment for synthetic order {order_id}",
        )

        output = result.output if isinstance(result.output, dict) else {}

        return {
            "status": "committed",
            "order_id": order_id,
            "effect_id": result.effect_id,
            "receipt_number": result.receipt.number,
            "receipt_verified": result.receipt.verified,
            "provider_result": output.get("structuredContent"),
        }

    except ApprovalRequiredError as exc:
        return {
            "status": "pending_approval",
            "order_id": order_id,
            "effect_id": exc.effect_id,
            "approval_id": exc.approval_id,
            "message": "Refund is waiting for human approval.",
        }

    except OutcomeUnknownError as exc:
        return {
            "status": "unknown",
            "order_id": order_id,
            "effect_id": exc.effect_id,
            "resolve_url": exc.resolve_url,
            "message": (
                "Refund outcome is unresolved. "
                "Do not submit a new refund."
            ),
        }

    except DeniedError as exc:
        return {
            "status": "denied",
            "order_id": order_id,
            "decision": exc.decision,
            "message": str(exc),
        }

    except InvokeError:
        # Keep the real error in server logs; don't expose it to callers.
        logger.exception("Invoke refund call failed for order %s", order_id)
        return {
            "status": "error",
            "order_id": order_id,
            "message": "Refund could not be processed. Check server logs.",
        }


# A 'retaining' claim older than this is treated as abandoned (for example,
# the server restarted mid-write) and may be retried. Keep it well above how
# long a Hindsight retain call normally takes: if it is too short, a slow
# write could be retried while it is still running and saved twice.
RETAIN_STALE_AFTER_SECONDS = 300


@contextmanager
def _memory_events_db():
    """Open the memory-events database; commit or roll back, then always close."""
    db_path = ROOT / "data" / "recalldesk.sqlite3"
    db_path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(db_path, timeout=10)
    try:
        with conn:  # commits on success, rolls back on error
            yield conn
    finally:
        conn.close()


def _remember_verified_refund_once(
    order_id: str,
    provider_ref: str,
    status: str,
    content: str,
) -> bool:
    """Persist verified provider evidence to Hindsight without ordinary duplicate writes.

    Returns True if the memory is stored in Hindsight, by this call or an earlier one.
    """
    event_key = f"refund:{order_id}:{provider_ref}:{status}"

    with _memory_events_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS verified_memory_events (
                event_key TEXT PRIMARY KEY,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)
        conn.execute("BEGIN IMMEDIATE")

        conn.execute("""
            INSERT OR IGNORE INTO verified_memory_events
            (event_key, status, created_at, updated_at)
            VALUES (?, 'pending', datetime('now'), datetime('now'))
        """, (event_key,))

        # Claim the event if it is pending, or if an earlier claim has been
        # stuck in 'retaining' too long (e.g. the server restarted mid-write).
        claimed = conn.execute(
            """
            UPDATE verified_memory_events
            SET status = 'retaining', updated_at = datetime('now')
            WHERE event_key = ?
              AND (
                status = 'pending'
                OR (status = 'retaining' AND updated_at <= datetime('now', ?))
              )
            """,
            (event_key, f"-{RETAIN_STALE_AFTER_SECONDS} seconds"),
        ).rowcount

        if claimed != 1:
            # Not ours to write: it was already saved, or another attempt
            # is still in progress (a recent 'retaining' claim).
            row = conn.execute(
                "SELECT status FROM verified_memory_events WHERE event_key = ?",
                (event_key,),
            ).fetchone()

            if not row:
                return False

            if row[0] == "retained":
                return True

            return False

    try:
        from app.memory import retain_interaction
        retain_interaction(content)

    except Exception:
        logger.exception("Failed to persist verified refund memory")
        with _memory_events_db() as conn:
            conn.execute(
                "UPDATE verified_memory_events "
                "SET status = 'pending', updated_at = datetime('now') "
                "WHERE event_key = ? AND status = 'retaining'",
                (event_key,),
            )
        return False

    try:
        with _memory_events_db() as conn:
            conn.execute(
                "UPDATE verified_memory_events "
                "SET status = 'retained', updated_at = datetime('now') "
                "WHERE event_key = ?",
                (event_key,),
            )
    except (sqlite3.Error, OSError):
        # The memory *was* saved, so still report True. The row stays
        # 'retaining' and may be retried once stale, which could duplicate it.
        logger.exception("Saved refund memory but could not mark it retained")

    return True


def verify_demo_refund(order_id: str) -> dict:
    """Verify a refund through Invoke's read-only provider tool."""

    from decimal import Decimal, InvalidOperation

    order = DEMO_ORDERS.get(order_id)

    if order is None:
        return {
            "status": "rejected",
            "reason": "unknown_demo_order",
        }

    refund_ref = f"rf_{order_id}"
    invoke = get_invoke()

    try:
        # No stable idempotency key here: every verification must
        # retrieve the provider's current state, not a cached result.
        result = invoke.call(
            tool="pay.get_refund",
            params={"ref": refund_ref},
            intent=f"Verify simulated refund outcome for {order_id}",
        )

        if not result.receipt.verified:
            return {
                "status": "unknown",
                "reason": "unverified_invoke_receipt",
            }

        output = result.output if isinstance(result.output, dict) else {}
        record = output.get("structuredContent")

        if not isinstance(record, dict) or record.get("found") is not True:
            return {
                "status": "unknown",
                "reason": "provider_record_not_found",
            }

        try:
            actual_amount = Decimal(str(record.get("amount")))
            expected_amount = Decimal(order["amount"])
        except (InvalidOperation, TypeError, ValueError):
            return {
                "status": "unknown",
                "reason": "invalid_provider_amount",
            }

        # Each field the provider record must match, so callers can show
        # exactly what was compared, not just the verdict.
        checks = [
            _check("refund_ref", refund_ref, record.get("refund_ref")),
            _check("charge", order["charge"], record.get("charge")),
            {
                **_check("amount", order["amount"], record.get("amount")),
                "match": actual_amount == expected_amount,
            },
            _check("currency", order["currency"], record.get("currency")),
        ]

        matches = (
            all(check["match"] for check in checks)
            and isinstance(record.get("provider_ref"), str)
            and bool(record.get("provider_ref"))
        )

        if not matches:
            return {
                "status": "unknown",
                "reason": "provider_identity_mismatch",
                "checks": checks,
            }

        provider_status = record.get("status")

        if provider_status == "succeeded":
            memory_status = "succeeded"
            response_status = "confirmed"

        elif provider_status == "rejected":
            memory_status = "rejected"
            response_status = "not_happened"

        else:
            return {
                "status": "unknown",
                "reason": "provider_outcome_unsettled",
                "provider_status": provider_status,
                "checks": checks,
            }

        memory_content = f"""
VERIFIED PAYMENT PROVIDER EVENT

Customer: {order["customer"]}
Order: {order_id}
Refund reference: {refund_ref}
Charge: {order["charge"]}
Amount: {order["amount"]} {order["currency"]}
Provider reference: {record["provider_ref"]}
Provider status: {provider_status}

Evidence source: SimPay provider record retrieved through
Invoke read-only tool pay.get_refund.

Invoke receipt: {result.receipt.number}
Receipt verification: {result.receipt.verified}

This is a synthetic payment demonstration.
This record represents provider-verified evidence,
not an unverified statement from an AI agent.
"""

        try:
            remembered = _remember_verified_refund_once(
                order_id=order_id,
                provider_ref=record["provider_ref"],
                status=memory_status,
                content=memory_content,
            )
        except (sqlite3.Error, OSError):
            # The provider outcome is still verified; only the local
            # memory-event store failed, so report that and carry on.
            logger.exception("Memory event store failed for order %s", order_id)
            remembered = False

        return {
            "status": response_status,
            "order_id": order_id,
            "provider_ref": record["provider_ref"],
            "provider_status": provider_status,
            "receipt_number": result.receipt.number,
            "receipt_verified": result.receipt.verified,
            "memory_persisted": remembered,
            "checks": checks,
        }

    except InvokeError:
        logger.exception("Refund verification failed for order %s", order_id)
        return {
            "status": "unknown",
            "reason": "invoke_verification_failed",
        }


def _check(field: str, expected: str, provider_value) -> dict:
    provider = None if provider_value is None else str(provider_value)[:120]
    return {
        "field": field,
        "expected": expected,
        "provider": provider,
        "match": provider_value == expected,
    }


# Invoke's trace names the agent key by a fragment ("inv_live_AbC...xYz9").
# The desk is screen-recorded and shared, so key material never leaves here.
_KEY_FRAGMENT = re.compile(r"\binv_[A-Za-z]+_[^\s·,;)]+")

_TRACE_STAGE_FIELDS = ("key", "label", "value", "detail", "state")


def _public(value) -> str:
    return _KEY_FRAGMENT.sub("inv_…", "" if value is None else str(value))


def get_refund_status(order_id: str) -> dict:
    """Where a demo refund stands in Invoke right now. Read-only.

    preview() asks Invoke what this exact refund call would do, without
    running anything; it also names the action's effect. trace() then reads
    that effect's stages back from Invoke's ledger. Nothing here can create,
    approve or retry a refund.
    """
    order = DEMO_ORDERS.get(order_id)

    if order is None:
        return {"status": "rejected", "reason": "unknown_demo_order"}

    invoke = get_invoke()

    try:
        preview = invoke.preview(
            "pay.create_refund",
            _refund_params(order_id, order),
            idempotency_key=_refund_key(order_id),
        )
    except InvokeError:
        logger.exception("Invoke preview failed for order %s", order_id)
        return {
            "status": "unknown",
            "order_id": order_id,
            "reason": "invoke_unavailable",
        }

    result = {
        "order_id": order_id,
        "effect_id": preview.effect_id,
        "preview": {
            "verdict": preview.verdict,
            "message": _public(preview.message),
        },
    }

    if not preview.effect_id:
        return {"status": "not_requested", **result}

    try:
        trace = invoke.trace(preview.effect_id)
    except InvokeError as exc:
        # preview names the effect a request *would* create; until one is
        # made, Invoke has no record of it.
        if "not found" in str(exc).lower():
            return {"status": "not_requested", **result}

        logger.exception("Invoke trace failed for order %s", order_id)
        return {"status": "unknown", "reason": "trace_unavailable", **result}

    stages = [
        {field: _public(stage.get(field)) for field in _TRACE_STAGE_FIELDS}
        for stage in trace.stages
        if isinstance(stage, dict)
    ]

    # The trace's event list covers the agent's recent activity; keep only
    # this effect's events.
    events = [
        {
            "at": event.get("at"),
            "type": event.get("type"),
            "label": _public(event.get("label")),
        }
        for event in trace.events
        if isinstance(event, dict) and event.get("effect_id") == trace.run_id
    ]

    receipt = next((s["value"] for s in stages if s["key"] == "receipt"), None)

    return {
        **result,
        "status": trace.status,
        "receipt_number": receipt if trace.status == "committed" else None,
        "stages": stages,
        "events": events,
    }
