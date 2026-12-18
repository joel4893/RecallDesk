"""The chat agent: memory handling and when to run a live provider check."""

import logging

import pytest

from app import agent


def test_chat_returns_answer_memories_and_saves_the_turn(chat):
    response = chat("Your case is noted.", memories=("Priya prefers email updates.",))

    assert response["answer"] == "Your case is noted."
    assert response["memory_count"] == 1
    assert response["memories_used"][0]["text"] == "Priya prefers email updates."
    assert response["memory_saved"] is True
    assert "SUPPORT CONVERSATION RECORD" in chat.saved[0]
    assert "not independently" in chat.saved[0]


def test_a_failed_memory_save_does_not_lose_the_answer(chat, monkeypatch, caplog):
    def hindsight_down(content):
        raise RuntimeError("Hindsight is unavailable")

    monkeypatch.setattr(agent, "retain_interaction", hindsight_down)

    with caplog.at_level(logging.ERROR, logger="app.agent"):
        response = chat("Your case is noted.")

    assert response["answer"] == "Your case is noted."
    assert response["memory_saved"] is False
    assert "Could not save" in caplog.text


def test_an_empty_model_answer_is_an_error(chat):
    with pytest.raises(RuntimeError):
        chat("")


@pytest.mark.parametrize(
    ("message", "checks_provider"),
    [
        ("Can you check the status of my refund for ORD-1042?", True),
        ("Has my refund for ord-1042 been processed?", True),
        ("Did my ORD-1042 payment go through? Please confirm.", True),
        # The desk's suggestion chips, word for word.
        ("Did my refund for ORD-1042 go through? Last time nobody could tell me.", True),
        ("What's the status of my refund for ORD-1043?", True),
        ("I was charged twice for ORD-1042. Can you refund the duplicate?", False),
        ("Did my refund go through?", False),  # no order number
        ("I want a refund for ORD-1042.", False),  # not a status question
        ("What is the status of ORD-1042 shipping?", False),  # not about payment
    ],
)
def test_live_check_runs_only_for_refund_status_questions(monkeypatch, message, checks_provider):
    checked = []

    def fake_verify(order_id):
        checked.append(order_id)
        return {"status": "confirmed"}

    monkeypatch.setattr(agent, "verify_demo_refund", fake_verify)

    result = agent._get_live_verification(message)

    assert (result is not None) is checks_provider
    named = agent.ORDER_PATTERN.search(message)
    assert checked == ([named.group(0).upper()] if checks_provider else [])


def test_a_failed_live_check_is_reported_as_unknown(monkeypatch):
    def broken_verify(order_id):
        raise RuntimeError("Invoke unreachable")

    monkeypatch.setattr(agent, "verify_demo_refund", broken_verify)

    result = agent._get_live_verification("Can you check my refund for ORD-1042?")

    assert result == {
        "order_id": "ORD-1042",
        "status": "unknown",
        "reason": "verification_error",
    }
