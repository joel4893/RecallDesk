# RecallDesk

[![tests](https://github.com/joel4893/RecallDesk/actions/workflows/tests.yml/badge.svg)](https://github.com/joel4893/RecallDesk/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)

**Memory for context. Governance for action. Evidence for truth.**

https://github.com/user-attachments/assets/f83e5dcd-3685-43b6-a46e-c43a23e1357b

**Read the write-up:** [Memory Isn't Truth: Building an AI Support Agent That Verifies Before It Acts](https://dev.to/joel_35ee4a2e1029ab3be255/memory-isnt-truth-building-an-ai-support-agent-that-verifies-before-it-acts-2nh7)

RecallDesk is a memory-powered AI customer-support agent that remembers customer interactions across sessions and executes consequential actions through a governed execution layer.

Built for **Hack With Hyderabad 4.0**, RecallDesk combines Hindsight, Groq, Invoke and a simulated payment provider to demonstrate how AI agents can deliver continuity without sacrificing execution safety.

![The RecallDesk support desk just after an owner approved the ORD-1045 refund in Invoke](docs/desk-refund-approved.png)

*The support desk just after an owner approved Priya's refund for ORD-1045 in Invoke. The refund is committed with Invoke's receipt, and the trace shows who cleared it. This is a frame from the demo video; the customer and payments are synthetic.*

## The Problem

Traditional AI customer-support agents often operate with limited conversational context. When a customer returns, they may need to repeat their issue, explain previous interactions and ask again about unresolved actions.

Persistent memory helps, but remembering what an agent previously said does not establish whether an action actually happened.

RecallDesk addresses both problems:

- Remember relevant customer history across sessions.
- Distinguish historical claims from verified outcomes.
- Route consequential operations through governed execution.
- Verify transaction outcomes against the provider's actual records.
- Preserve verified results for future customer interactions.

## How It Works

RecallDesk separates memory, reasoning and execution into distinct components.

| Component | Responsibility |
|---|---|
| **Hindsight** | Persistent customer memory, recall and reflection |
| **Groq** | Customer-support reasoning and response generation |
| **Invoke** | Agent identity, permissions, policies, approvals, execution and audit receipts |
| **SimPay** | Local simulated payment provider and transaction records |
| **FastAPI** | Application API connecting the components |

### Architecture

```mermaid
flowchart TD
    A[Customer] --> B[RecallDesk API]
    B --> C[Hindsight Memory]
    B --> D[Groq Agent]
    B --> E[Live Verification]
    E --> F[Invoke SDK]
    D --> B
    F --> G[Invoke Execution Gateway]
    G --> H[Policy and Approval]
    H --> I[SimPay MCP Server]
    I --> J[SQLite Transaction Store]
    I --> G
    G --> F
    F --> B
    B --> C
    B --> K[Customer Response]
```

### The Core Workflow

1. A customer reports a duplicate payment.
2. Hindsight retains the interaction, customer context and communication preferences.
3. When the customer returns, RecallDesk retrieves relevant historical memories.
4. For identifiable refund-status inquiries, the backend retrieves the current provider record through Invoke.
5. Groq generates a response using historical context and current verification evidence.
6. Verified outcomes are retained in Hindsight for future sessions.

### Governed Execution

Refund operations are not executed directly by the language model.

Instead:

1. RecallDesk submits a refund request through the Invoke Python SDK.
2. Invoke evaluates the agent's identity, permissions and applicable policies.
3. Workspace policy holds the refund for human approval. RecallDesk's agent key can request a refund but cannot approve one: only a workspace owner or admin can.
4. Once approved, Invoke routes the operation to SimPay through MCP.
5. SimPay records the simulated refund.
6. RecallDesk independently retrieves and validates the provider record.
7. The verified outcome is retained in Hindsight.

An unknown outcome is never treated as a confirmed failure or success.

## Demonstration: ORD-1042

RecallDesk uses a synthetic customer scenario involving Priya Sharma.

**Initial situation**

Priya reports a duplicate payment of ₹2,000 for order `ORD-1042`. The original payment investigation has an unknown outcome because the provider response was lost.

**Execution**

RecallDesk requests a simulated refund through Invoke. Workspace policy holds `pay.create_refund` for human approval, so RecallDesk returns `pending_approval` and no money moves. A workspace owner approves the request in Invoke, and SimPay then records the refund.

**Verification**

RecallDesk retrieves the provider record through Invoke's read-only `pay.get_refund` tool.

The provider confirms:

| Field | Result |
|---|---|
| Order | ORD-1042 |
| Amount | ₹2,000 |
| Currency | INR |
| Provider status | succeeded |
| Provider reference | sim_531fb6cbd2ac461f |

Invoke supplies an execution receipt, and RecallDesk retains the verified outcome in Hindsight.

**Returning customer**

In a fresh conversation, RecallDesk recalls the previous case, checks the current provider state and accurately explains that the refund succeeded.

No second refund is required.

## The Support Desk

RecallDesk serves a support desk at `http://127.0.0.1:8000/`, built with plain HTML, CSS and JavaScript (no build step). It has three panes:

- **Inbox:** Priya's conversation and her demo orders. Each order shows its refund state as Invoke reports it: not requested, held, or refunded.
- **Conversation:** you play Priya. Each reply from RecallDesk shows how many memories it used and whether it checked the provider.
- **Evidence:** select a reply to see its sources. You see the Hindsight memories it recalled and, for a refund question, the SimPay record compared field by field (refund ref, charge, amount, currency) with its Invoke receipt. The Refund tab requests a refund, then shows Invoke's trace as the refund moves from held for owner approval to committed with a receipt.

The desk can request a refund but cannot approve one. A workspace owner approves it in Invoke, and the desk updates without a reload. Each demo order can be refunded once, so the dataset has four: `ORD-1042` to `ORD-1045`.

The desk shows failures instead of hiding them. The top bar checks Groq, Hindsight, Invoke and SimPay. If Groq doesn't answer, there is no reply and the desk says so. If Hindsight doesn't answer, RecallDesk still replies, but the reply is marked as written without memory. Agent key fragments in Invoke's trace are masked before they reach the page.

## Technology Stack

**Backend:** Python, FastAPI

**AI:** Groq API, `openai/gpt-oss-120b`

**Memory:** Hindsight

**Execution and governance:** Invoke Python SDK

**Tool integration:** Model Context Protocol (MCP), FastMCP

**Storage:** SQLite

## Project Structure

```text
RecallDesk/
├── app/
│   ├── main.py
│   ├── agent.py
│   ├── memory.py
│   ├── execution.py
│   ├── status.py         # service checks for the desk's top bar
│   └── static/           # the support desk: index.html, app.css, app.js
├── services/
│   └── simpay/
│       └── server.py
├── scripts/
│   └── memory_test.py
├── tests/                # 140 tests, no API keys needed
├── .github/workflows/
│   └── tests.yml         # runs the tests on every push
├── docs/                 # README screenshot
├── data/                 # created at runtime, git-ignored
├── requirements.txt
├── requirements-dev.txt
├── pytest.ini
├── .env.example
├── LICENSE
└── README.md
```

## Running Locally

### Prerequisites

- Python 3.12+
- A Groq API key
- Hindsight API access
- A local Invoke repository with the SimPay observer registered
- Git

### 1. Clone RecallDesk

```bash
git clone https://github.com/joel4893/RecallDesk.git
cd RecallDesk
```

### 2. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

Install the local Invoke SDK from your Invoke repository:

```bash
pip install -e /path/to/Invoke/sdk/python
```

### 4. Configure environment variables

Copy the example file:

```bash
cp .env.example .env
```

Then fill in `GROQ_API_KEY`, `HINDSIGHT_API_KEY`, `INVOKE_WORKSPACE_ID` and `INVOKE_API_KEY` (use a dedicated agent API key for RecallDesk). `.env.example` documents every variable, and `INVOKE_API_URL` already points at the local Invoke instance (`http://127.0.0.1:8001`).

Never commit `.env` or expose API credentials.

### 5. Start Invoke

In a separate terminal, from your local Invoke repository:

```bash
source .venv/bin/activate

INVOKE_ENV=development \
HOST=127.0.0.1 \
PORT=8001 \
python main.py
```

The development environment is for local demonstration only.

Create a workspace and dedicated RecallDesk agent, configure its tool permissions, and register the SimPay MCP connector.

### 6. Start SimPay

In another terminal:

```bash
source .venv/bin/activate

export SIMPAY_DB_PATH="$HOME/.local/share/recalldesk/simpay.sqlite3"

python -m services.simpay.server
```

SimPay runs at:

`http://127.0.0.1:8002/mcp`

### 7. Start RecallDesk

```bash
source .venv/bin/activate

python -m uvicorn app.main:app \
  --host 127.0.0.1 \
  --port 8000
```

Support desk:

`http://127.0.0.1:8000/`

API documentation:

`http://127.0.0.1:8000/docs`

## Running the Tests

The test suite needs no API keys and no running services. GitHub Actions runs it on Python 3.12 and 3.13 on every push. Groq, Hindsight and Invoke are replaced with in-process fakes, and SimPay runs against a temporary database.

```bash
pip install -r requirements-dev.txt
pytest
```

The 140 tests cover:

- **Governed execution:** every Invoke outcome (committed, approval required, outcome unknown, denied, error) maps to an honest status, and retries reuse one idempotency key.
- **Verification:** a refund counts as confirmed only when the Invoke receipt is verified and the provider record matches the order, charge, amount and currency. Anything unproven stays `unknown`.
- **Memory:** verified outcomes are saved to Hindsight once, failed saves are retried, and a failed save never hides a confirmed refund.
- **Email guard:** answers that promise unavailable email are replaced, while the verified outcome is kept.
- **API and SimPay:** status codes, input validation, no leaked error details, and every database connection closed.
- **Support desk:** refund status read back from Invoke without creating anything, key fragments masked, service checks that time out instead of hanging, and honest replies when Groq or Hindsight is down.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Support desk |
| GET | `/health` | Service health |
| POST | `/chat` | Customer conversation |
| GET | `/customer-brief` | Generate a customer support handoff |
| POST | `/demo/refunds/request` | Request a governed simulated refund |
| GET | `/demo/refunds/{order_id}/verify` | Independently verify refund status |
| GET | `/demo/refunds/{order_id}/status` | Read-only: where a refund stands in Invoke, with its trace |
| GET | `/demo/orders` | The synthetic demo orders |
| GET | `/demo/services` | Whether Groq, Hindsight, Invoke and SimPay answer |

Example customer conversation:

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Can you check my refund for order ORD-1042?"
  }'
```

## Why Hindsight Is Central

Hindsight is not simply used to store chat transcripts.

It enables RecallDesk to preserve customer context across sessions, retrieve previous issues and preferences, and synthesize support handoffs.

More importantly, RecallDesk distinguishes between:

- What the customer previously reported.
- What the agent previously said.
- What was requested but not confirmed.
- What the payment provider currently confirms.

This distinction prevents conversational memory from becoming an authority for consequential actions.

## Why Invoke Is Central

Hindsight tells RecallDesk what happened before. Invoke decides what the agent is allowed to do now, and proves what actually happened.

Every provider call in RecallDesk, both executing a refund and verifying one, goes through Invoke. Each call ends in an explicit outcome, and RecallDesk handles every one deliberately:

| Invoke outcome | RecallDesk response |
|---|---|
| Executed, with a receipt | `committed` (HTTP 200), including the receipt number |
| Approval required | `pending_approval` (HTTP 202): nothing happens until a human approves |
| Denied by policy | `denied` (HTTP 403), including the policy decision |
| Outcome unknown | `unknown` (HTTP 202), telling the caller not to submit a new refund |
| Any other Invoke error | `error` (HTTP 502), with details kept in server logs |

What this gives the agent:

- **Human approval before money moves.** Workspace policy holds every `pay.create_refund` call until a person approves it in Invoke. The agent cannot approve its own refund: approving takes an owner or admin key, and RecallDesk runs on an agent key. The read-only tools, `pay.get_refund` and `pay.list_refunds`, run without approval.
- **One action, one effect.** Each refund carries a stable idempotency key (`recalldesk:refund:<order_id>`). A retry returns the original receipt instead of creating a second refund.
- **Honest uncertainty.** If Invoke cannot confirm whether an action completed, RecallDesk says so instead of guessing or retrying blindly.
- **Separate read and write paths.** Verification uses the read-only `pay.get_refund` tool without a fixed idempotency key, so every check fetches the provider's current state.
- **Receipts as evidence.** RecallDesk records a refund outcome in memory only when Invoke's receipt is verified and the provider record matches the expected order, charge, amount and currency.
- **An audit trail.** Every governed action is attributed to the RecallDesk agent and recorded with an execution receipt.

## Safety and Design Principles

- The language model does not directly execute payment operations.
- Refunds require human approval through Invoke, and the agent cannot approve its own requests.
- Agent permissions restrict available tools.
- Idempotency keys protect repeated execution requests.
- Provider status is independently checked.
- Uncertain outcomes remain uncertain until verified.
- Customer messages cannot directly specify arbitrary payment amounts or provider references.
- SimPay uses synthetic transactions and does not move real money.

## Current Limitations

RecallDesk is a hackathon prototype.

- SimPay is a simulated payment provider, not a real financial integration.
- The current demonstration uses a fixed synthetic customer and order dataset.
- Email delivery is not implemented.
- The local Invoke integration requires a separately running Invoke instance and configured workspace.
- Historical memory retrieval can contain duplicate or outdated facts; current verified provider evidence takes precedence.
- Production authentication, receipt signing and deployment hardening require additional configuration.

## The Vision

Customer-support agents should not have to start from zero every time someone returns.

They should remember what matters, understand what remains unresolved, distinguish claims from evidence and act only within clearly defined boundaries.

RecallDesk explores what that experience looks like when persistent memory and governed execution work together.

**Remember the customer. Verify the outcome. Act responsibly.**

## License

RecallDesk is released under the [MIT License](LICENSE).
