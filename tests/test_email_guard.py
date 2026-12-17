"""The deterministic email guard: email is not available, so never promise it."""

import logging

import pytest

from app.agent import _promises_unavailable_email

CONFIRMED = {"order_id": "ORD-1042", "status": "confirmed"}
NOT_HAPPENED = {"order_id": "ORD-1042", "status": "not_happened"}
UNKNOWN = {"order_id": "ORD-1042", "status": "unknown", "reason": "provider_outcome_unsettled"}
REJECTED = {"order_id": "ORD-9999", "status": "rejected", "reason": "unknown_demo_order"}

BREAKS_THE_RULES = [
    "I'll send you an email once it's processed.",
    "We will email you a confirmation.",
    "I've emailed you the details.",
    "You'll receive an email confirmation shortly.",
    "I've sent the confirmation to your inbox.",
    "Our team will send you an update by email tomorrow.",
    "I'd be happy to send you an email summary.",
    "I'll be sending updates to your inbox.",
    "An email confirmation has been sent to you.",
    "Our support team will reach out to you.",
    "I can email you the receipt.",
    "Updates will be sent to your email address.",
    "We're going to notify you when it's done.",
]

FOLLOWS_THE_RULES = [
    "I see you prefer email updates, but email sending isn't enabled in this demo.",
    (
        "Your ORD-1042 refund can't be confirmed yet; the provider still shows it as pending. "
        "I can't send emails in this demo."
    ),
    (
        "The provider confirmed the ORD-1042 refund did not happen. "
        "If you'd like, I can explain your options."
    ),
    "Your refund for ORD-1042 is confirmed. Provider reference: sim_123.",
    "Email sending isn't enabled in this demo, so no email has been sent.",
    "I can't send emails in this demo, but your refund is confirmed.",
    "I will not send any email because it isn't enabled.",
    "You'll receive your refund within 5-7 business days.",
    "Your refund was sent back to your original card.",
    "I can see that you prefer email updates.",
    "I haven't sent any emails.",
    "Please check your email inbox for any bank notices.",
]

PROMISE = "I'll send you an email once it's processed."


@pytest.mark.parametrize("answer", BREAKS_THE_RULES)
def test_answers_that_promise_email_are_replaced(chat, answer):
    assert chat(answer)["answer"] != answer


@pytest.mark.parametrize("answer", FOLLOWS_THE_RULES)
def test_answers_that_follow_the_rules_are_kept(chat, answer):
    assert chat(answer, UNKNOWN)["answer"] == answer


@pytest.mark.parametrize(
    ("verification", "outcome"),
    [
        (CONFIRMED, "confirmed as successfully processed"),
        (NOT_HAPPENED, "did not happen"),
        (UNKNOWN, "remains unconfirmed"),
        (REJECTED, "couldn't find order ORD-9999"),
        (None, "Email sending isn't enabled in this demo"),
    ],
    ids=["confirmed", "not-happened", "unknown", "rejected", "no-verification"],
)
def test_replacement_keeps_the_verified_outcome(chat, verification, outcome):
    answer = chat(PROMISE, verification)["answer"]

    assert outcome in answer
    assert answer.endswith("so no email has been sent.")
    assert not _promises_unavailable_email(answer)


@pytest.mark.parametrize(
    ("message", "memories", "mentioned"),
    [
        ("test", (), False),
        ("test", ("Priya prefers email updates over phone calls.",), True),
        ("Can you email me when ORD-1042 is refunded?", (), True),
        ("test", ("Customer's email address is on file.",), False),
    ],
    ids=["no-evidence", "memory-says-prefers-email", "customer-asks-email-me", "address-only"],
)
def test_email_preference_is_mentioned_only_with_evidence(chat, message, memories, mentioned):
    answer = chat(PROMISE, CONFIRMED, message=message, memories=memories)["answer"]

    assert ("prefer email" in answer) is mentioned


def test_replacement_is_logged_and_saved_to_memory(chat, caplog):
    with caplog.at_level(logging.WARNING, logger="app.agent"):
        answer = chat(PROMISE, CONFIRMED)["answer"]

    assert PROMISE in caplog.text
    assert answer in chat.saved[-1]
    assert PROMISE not in chat.saved[-1]


def test_no_warning_when_the_answer_is_fine(chat, caplog):
    with caplog.at_level(logging.WARNING, logger="app.agent"):
        chat("Your refund for ORD-1042 is confirmed.", CONFIRMED)

    assert caplog.text == ""
