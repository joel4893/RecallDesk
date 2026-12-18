import os
from concurrent.futures import ThreadPoolExecutor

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

# The sync Hindsight client runs its HTTP session on the event loop of the
# thread that first uses it, and fails ("Timeout context manager should be
# used inside a task") when a different thread calls it later. FastAPI serves
# requests from a pool of worker threads, so every call goes through this one
# thread, which keeps a single event loop for the life of the process.
_hindsight_thread = ThreadPoolExecutor(
    max_workers=1,
    thread_name_prefix="hindsight",
)


def _on_hindsight_thread(method, /, **kwargs):
    return _hindsight_thread.submit(method, **kwargs).result()


def create_memory_bank():
    return _on_hindsight_thread(
        client.create_bank,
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
    return _on_hindsight_thread(
        client.retain,
        bank_id=BANK_ID,
        content=content,
        context="Customer support interaction"
    )


def recall_interactions(query: str):
    return _on_hindsight_thread(
        client.recall,
        bank_id=BANK_ID,
        query=query,
        budget="mid"
    )


def reflect_on_customer(query: str):
    return _on_hindsight_thread(
        client.reflect,
        bank_id=BANK_ID,
        query=query,
        budget="mid"
    )


def get_version():
    return _on_hindsight_thread(client.get_version)


def close():
    _on_hindsight_thread(client.close)
