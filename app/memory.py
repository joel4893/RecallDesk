import os

from dotenv import load_dotenv
from hindsight_client import Hindsight

load_dotenv()

API_KEY = os.getenv("HINDSIGHT_API_KEY")
BASE_URL = os.getenv(
    "HINDSIGHT_BASE_URL",
    "https://api.hindsight.ai"
)

if not API_KEY:
    raise RuntimeError("HINDSIGHT_API_KEY is missing")

# One memory bank for our synthetic demo customer.
BANK_ID = "recalldesk-priya-demo"

client = Hindsight(
    base_url=BASE_URL,
    api_key=API_KEY
)


def create_memory_bank():
    return client.create_bank(
        bank_id=BANK_ID,
        name="RecallDesk - Priya Sharma",
        background=(
            "You are storing customer support history for "
            "a synthetic e-commerce customer. Remember "
            "customer issues, preferences, previous actions, "
            "verified outcomes and unresolved commitments. "
            "Distinguish confirmed facts from uncertain outcomes."
        )
    )


def retain_interaction(content: str):
    return client.retain(
        bank_id=BANK_ID,
        content=content,
        context="Customer support interaction"
    )


def recall_interactions(query: str):
    return client.recall(
        bank_id=BANK_ID,
        query=query,
        budget="mid"
    )


def reflect_on_customer(query: str):
    return client.reflect(
        bank_id=BANK_ID,
        query=query,
        budget="mid"
    )


def close():
    client.close()
