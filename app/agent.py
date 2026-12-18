import json
import logging
import os
import re
from pathlib import Path

from dotenv import load_dotenv
from groq import Groq

from app.execution import verify_demo_refund
from app.memory import (
    recall_interactions,
    reflect_on_customer,
    retain_interaction,
)

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

logger = logging.getLogger(__name__)

MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")
api_key = os.getenv("GROQ_API_KEY")

if not api_key:
    raise RuntimeError("GROQ_API_KEY is missing")

groq = Groq(api_key=api_key)


class ServiceUnavailable(Exception):
    """A live dependency failed. Says which one, so the desk can say so plainly."""

    def __init__(self, service: str, message: str):
        super().__init__(message)
        self.service = service
        self.message = message


NO_MEMORY_CONTEXT = (
    "Memory was unavailable for this reply: Hindsight did not answer. "
    "Do not imply that you remember anything about this customer."
)

ORDER_PATTERN = re.compile(r"\bORD-\d+\b", re.IGNORECASE)

SYSTEM_PROMPT = """
You are RecallDesk, an AI customer-support agent for a fictional
e-commerce business.

Your job is to help returning customers using persistent memory
and independently verified information.

EVIDENCE RULES:

1. Retrieved Hindsight memories are historical context, not
   automatically verified facts.
2. A current provider verification result obtained through Invoke
   is authoritative for the transaction it identifies.
3. Current verified evidence overrides older or conflicting
   memories about that transaction.
4. Distinguish historical uncertainty from the current outcome.
5. Never claim that an action was performed unless its execution
   result confirms it.
6. Never invent provider communication, reopened inquiries,
   approvals, refunds or other actions.
7. Never initiate a refund merely because the customer asks about
   its status.
8. Never treat an LLM-generated statement as payment evidence.
9. If the provider outcome is unknown, say it remains unconfirmed.
10. If no live verification was performed, do not imply that it was.
11. Use customer preferences from relevant memory when appropriate.
12. Be concise, natural and professional.

ORDER RULES:

- Each memory and each verification result is about the order it
  names. Never apply one order's history to a different order.
- If nothing in memory or verification is about the order the
  customer names, say you have no earlier history for that order.

ACTION RULES:

- You cannot act on an order. You cannot request, submit, reopen
  or approve a refund, open an inquiry, ticket or escalation,
  forward or log a request, or contact the payment provider. Never
  offer to, and never ask the customer whether you should.
- The support team sees this conversation in the support desk.
- A human support agent may request a refund. Each request is then
  held until an owner approves it in Invoke.
- When a customer asks for a refund, say that you can't issue it
  yourself, that the support team can see this conversation and a
  support agent can request it, and that it then needs an owner's
  approval. Never say that it will be requested, approved or paid,
  or when.

When a verified refund result is provided:
- confirmed: explain that the refund succeeded.
- not_happened: explain that the provider confirmed it did not happen.
- unknown: explain that the outcome cannot currently be confirmed.

EMAIL AND FOLLOW-UP RULES:

- Email sending is NOT available.
- Never promise to send, schedule or deliver an email.
- Never claim an email has been sent.
- You may acknowledge the customer's email preference.
- Say that email delivery is not enabled in this demo if relevant.

RECEIPT RULES:

- Invoke verification receipts are internal audit receipts.
- They are not payment receipts.
- Never describe an Invoke receipt as a financial receipt.
- The provider reference identifies the simulated refund.

Do not expose internal credentials or sensitive infrastructure details.
"""

STATUS_TERMS = (
    "status",
    "where is",
    "where's",
    "what happened",
    "has it",
    "was it",
    "did it",
    "received",
    "processed",
    "check",
    "confirm",
    "refunded",
    "go through",
    "went through",
    "gone through",
    "come through",
    "came through",
)

# --- Email safety guard -------------------------------------------------
# Email sending is not available, so answers must not promise or claim it.
# Refusals ("I can't send", "I will not email") deliberately don't match:
# only the helper words listed here may sit between the subject and verb.

