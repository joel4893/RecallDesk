# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Static HTML, CSS and vanilla JavaScript, served by RecallDesk's existing FastAPI app. No build step and no frontend framework. Chosen by the user on 2026-12-18.

## Users

The primary user is a **support lead** at a fictional e-commerce business. They supervise RecallDesk, the AI support agent, while it handles a returning customer: Priya Sharma, a synthetic demo customer. The support lead does three things:

- Reads the customer conversation, together with the evidence behind each agent answer.
- Requests consequential actions, such as a refund. Invoke holds these for a workspace owner to approve.
- Checks whether an outcome actually happened at the payment provider before anyone treats it as true.

In the demo, the presenter plays both roles. They type Priya's messages into a clearly labelled "message as Priya" input, and they act as the workspace owner who approves in Invoke's own dashboard.

The secondary audience is **hackathon judges** (Hack With Hyderabad 4.0). They watch a demo video of about two minutes and read the repository. They cannot run the stack themselves, because the local Invoke server is not public.

## Product Purpose

RecallDesk shows that an AI support agent can remember customers across sessions without treating memory as truth. Memory supplies context. Consequential actions go through a governed execution layer. Outcomes are verified against the provider's own record before they are remembered as fact.

Success means that a viewer can see, on one screen, three things for any agent answer or action: what it remembered, what it was allowed to do, and what actually happened.

## Positioning

Most memory-powered agents treat what they remember as fact. RecallDesk treats a memory as a claim. Current provider evidence, retrieved through a read-only governed tool, overrides older memories. The agent cannot approve its own money movements, and a verified outcome is written back to memory only when its receipt and provider record match.

Tagline (from the README): **Memory for context. Governance for action. Evidence for truth.**

## Operating Context

- **Runs locally.** RecallDesk on 127.0.0.1:8000, Invoke on 127.0.0.1:8001, the SimPay MCP server on 127.0.0.1:8002. It also uses Hindsight (hosted memory) and Groq (`openai/gpt-oss-120b`).
- **API:** `POST /chat`, `GET /customer-brief`, `POST /demo/refunds/request`, `GET /demo/refunds/{order_id}/verify`.
- **Refunds are held for approval.** Invoke workspace policy holds `pay.create_refund` for human approval. `pay.get_refund` and `pay.list_refunds` run without approval.
- **Approval runs the refund.** Approving takes an owner or admin key, and RecallDesk runs on an agent key. When the owner approves, Invoke executes the held refund itself and commits it with a receipt.
- **Invoke traces.** `Invoke.trace(effect_id)` returns the stages of one action (agent, identity, task, context, policy, budget, action, result, receipt), each with a label, value, detail and state.
- **One refund per order.** Each demo order can be refunded once, because the idempotency key is `recalldesk:refund:<order_id>`. Recording a new held refund needs an order that hasn't been refunded yet.

## Capabilities and Constraints

- The language model never executes payment operations directly, and a customer message cannot set a refund amount or provider reference.
- Refund outcomes:
  - **From a request:** `committed`, `pending_approval`, `unknown`, `denied`, `rejected`, `error`.
- **From verification:** `confirmed`, `not_happened`, `unknown`, `rejected`.
- An unknown outcome stays unknown until it is verified. It is never shown as a success or a failure.
- Email sending does not exist, and a deterministic guard keeps the agent from promising it.
- **Terminology:** "Invoke receipt" means an internal audit receipt, never a payment receipt. SimPay is a simulated payment provider and must always be labelled as simulated.
- **Failures are shown honestly** (decided by the user). If Groq, Hindsight, Invoke or SimPay fails, the screen says so plainly. There is no replay mode and no fabricated fallback data.

## Brand Commitments

- The name is **RecallDesk**. The tagline is above.
- Invoke, Hindsight, Groq and SimPay are each named plainly, with equal treatment, and none is presented as special (decided by the user).
- **Visual direction: the category standard.** On 2026-12-18, after two rounds of themed directions, the user chose a clean, light, three-pane support helpdesk, executed straight. The craft bar is **Intercom Inbox**: match its finish level, not its brand. Never use another product's name, logo or identity.

## Evidence on Hand

- A demo video and a dev.to write-up, both linked from README.md.
- A test suite of 114 tests that needs no keys, run in GitHub Actions.
- Real Invoke receipts from the local workspace: `#cadc70ae` for the ORD-1042 refund and `#77912744` for ORD-1043. Both were approved by the workspace owner.
- There are no real customers, testimonials, metrics or production deployments, and none may be invented. All customer data is synthetic.

## Product Principles

1. **Memory is context, not proof.** Always show where a claim came from.
2. **Uncertain stays uncertain.** Never round an unknown outcome up to success or down to failure.
3. **The agent proposes; a human approves money moves.** Make the hold, and who cleared it, visible.
4. **Show the evidence, not the adjectives.** Show receipts, provider fields and trace stages, never "AI-powered" claims.
5. **Fail in plain sight.** A broken dependency is shown, never hidden.
