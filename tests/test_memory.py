"""Hindsight access: every call runs on one thread, whichever thread asks."""

import threading
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

from app import memory


def test_hindsight_calls_from_any_thread_run_on_the_same_thread(monkeypatch):
    # The real client binds its HTTP session to the first caller's event
    # loop, so calls from FastAPI's worker threads must not reach it directly.
    ran_on = []

    def record(**kwargs):
        ran_on.append(threading.current_thread().name)
        return SimpleNamespace(results=[])

    fake = SimpleNamespace(recall=record, retain=record, reflect=record, get_version=record)
    monkeypatch.setattr(memory, "client", fake)

    calls = [
        lambda: memory.recall_interactions("refund"),
        lambda: memory.retain_interaction("note"),
        lambda: memory.reflect_on_customer("brief"),
        memory.get_version,
    ]
    for call in calls:
        with ThreadPoolExecutor(max_workers=1) as caller:  # a new thread each time
            caller.submit(call).result()

    assert len(ran_on) == 4
    assert len(set(ran_on)) == 1
    assert ran_on[0].startswith("hindsight")