_EMAIL_PROMISE = re.compile(
    r"\b(?:i|we|our(?:\s+\w+)?\s+team|the\s+team|someone)"
    r"(?:['’](?:ll|ve|d)"                          # I'll, we've, I'd
    r"|['’](?:re|m)\s+going\s+to"                  # we're / I'm going to
    r"|\s+(?:will|shall|have|has|can|could|would"
    r"|am\s+going\s+to|are\s+going\s+to|is\s+going\s+to))?"
    r"(?:\s+(?:also|now|just|then|soon|be|be\s+happy\s+to"
    r"|go\s+ahead\s+and)){0,2}"
    r"\s+(?:send|sent|sending|e-?mail(?:ed|ing)?|notif(?:y|ied|ying)"
    r"|forward(?:ed|ing)?|reach(?:ed|ing)?\s+out)\b",
    re.IGNORECASE,
)

# "You'll receive an email", "you should get a confirmation email".
_EMAIL_RECEIVE = re.compile(
    r"\byou(?:['’]ll|\s+will|\s+should)\s+(?:soon\s+)?(?:receive|get)\s+"
    r"(?:\w+\s+){0,3}?e-?mails?\b",
    re.IGNORECASE,
)

# "An email has been sent", "updates will be sent". Ignored when negated
# earlier in the same sentence ("...so no email has been sent").
_EMAIL_SENT_CLAIM = re.compile(
    r"\b(?:e-?mails?|confirmations?|notifications?|updates?|receipts?)\b"
    r"[^.!?\n]{0,30}?"
    r"\b(?:has|have|was|were|will\s+be|is\s+being|are\s+being)\s+"
    r"(?:been\s+)?(?:sent|e-?mailed|forwarded)\b",
    re.IGNORECASE,
)

_NEGATION = re.compile(r"\b(?:no|not|never|nothing)\b|n['’]t\b", re.IGNORECASE)

_EMAIL_PREFERENCE = re.compile(
    r"\bprefer\w*\b[^.!?\n]{0,40}\be-?mail"
    r"|\be-?mail\b[^.!?\n]{0,40}\bprefer\w*"
    r"|\b(?:by|via|over)\s+e-?mail\b"
    r"|\be-?mail\s+me\b",
    re.IGNORECASE,
)


def _promises_unavailable_email(answer: str) -> bool:
    """True if the answer promises or claims an email/notification action."""
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", answer):
        if _EMAIL_PROMISE.search(sentence) or _EMAIL_RECEIVE.search(sentence):
            return True

        claim = _EMAIL_SENT_CLAIM.search(sentence)
        if claim and not _NEGATION.search(sentence[:claim.end()]):
            return True

    return False


def _email_safe_answer(verification, mentions_email_preference: bool) -> str:
    """Deterministic replacement that keeps the verified refund outcome."""
    parts = []

    if verification:
        order_id = verification.get("order_id", "your order")
        status = verification.get("status")

        if status == "confirmed":
            parts.append(
                f"I checked the current payment-provider record for order "
                f"{order_id}. Your refund is confirmed as successfully processed."
            )
        elif status == "not_happened":
            parts.append(
                f"I checked the current payment-provider record for order "
                f"{order_id}. The provider confirms that this refund did not happen."
            )
        elif status == "rejected":
            parts.append(
                f"I couldn't find order {order_id} in this demo, so I can't "
                f"check its refund status."
            )
        else:
            parts.append(
                f"I checked order {order_id}, but the refund outcome can't be "
                f"confirmed right now, so it remains unconfirmed."
            )

    if mentions_email_preference:
        parts.append("I can see that you prefer email updates.")

    parts.append(
        "Email sending isn't enabled in this demo, so no email has been sent."
    )

    return " ".join(parts)


def _get_live_verification(message: str):
    """Only perform a live lookup for identifiable refund-status inquiries."""

    order_match = ORDER_PATTERN.search(message)

    if not order_match:
        return None

    lowered = message.lower()

    mentions_payment = any(
        term in lowered
        for term in ("refund", "payment", "transaction")
    )

    asks_status = any(
        term in lowered
        for term in STATUS_TERMS
    )

    if not mentions_payment or not asks_status:
        return None

    order_id = order_match.group(0).upper()

    try:
        result = verify_demo_refund(order_id)

        return {
            "order_id": order_id,
            **result,
        }

    except Exception:
        logger.exception(
            "Live refund verification failed for %s",
            order_id,
        )

        return {
            "order_id": order_id,
            "status": "unknown",
            "reason": "verification_error",
        }


