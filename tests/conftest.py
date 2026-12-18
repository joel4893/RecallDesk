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


def _answer(value):
    if isinstance(value, Exception):
        raise value
    return value


class FakeInvoke:
    """Stands in for the Invoke client and records every call it receives.

    preview and trace are what preview() and trace() return; an exception
    there is raised instead.
    """

    def __init__(self, output=None, verified=True, error=None, preview=None, trace=None):
        self.output = output
        self.verified = verified
        self.error = error
        self.preview_answer = preview
        self.trace_answer = trace
        self.calls = []

    def preview(self, tool, params, **kwargs):
        self.calls.append({"preview": tool, "params": params, **kwargs})
        return _answer(self.preview_answer)

    def trace(self, effect_id):
        self.calls.append({"trace": effect_id})
        return _answer(self.trace_answer)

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
    """Install a FakeInvoke: use_invoke(output=..., verified=..., error=...,
    preview=..., trace=...)."""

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

    chat(model_answer, verification=None, message="test", memories=(),
         recall_error=None, groq_error=None)
    returns the /chat response dict; chat.saved holds what was retained and
    chat.prompts the messages sent to the model.
    """
    from app import agent

    saved = []
    prompts = []
    monkeypatch.setattr(agent, "retain_interaction", lambda content: saved.append(content))

    def run(
        model_answer,
        verification=None,
        message="test",
        memories=(),
        recall_error=None,
        groq_error=None,
    ):
        results = [SimpleNamespace(type="world", text=text) for text in memories]
        reply = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=model_answer))]
        )

        def recall(query):
            return _answer(recall_error or SimpleNamespace(results=results))

        def complete(**kwargs):
            prompts.append(kwargs["messages"])
            return _answer(groq_error or reply)

        monkeypatch.setattr(agent, "recall_interactions", recall)
        monkeypatch.setattr(agent, "_get_live_verification", lambda msg: verification)
        monkeypatch.setattr(
            agent,
            "groq",
            SimpleNamespace(
                chat=SimpleNamespace(completions=SimpleNamespace(create=complete))
            ),
        )
        return agent.respond_to_customer(message)

    run.saved = saved
    run.prompts = prompts
    return run
