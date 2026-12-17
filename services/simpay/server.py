import os
import re
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import ToolAnnotations

ROOT = Path(__file__).resolve().parents[2]
DB_PATH = Path(
    os.getenv("SIMPAY_DB_PATH", str(ROOT / "data" / "simpay.sqlite3"))
)

mcp = FastMCP(
    "SimPay",
    stateless_http=True,
    json_response=True,
)

READ_ONLY = ToolAnnotations(
    readOnlyHint=True,
    openWorldHint=False,
)

REFUND_WRITE = ToolAnnotations(
    readOnlyHint=False,
    destructiveHint=False,
    idempotentHint=True,
    openWorldHint=False,
)


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace(
        "+00:00", "Z"
    )


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    # closing() closes the connection; the inner `conn` context commits.
    with closing(connect()) as conn, conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS refunds (
                refund_ref TEXT PRIMARY KEY,
                charge TEXT NOT NULL,
                amount TEXT NOT NULL,
                currency TEXT NOT NULL,
                status TEXT NOT NULL
                    CHECK(status IN ('succeeded', 'rejected', 'processing')),
                provider_ref TEXT NOT NULL UNIQUE,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS refunds_charge_idx
            ON refunds(charge, created_at DESC)
        """)


def validate_amount(value: str) -> str:
    try:
        amount = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        raise ToolError("Amount must be a valid decimal string.") from None

    if not amount.is_finite() or amount <= 0:
        raise ToolError("Amount must be greater than zero and finite.")

    # Normalize without introducing floating-point rounding.
    return format(amount.normalize(), "f")


def validate_identifier(value: str, field: str) -> str:
    value = value.strip() if isinstance(value, str) else ""

    if not value or len(value) > 120:
        raise ToolError(f"{field} must contain 1-120 characters.")

    return value


def row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return dict(row)


init_db()


@mcp.tool(
    annotations=REFUND_WRITE,
    description=(
        "Create a simulated refund. The refund_ref is a unique idempotency "
        "reference. Repeating identical arguments returns the original record. "
        "Reusing the reference with different arguments is rejected. "
        "This is a simulated provider, not a real payment service."
    ),
)
def create_refund(
    refund_ref: str,
    charge: str,
    amount: str,
    currency: str = "INR",
) -> dict[str, Any]:
    """Create one simulated refund using a stable refund reference."""

    refund_ref = validate_identifier(refund_ref, "refund_ref")
    charge = validate_identifier(charge, "charge")
    amount = validate_amount(amount)
    currency = currency.strip().upper()

    if not re.fullmatch(r"[A-Z]{3}", currency):
        raise ToolError("Currency must be a three-letter currency code.")

    conn = connect()

    try:
        conn.execute("BEGIN IMMEDIATE")

        existing = conn.execute(
            "SELECT * FROM refunds WHERE refund_ref = ?",
            (refund_ref,),
        ).fetchone()

        if existing:
            existing_record = row_to_dict(existing)

            same_request = (
                existing_record["charge"] == charge
                and existing_record["amount"] == amount
                and existing_record["currency"] == currency
            )

            conn.rollback()

            if not same_request:
                raise ToolError(
                    "This refund reference already belongs to a different request."
                )

            return existing_record

        timestamp = now()
        provider_ref = f"sim_{uuid.uuid4().hex[:16]}"

        conn.execute(
            """
            INSERT INTO refunds (
                refund_ref, charge, amount, currency,
                status, provider_ref, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                refund_ref,
                charge,
                amount,
                currency,
                "succeeded",
                provider_ref,
                timestamp,
                timestamp,
            ),
        )

        conn.commit()

        row = conn.execute(
            "SELECT * FROM refunds WHERE refund_ref = ?",
            (refund_ref,),
        ).fetchone()

        return row_to_dict(row)

    except Exception:
        if conn.in_transaction:
            conn.rollback()
        raise

    finally:
        conn.close()


@mcp.tool(annotations=READ_ONLY)
def get_refund(ref: str) -> dict[str, Any]:
    """Retrieve the authoritative simulated provider record for a refund."""

    ref = validate_identifier(ref, "ref")

    with closing(connect()) as conn:
        row = conn.execute(
            "SELECT * FROM refunds WHERE refund_ref = ?",
            (ref,),
        ).fetchone()

    if not row:
        return {
            "found": False,
            "refund_ref": ref,
            "status": "not_found",
        }

    return {
        "found": True,
        **row_to_dict(row),
    }


@mcp.tool(annotations=READ_ONLY)
def list_refunds(charge: str, limit: int = 20) -> dict[str, Any]:
    """List simulated refunds associated with one charge."""

    charge = validate_identifier(charge, "charge")

    if not 1 <= limit <= 100:
        raise ToolError("Limit must be between 1 and 100.")

    with closing(connect()) as conn:
        rows = conn.execute(
            """
            SELECT * FROM refunds
            WHERE charge = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (charge, limit),
        ).fetchall()

    records = [row_to_dict(row) for row in rows]

    return {
        "charge": charge,
        "count": len(records),
        "refunds": records,
    }


if __name__ == "__main__":
    mcp.settings.host = os.getenv("SIMPAY_HOST", "127.0.0.1")
    mcp.settings.port = int(os.getenv("SIMPAY_PORT", "8002"))

    mcp.run(transport="streamable-http")