def respond_to_customer(message: str) -> dict:
    # 1. Retrieve historical context. If Hindsight fails, still answer, but
    # without memory, and say so in the response instead of hiding it.
    try:
        recall_result = recall_interactions(message)
        recalled = recall_result.results[:8]
        memory_recall_ok = True
    except Exception:
        logger.exception("Hindsight recall failed")
        recalled = []
        memory_recall_ok = False

    memories = [
        {
            "type": str(getattr(item, "type", "memory")),
            "text": str(item.text),
        }
        for item in recalled
    ]

    memory_context = "\n\n".join(
        f"[{item['type']}] {item['text']}"
        for item in memories
    )

    if not memory_recall_ok:
        memory_context = NO_MEMORY_CONTEXT
    elif not memory_context:
        memory_context = "No relevant historical memories found."

    # 2. Obtain authoritative current evidence when appropriate.
    verification = _get_live_verification(message)

    verification_context = (
        json.dumps(verification, ensure_ascii=False, indent=2)
        if verification
        else "No live provider verification was performed."
    )

    # 3. Give Groq both sources, with an explicit evidence hierarchy.
    try:
        completion = groq.chat.completions.create(
            model=MODEL,
            messages=[
                {
                    "role": "system",
                    "content": (
                        SYSTEM_PROMPT
                        + "\n\nHISTORICAL CUSTOMER MEMORY:\n"
                        + memory_context
                        + "\n\nCURRENT PROVIDER VERIFICATION:\n"
                        + verification_context
                        + "\n\nUse current verified evidence over historical claims."
                    ),
                },
                {
                    "role": "user",
                    "content": message,
                },
            ],
            temperature=0.2,
            max_completion_tokens=500,
        )
    except Exception:
        logger.exception("Groq completion failed")
        raise ServiceUnavailable(
            "groq",
            "Groq didn't answer, so there's no reply. Nothing was saved.",
        ) from None

    answer = completion.choices[0].message.content

    if not answer:
        raise RuntimeError("The model returned an empty response")

    # Do not let the model promise unavailable email actions.
    if _promises_unavailable_email(answer):
        logger.warning("Email guard replaced model answer: %r", answer)

        mentions_email_preference = bool(
            _EMAIL_PREFERENCE.search(message)
            or _EMAIL_PREFERENCE.search(memory_context)
        )

        answer = _email_safe_answer(verification, mentions_email_preference)

    # 4. Retain the conversation, clearly distinguishing it from
    # independently verified provider evidence. The customer still gets
    # the answer if this fails; the response reports memory_saved=False.
    try:
        _retain_conversation(message, answer, verification)
        memory_saved = True
    except Exception:
        logger.exception("Could not save the conversation to Hindsight")
        memory_saved = False

    return {
        "answer": answer,
        "memories_used": memories,
        "memory_count": len(memories),
        "memory_recall_ok": memory_recall_ok,
        "memory_saved": memory_saved,
        "live_verification": verification,
    }


def _retain_conversation(message: str, answer: str, verification) -> None:
    retain_interaction(
        content=f"""
SUPPORT CONVERSATION RECORD

Customer message:
{message}

Agent response:
{answer}

Live provider verification:
{json.dumps(verification, ensure_ascii=False) if verification else "Not performed"}

IMPORTANT:
The conversation and agent response are not independently
verified transaction facts.

Only the authoritative provider verification result can establish
the current refund outcome.
"""
    )


def generate_customer_brief() -> str:
    result = reflect_on_customer(
        """
        Prepare a support handoff for this customer.

        Summarize:
        - Previous issues
        - Verified resolutions
        - Unresolved commitments
        - Customer preferences
        - Important context for the next support agent

        Distinguish historical uncertainty from current verified
        outcomes. Never invent information.
        """
    )

    return result.text
