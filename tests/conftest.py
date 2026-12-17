"""Shared test setup.

The suite never calls Groq, Hindsight or Invoke and never uses real keys.
These placeholders are set before any app module is imported, and
load_dotenv() does not override variables that are already set, so a local
.env file is ignored. Service URLs point at a closed local port, so an
accidental real call fails immediately instead of reaching a live service.
"""

import os
import tempfile
from pathlib import Path
from types import SimpleNamespace

DEAD_URL = "http://127.0.0.1:9"

os.environ.update(
    {
        "GROQ_API_KEY": "test-groq-key",
        "GROQ_BASE_URL": DEAD_URL,
        "HINDSIGHT_API_KEY": "test-hindsight-key",
        "HINDSIGHT_BASE_URL": DEAD_URL,
        "INVOKE_API_KEY": "test-invoke-key",
        "INVOKE_API_URL": DEAD_URL,
        # SimPay creates its database on import, so give it a throwaway path.
        "SIMPAY_DB_PATH": str(
            Path(tempfile.mkdtemp(prefix="simpay-test-")) / "simpay.sqlite3"
        ),
    }
)

import pytest  # noqa: E402

from app import execution, memory  # noqa: E402


class FakeInvoke:
    """Stands in for the Invoke client and records every call it receives."""

    def __init__(self, output=None, verified=True, error=None):
        self.output = output
        self.verified = verified
        self.error = error
        self.calls = []

    def call(self, **kwargs):
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error
        return SimpleNamespace(
            effect_id="eff_test",
            receipt=SimpleNamespace(number="#rcpt01", verified=self.verified),
            output={"structuredContent": self.output},
        )


@pytest.fixture
def use_invoke(monkeypatch):
    """Install a FakeInvoke: use_invoke(output=..., verified=..., error=...)."""

    def install(**kwargs):
        fake = FakeInvoke(**kwargs)
        monkeypatch.setattr(execution, "get_invoke", lambda: fake)
        return fake

    return install


@pytest.fixture
def memory_store(tmp_path, monkeypatch):
    """Isolate the memory-event database and capture Hindsight writes."""
    monkeypatch.setattr(execution, "ROOT", tmp_path)

    store = SimpleNamespace(saved=[], fail_next=False)

    def fake_retain(content):
        if store.fail_next:
            store.fail_next = False
            raise RuntimeError("Hindsight is unavailable")
        store.saved.append(content)

    monkeypatch.setattr(memory, "retain_interaction", fake_retain)
    return store


@pytest.fixture
def chat(monkeypatch):
    """Run one chat turn with a scripted model answer and no live services.

    chat(model_answer, verification=None, message="test", memories=())
    returns the /chat response dict; chat.saved holds what was retained.
    """
    from app import agent

    saved = []
    monkeypatch.setattr(agent, "retain_interaction", lambda content: saved.append(content))

    def run(model_answer, verification=None, message="test", memories=()):
        results = [SimpleNamespace(type="world", text=text) for text in memories]
        reply = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=model_answer))]
        )
        monkeypatch.setattr(
            agent, "recall_interactions", lambda query: SimpleNamespace(results=results)
        )
        monkeypatch.setattr(agent, "_get_live_verification", lambda msg: verification)
        monkeypatch.setattr(
            agent,
            "groq",
            SimpleNamespace(
                chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: reply))
            ),
        )
        return agent.respond_to_customer(message)

    run.saved = saved
    return run
