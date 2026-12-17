"""SimPay, the simulated payment provider behind Invoke."""

import sqlite3

import pytest

pytest.importorskip("mcp", reason="SimPay needs the mcp package")

from mcp.server.fastmcp.exceptions import ToolError  # noqa: E402

import services.simpay.server as simpay  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setattr(simpay, "DB_PATH", tmp_path / "simpay.sqlite3")
    simpay.init_db()


def test_create_refund_records_a_succeeded_refund():
    record = simpay.create_refund("rf_ORD-1042", "ch_ORD-1042", "2000.00", "inr")

    assert record["status"] == "succeeded"
    assert record["amount"] == "2000"  # normalised, no float rounding
    assert record["currency"] == "INR"
    assert record["provider_ref"].startswith("sim_")


def test_repeating_a_refund_returns_the_original_record():
    first = simpay.create_refund("rf_ORD-1042", "ch_ORD-1042", "2000.00")
    again = simpay.create_refund("rf_ORD-1042", "ch_ORD-1042", "2000")

    assert again["provider_ref"] == first["provider_ref"]
    assert simpay.list_refunds("ch_ORD-1042")["count"] == 1


def test_reusing_a_reference_for_a_different_refund_is_rejected():
    simpay.create_refund("rf_ORD-1042", "ch_ORD-1042", "2000.00")

    with pytest.raises(ToolError, match="different request"):
        simpay.create_refund("rf_ORD-1042", "ch_ORD-1042", "1.00")


@pytest.mark.parametrize("amount", ["abc", "0", "-5", "NaN", "Infinity"])
def test_invalid_amounts_are_rejected(amount):
    with pytest.raises(ToolError):
        simpay.create_refund("rf_1", "ch_1", amount)


def test_invalid_currency_is_rejected():
    with pytest.raises(ToolError, match="three-letter"):
        simpay.create_refund("rf_1", "ch_1", "10", "RUPEES")


def test_get_refund_reports_found_and_not_found():
    created = simpay.create_refund("rf_ORD-1042", "ch_ORD-1042", "2000.00")

    found = simpay.get_refund("rf_ORD-1042")
    assert found["found"] is True
    assert found["provider_ref"] == created["provider_ref"]

    assert simpay.get_refund("rf_missing") == {
        "found": False,
        "refund_ref": "rf_missing",
        "status": "not_found",
    }


def test_list_refunds_validates_its_limit():
    with pytest.raises(ToolError):
        simpay.list_refunds("ch_1", limit=0)


@pytest.mark.parametrize(
    "call",
    [
        simpay.init_db,
        lambda: simpay.create_refund("rf_1", "ch_1", "10.00"),
        lambda: simpay.get_refund("rf_1"),
        lambda: simpay.list_refunds("ch_1"),
    ],
    ids=["init_db", "create_refund", "get_refund", "list_refunds"],
)
def test_every_connection_is_closed(monkeypatch, call):
    opened = []
    real_connect = simpay.connect

    def tracking_connect():
        conn = real_connect()
        opened.append(conn)
        return conn

    monkeypatch.setattr(simpay, "connect", tracking_connect)

    call()

    assert opened
    for conn in opened:
        with pytest.raises(sqlite3.ProgrammingError):
            conn.execute("SELECT 1")
