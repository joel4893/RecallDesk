// RecallDesk support desk. Plain JavaScript, no build step.
// Everything that comes from the model, from memory or from Invoke is
// inserted as text (textContent), never as HTML.

const SVG_NS = "http://www.w3.org/2000/svg";
const STORE_KEY = "recalldesk.desk.v1";
const POLL_MS = 2000;

const SUGGESTIONS = [
  "Did my refund for ORD-1042 go through? Last time nobody could tell me.",
  "What's the status of my refund for ORD-1043?",
  "I was charged twice for ORD-1044. Can you refund the duplicate?",
  "Can you email me when it's sorted?",
];

const DEFAULT_SERVICES = [
  { id: "groq", name: "Groq" },
  { id: "hindsight", name: "Hindsight" },
  { id: "invoke", name: "Invoke" },
  { id: "simpay", name: "SimPay (simulated)" },
];

const REFUND_STATES = {
  loading: { label: "Checking", tone: "loading" },
  not_requested: { label: "Not requested", tone: "" },
  pending_approval: { label: "Held", tone: "held" },
  reserved: { label: "Running", tone: "unk" },
  committed: { label: "Refunded", tone: "ok" },
  cancelled: { label: "Cancelled", tone: "unk" },
  expired: { label: "Expired", tone: "unk" },
  failed: { label: "Failed", tone: "bad" },
  unknown: { label: "Unconfirmed", tone: "unk" },
  lookup_failed: { label: "Couldn't check", tone: "bad" },
};

const VERIFY_STATES = {
  confirmed: { label: "Confirmed", tone: "ok", icon: "check" },
  not_happened: { label: "Did not happen", tone: "bad", icon: "x" },
  unknown: { label: "Unconfirmed", tone: "unk", icon: "info" },
  rejected: { label: "Not in the demo", tone: "unk", icon: "info" },
};

const VERIFY_REASONS = {
  unverified_invoke_receipt: "Invoke's receipt for the lookup couldn't be verified, so the result isn't trusted.",
  provider_record_not_found: "The provider has no record of this refund.",
  invalid_provider_amount: "The provider's amount couldn't be read.",
  provider_identity_mismatch: "The provider record doesn't match this order, so it isn't trusted.",
  provider_outcome_unsettled: "The provider hasn't settled this refund yet.",
  invoke_verification_failed: "Invoke didn't answer the lookup.",
  verification_error: "The provider lookup failed.",
  unknown_demo_order: "This order isn't in the demo dataset.",
  lookup_failed: "RecallDesk couldn't run the provider check.",
};

const CHECK_FIELDS = {
  refund_ref: "Refund ref",
  charge: "Charge",
  amount: "Amount",
  currency: "Currency",
};

const state = {
  messages: [],
  selectedId: null,
  pending: false,
  orders: [],
  ordersFailed: false,
  refunds: {},
  verifications: {},
  selectedOrder: null,
  requesting: null,
  verifying: null,
  tab: "sources",
  services: null,
};

// ---------- Small helpers ----------

const $ = (selector, root = document) => root.querySelector(selector);

function h(tag, attrs, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") el.className = value;
    else if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else if (value === true) el.setAttribute(key, "");
    else el.setAttribute(key, value);
  }
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return el;
}

function icon(name, extraClass = "") {
  const svg = document.createElementNS(SVG_NS, "svg");
  svg.setAttribute("class", `icon ${extraClass}`.trim());
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(SVG_NS, "use");
  use.setAttribute("href", `#i-${name}`);
  svg.append(use);
  return svg;
}

async function api(path, options = {}) {
  try {
    const response = await fetch(path, {
      headers: { "Content-Type": "application/json" },
      ...options,
    });
    let data = null;
    try {
      data = await response.json();
    } catch {
      data = null;
    }
    return { ok: response.ok, status: response.status, data };
  } catch {
    return { ok: false, status: 0, data: null, network: true };
  }
}

function uid() {
  return Math.random().toString(36).slice(2, 10);
}

function clockTime(iso) {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return "";
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

function duration(ms) {
  const total = Math.max(0, Math.floor(ms / 1000));
  if (total < 60) return `${total}s`;
  const minutes = Math.floor(total / 60);
  if (minutes < 60) return `${minutes}m ${String(total % 60).padStart(2, "0")}s`;
  return `${Math.floor(minutes / 60)}h ${minutes % 60}m`;
}

function money(amount, currency) {
  const value = Number(amount);
  if (!Number.isFinite(value)) return `${amount} ${currency}`;
  try {
    return new Intl.NumberFormat("en-IN", { style: "currency", currency }).format(value);
  } catch {
    return `${value.toFixed(2)} ${currency}`;
  }
}

function pill(tone, label) {
  const classes = ["pill"];
  if (tone === "loading") classes.push("is-loading");
  else if (tone) classes.push(`is-${tone}`);
  return h("span", { class: classes.join(" ") }, label);
}

let toastTimer = null;
function toast(text) {
  document.querySelector(".toast")?.remove();
  const el = h("div", { class: "toast", role: "status" }, text);
  document.body.append(el);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.remove(), 3200);
}

async function copy(text) {
  try {
    await navigator.clipboard.writeText(text);
    toast("Copied");
  } catch {
    toast("Couldn't copy. Select the text instead.");
  }
}

// ---------- Persistence (this browser tab only) ----------

function save() {
  const { messages, selectedId, verifications, selectedOrder } = state;
  try {
    sessionStorage.setItem(
      STORE_KEY,
      JSON.stringify({ messages, selectedId, verifications, selectedOrder }),
    );
  } catch {
    // Storage full or blocked: the desk still works, it just won't survive a reload.
  }
}

function restore() {
  try {
    const saved = JSON.parse(sessionStorage.getItem(STORE_KEY) || "null");
    if (!saved) return;
    state.messages = Array.isArray(saved.messages) ? saved.messages : [];
    state.selectedId = saved.selectedId || null;
    state.verifications = saved.verifications || {};
    state.selectedOrder = saved.selectedOrder || null;
  } catch {
    sessionStorage.removeItem(STORE_KEY);
  }
}

// ---------- Services ----------

function renderServices() {
  const list = $("#services");
  const items = state.services?.services ?? DEFAULT_SERVICES;
  list.replaceChildren(
    ...items.map((service) => {
      const status = service.ok === undefined ? "checking" : service.ok ? "reachable" : "no answer";
      const cls = service.ok === undefined ? "is-checking" : service.ok ? "is-up" : "is-down";
      return h(
        "li",
        { class: `service ${cls}`, title: `${service.name}: ${status}` },
        h("span", { class: "dot", "aria-hidden": "true" }),
        service.name,
        h("span", { class: "visually-hidden" }, `: ${status}`),
      );
    }),
  );
}

async function loadServices() {
  const button = $("#services-refresh");
  button.disabled = true;
  button.classList.add("is-spinning");
  state.services = null;
  renderServices();

  const result = await api("/demo/services");
  state.services = result.ok
    ? result.data
    : { services: DEFAULT_SERVICES.map((service) => ({ ...service, ok: false })) };

  button.disabled = false;
  button.classList.remove("is-spinning");
  renderServices();
}

function markService(id, ok) {
  const service = state.services?.services?.find((item) => item.id === id);
  if (!service) return;
  service.ok = ok;
  renderServices();
}

// ---------- Tabs ----------

const TABS = ["sources", "refund"];

function setTab(name) {
  state.tab = name;
  for (const tab of TABS) {
    const button = $(`#tab-${tab}`);
    const selected = tab === name;
    button.setAttribute("aria-selected", String(selected));
    button.tabIndex = selected ? 0 : -1;
    $(`#panel-${tab}`).hidden = !selected;
  }
}

function renderTabBadge() {
  const held = state.orders.filter(
    (order) => state.refunds[order.order_id]?.status === "pending_approval",
  ).length;
  const tab = $("#tab-refund");
  tab.replaceChildren("Refund");
  if (held) {
    tab.append(h("span", { class: "badge", "aria-label": `${held} held` }, String(held)));
  }
}

// ---------- Thread ----------

function sourceChips(data) {
  const chips = [];

  if (data.memory_recall_ok === false) {
    chips.push(h("span", { class: "chip is-bad" }, icon("memory"), "No memory: Hindsight didn't answer"));
  } else {
    const count = data.memory_count ?? data.memories_used?.length ?? 0;
    chips.push(h("span", { class: "chip" }, icon("memory"), count === 1 ? "1 memory" : `${count} memories`));
  }

  const verification = data.live_verification;
  if (verification) {
    const meta = VERIFY_STATES[verification.status] || VERIFY_STATES.unknown;
    chips.push(h("span", { class: `chip is-${meta.tone}` }, icon("shield"), `Provider: ${meta.label.toLowerCase()}`));
  } else {
    chips.push(h("span", { class: "chip" }, icon("shield"), "No live check"));
  }

  if (data.memory_saved === false) {
    chips.push(h("span", { class: "chip is-bad" }, icon("note"), "Not saved"));
  }

  return h("div", { class: "chips" }, chips);
}

function renderMessage(message) {
  if (message.role === "customer") {
    return h(
      "li",
      { class: "msg msg-customer" },
      h("span", { class: "avatar", "aria-hidden": "true" }, "PS"),
      h(
        "div",
        { class: "msg-stack" },
        h("p", { class: "bubble" }, message.text),
        h("span", { class: "msg-meta" }, `Priya · ${clockTime(message.at)}`),
      ),
    );
  }

  if (message.role === "error") {
    return h(
      "li",
      { class: "msg msg-error", role: "alert" },
      icon("alert"),
      h("p", null, message.text),
      message.retry
        ? h("button", { class: "btn btn-danger-quiet", type: "button", onclick: () => retry(message) }, "Try again")
        : null,
    );
  }

  const selected = message.id === state.selectedId;
  return h(
    "li",
    { class: `msg msg-agent${selected ? " is-selected" : ""}` },
    h(
      "div",
      { class: "msg-stack" },
      h(
        "button",
        {
          class: "bubble",
          type: "button",
          "aria-pressed": String(selected),
          title: "Show what this reply was based on",
          onclick: () => selectReply(message.id),
        },
        message.text,
      ),
      sourceChips(message.data || {}),
      h("span", { class: "msg-meta" }, `RecallDesk · ${clockTime(message.at)}`),
    ),
    h("span", { class: "avatar avatar-agent", "aria-hidden": "true" }, icon("mark")),
  );
}

function renderThread() {
  const list = $("#messages");
  const items = state.messages.map(renderMessage);

  if (!items.length && !state.pending) {
    items.push(
      h(
        "li",
        { class: "empty-thread" },
        h("h2", null, "Start the conversation as Priya"),
        h(
          "p",
          null,
          "RecallDesk recalls her history from Hindsight and checks the payment provider through Invoke before it answers. Pick a suggestion below or write your own.",
        ),
      ),
    );
  }

  if (state.pending) {
    items.push(
      h(
        "li",
        { class: "msg msg-pending", "aria-label": "RecallDesk is replying" },
        h("div", { class: "skeleton", "aria-hidden": "true" }, h("span"), h("span"), h("span")),
        h("span", { class: "pending-caption" }, "Recalling memory, checking the provider, drafting a reply…"),
      ),
    );
  }

  list.replaceChildren(...items);
  list.scrollTop = list.scrollHeight;

  const last = [...state.messages].reverse().find((m) => m.role !== "error");
  $("#convo-preview").textContent = last ? last.text : "Returning customer · duplicate charges";
  $("#convo-time").textContent = last ? clockTime(last.at) : "";
  $("#suggestions").classList.toggle("is-compact", state.messages.length > 0);

  for (const button of document.querySelectorAll(".suggestion")) button.disabled = state.pending;
  $("#send").disabled = state.pending;
  $("#send").setAttribute("aria-busy", String(state.pending));
}

function renderSuggestions() {
  $("#suggestions").replaceChildren(
    ...SUGGESTIONS.map((text) =>
      h("button", { class: "suggestion", type: "button", onclick: () => send(text) }, text),
    ),
  );
}

function selectReply(id) {
  state.selectedId = id;
  save();
  renderThread();
  renderSources();
  setTab("sources");
}

function chatErrorText(result) {
  const detail = result.data?.detail;
  if (detail && typeof detail === "object" && detail.message) return detail.message;
  if (result.network) return "RecallDesk didn't answer. Check that the server is running.";
  if (result.status === 422) return "That message is empty or too long (2,000 characters at most).";
  return "RecallDesk couldn't reply. The details are in the server log.";
}

async function askAgent(text) {
  state.pending = true;
  renderThread();

  const result = await api("/chat", { method: "POST", body: JSON.stringify({ message: text }) });
  state.pending = false;

  if (result.ok && result.data?.answer) {
    const message = { id: uid(), role: "agent", text: result.data.answer, at: new Date().toISOString(), data: result.data };
    state.messages.push(message);
    state.selectedId = message.id;

    markService("groq", true);
    markService("hindsight", result.data.memory_recall_ok !== false);

    const verification = result.data.live_verification;
    if (verification?.order_id) {
      state.verifications[verification.order_id] = verification;
      if (verification.order_id === state.selectedOrder) renderRefund();
    }
    setTab("sources");
  } else {
    const service = result.data?.detail?.service;
    if (service) markService(service, false);
    state.messages.push({ id: uid(), role: "error", text: chatErrorText(result), at: new Date().toISOString(), retry: text });
  }

  save();
  renderThread();
  renderSources();
}

function send(raw) {
  const text = raw.trim();
  if (!text || state.pending) return;
  state.messages.push({ id: uid(), role: "customer", text, at: new Date().toISOString() });
  $("#message").value = "";
  askAgent(text);
}

function retry(errorMessage) {
  if (state.pending) return;
  state.messages = state.messages.filter((m) => m.id !== errorMessage.id);
  askAgent(errorMessage.retry);
}

function clearThread() {
  state.messages = [];
  state.selectedId = null;
  save();
  renderThread();
  renderSources();
  toast("Conversation cleared from this screen. Hindsight's memory is unchanged.");
}

// ---------- Sources ----------

function memoryBlock(data) {
  const memories = data.memories_used || [];
  const head = h(
    "div",
    { class: "block-head" },
    h("h3", null, icon("memory"), "Memory recalled"),
    h("span", { class: "aside" }, data.memory_recall_ok === false ? "Hindsight" : `${memories.length} from Hindsight`),
  );

  let body;
  if (data.memory_recall_ok === false) {
    body = h(
      "div",
      { class: "callout is-bad" },
      icon("alert"),
      h(
        "div",
        null,
        h("p", { class: "callout-title" }, "Hindsight didn't answer"),
        h("p", null, "This reply was written without memory, and the agent was told not to imply it remembers anything."),
      ),
    );
  } else if (!memories.length) {
    body = h("p", { class: "panel-empty" }, "No relevant memories were recalled for this message.");
  } else {
    body = h(
      "ol",
      { class: "memories" },
      memories.map((memory, index) => {
        const long = memory.text.length > 180;
        const item = h(
          "li",
          { class: "memory" },
          h(
            "div",
            { class: "memory-head" },
            h("span", { class: "memory-key" }, `M${index + 1}`),
            h("span", { class: "memory-type" }, memory.type),
          ),
          h("p", { class: "memory-text" }, memory.text),
        );
        if (long) {
          const toggle = h(
            "button",
            {
              class: "memory-toggle",
              type: "button",
              "aria-expanded": "false",
              onclick: () => {
                const open = item.classList.toggle("is-open");
                toggle.setAttribute("aria-expanded", String(open));
                toggle.textContent = open ? "Show less" : "Show more";
              },
            },
            "Show more",
          );
          item.append(toggle);
        }
        return item;
      }),
    );
  }

  return h(
    "section",
    { class: "block" },
    head,
    body,
    data.memory_recall_ok === false
      ? null
      : h("p", { class: "trace-note" }, "Memories are context, not proof. A current provider check overrides them."),
  );
}

function checksTable(checks) {
  return h(
    "table",
    { class: "checks" },
    h(
      "thead",
      null,
      h("tr", null, h("th", { scope: "col" }, "Field"), h("th", { scope: "col" }, "Expected"), h("th", { scope: "col" }, "Provider"), h("th", { scope: "col" }, h("span", { class: "visually-hidden" }, "Match"))),
    ),
    h(
      "tbody",
      null,
      checks.map((check) =>
        h(
          "tr",
          null,
          h("td", { class: "field" }, CHECK_FIELDS[check.field] || check.field),
          h("td", { class: "mono" }, check.expected ?? "—"),
          h("td", { class: "mono" }, check.provider ?? "missing"),
          h(
            "td",
            { class: check.match ? "is-ok" : "is-bad" },
            icon(check.match ? "tick" : "x"),
            h("span", { class: "visually-hidden" }, check.match ? "matches" : "does not match"),
          ),
        ),
      ),
    ),
  );
}

function verificationBlock(verification, { emptyText } = {}) {
  const head = h(
    "div",
    { class: "block-head" },
    h("h3", null, icon("shield"), "Provider check"),
    h("span", { class: "aside" }, "SimPay via Invoke"),
  );

  if (!verification) {
    return h(
      "section",
      { class: "block" },
      head,
      h(
        "div",
        { class: "panel-empty" },
        h("strong", null, "No live check for this message."),
        h("span", null, emptyText || "RecallDesk only contacts the provider when a message asks about a specific refund's status."),
      ),
    );
  }

  const meta = VERIFY_STATES[verification.status] || VERIFY_STATES.unknown;
  const parts = [
    h("div", { class: "verdict" }, pill(meta.tone, meta.label), verification.order_id ? h("span", { class: "order num" }, verification.order_id) : null),
  ];

  if (verification.reason) {
    parts.push(h("p", { class: "muted" }, VERIFY_REASONS[verification.reason] || "The outcome can't be confirmed right now."));
  }

  if (Array.isArray(verification.checks) && verification.checks.length) {
    parts.push(checksTable(verification.checks));
  }

  const facts = [];
  if (verification.provider_ref) facts.push(["Provider ref", h("span", { class: "mono" }, verification.provider_ref)]);
  if (verification.provider_status) facts.push(["Provider status", verification.provider_status]);
  if (verification.receipt_number) {
    facts.push([
      "Invoke receipt",
      h(
        "span",
        { class: verification.receipt_verified ? "is-ok" : "is-bad" },
        h("span", { class: "mono" }, verification.receipt_number),
      ),
      verification.receipt_verified ? icon("tick", "is-ok") : icon("x", "is-bad"),
      verification.receipt_verified ? "verified" : "not verified",
    ]);
  }
  if (verification.memory_persisted !== undefined) {
    facts.push(["Memory", verification.memory_persisted ? "saved as provider-verified evidence" : "not saved"]);
  }
  if (facts.length) {
    parts.push(h("dl", { class: "facts" }, facts.map(([label, ...value]) => [h("dt", null, label), h("dd", null, value)])));
  }

  return h("section", { class: "block" }, head, parts);
}

function conversationBlock(data) {
  return h(
    "section",
    { class: "block" },
    h("div", { class: "block-head" }, h("h3", null, icon("note"), "This exchange")),
    data.memory_saved === false
      ? h(
          "div",
          { class: "callout is-bad" },
          icon("alert"),
          h("div", null, h("p", { class: "callout-title" }, "Not saved to memory"), h("p", null, "Hindsight couldn't store this conversation. The reply itself is unaffected.")),
        )
      : h("p", { class: "muted" }, "Saved to Hindsight as a conversation record, marked unverified. Only provider checks count as evidence."),
  );
}

function renderSources() {
  const panel = $("#panel-sources");
  const message = state.messages.find((m) => m.id === state.selectedId && m.role === "agent");

  if (!message) {
    panel.replaceChildren(
      h(
        "div",
        { class: "panel-empty" },
        h("strong", null, "Sources appear here"),
        h("span", null, "Each of RecallDesk's replies shows what it remembered and what it checked before answering. Select a reply to see its sources."),
      ),
    );
    return;
  }

  panel.replaceChildren(memoryBlock(message.data || {}), verificationBlock(message.data?.live_verification), conversationBlock(message.data || {}));
}

// ---------- Orders and refunds ----------

function refundMeta(status) {
  return REFUND_STATES[status] || { label: status || "Unknown", tone: "unk" };
}

function renderOrders() {
  const list = $("#orders");

  if (state.ordersFailed) {
    list.replaceChildren(h("li", { class: "panel-empty" }, "Couldn't load the demo orders."));
    return;
  }

  list.replaceChildren(
    ...state.orders.map((order) => {
      const meta = refundMeta(state.refunds[order.order_id]?.status ?? "loading");
      const selected = order.order_id === state.selectedOrder;
      return h(
        "li",
        null,
        h(
          "button",
          {
            class: `order-row${selected ? " is-selected" : ""}`,
            type: "button",
            "aria-current": selected ? "true" : null,
            onclick: () => selectOrder(order.order_id),
          },
          h("span", { class: "order-id" }, order.order_id),
          h("span", { class: "order-amount" }, money(order.amount, order.currency)),
          pill(meta.tone, meta.label),
        ),
      );
    }),
  );
}

function selectOrder(orderId) {
  state.selectedOrder = orderId;
  save();
  renderOrders();
  renderRefund();
  setTab("refund");
}

function stageOf(result, key) {
  return result?.stages?.find((stage) => stage.key === key);
}

function holdTimes(result) {
  const events = result?.events || [];
  const start = events.find((event) => event.type === "approval.requested")?.at;
  const end = events.find((event) => event.type === "approval.resolved")?.at;
  return { start, end };
}

let holdTimer = null;

function startHoldTimer(result) {
  clearInterval(holdTimer);
  const { start } = holdTimes(result);
  if (!start || result.status !== "pending_approval") return;
  const tick = () => {
    const el = $("#hold-timer");
    if (el) el.textContent = duration(Date.now() - new Date(start).getTime());
  };
  tick();
  holdTimer = setInterval(tick, 1000);
}

function callout(tone, iconName, title, lines, aside = null) {
  // aside sits at the end of the title row: the hold timer, or the action
  // that replaces it once the refund commits, so the block keeps its height.
  return h(
    "div",
    { class: `callout${tone ? ` is-${tone}` : ""}` },
    icon(iconName),
    h(
      "div",
      null,
      h("div", { class: "callout-head" }, h("p", { class: "callout-title" }, title), aside),
      lines.map((line) => h("p", null, line)),
    ),
  );
}

function statusCallout(orderId, result) {
  if (!result) {
    return h("div", { class: "skel-lines", "aria-label": "Checking Invoke" }, h("span", { class: "skel-line" }), h("span", { class: "skel-line" }));
  }

  switch (result.status) {
    case "not_requested":
      return callout("", "shield", "Not requested", [
        `Invoke preview: ${result.preview?.message || "no answer"}`,
        "Requesting sends pay.create_refund to Invoke. Policy holds it for a workspace owner; RecallDesk's own key can't approve it.",
      ]);
    case "pending_approval": {
      const { start } = holdTimes(result);
      const timer = start
        ? h("span", { class: "timer", id: "hold-timer", title: "Time since the refund was held" }, duration(Date.now() - new Date(start).getTime()))
        : null;
      return callout(
        "held",
        "clock",
        "Held for owner approval",
        ["An owner approves it in Invoke. RecallDesk's key can't, and this view updates by itself."],
        timer,
      );
    }
    case "reserved":
      return callout("unk", "clock", "Running", ["Invoke is executing the refund at the provider."]);
    case "committed": {
      const policy = stageOf(result, "policy");
      const { start, end } = holdTimes(result);
      const cleared = policy?.detail ? policy.detail.charAt(0).toUpperCase() + policy.detail.slice(1) : "Approved";
      const held = start && end ? `, held ${duration(new Date(end) - new Date(start))}` : "";
      return callout(
        "ok",
        "check",
        "Refund committed",
        [`${cleared}${held}.`, h("span", null, "Invoke receipt ", h("span", { class: "mono" }, result.receipt_number || "—"), ".")],
        verifyButton(orderId, "btn-sm"),
      );
    }
    case "cancelled":
      return callout("unk", "minus", "Cancelled in Invoke", ["This refund wasn't approved, so nothing ran."]);
    case "expired":
      return callout("unk", "clock", "Approval expired", ["Nobody decided before the approval expired, so nothing ran."]);
    case "failed":
      return callout("bad", "x", "Refund failed", ["Invoke reports that this refund failed. Check Invoke before trying again."]);
    case "lookup_failed":
      return callout("bad", "alert", "Couldn't check this refund", ["RecallDesk's status lookup didn't answer."]);
    default:
      return callout("unk", "info", "Outcome unconfirmed", [
        result.reason === "invoke_unavailable" || result.reason === "trace_unavailable"
          ? "Invoke didn't answer, so this refund's state is unknown."
          : "Invoke can't confirm what happened.",
        "Don't request it again. Check with the provider instead.",
      ]);
  }
}

function verifyButton(orderId, size = "") {
  const working = state.verifying === orderId;
  return h(
    "button",
    { class: `btn btn-secondary ${size}`.trim(), type: "button", disabled: working, "aria-busy": String(working), onclick: () => verifyRefund(orderId) },
    icon("shield"),
    working ? "Checking…" : "Check with provider",
  );
}

function refundActions(orderId, result) {
  const status = result?.status;
  const buttons = [];

  if (status === "not_requested") {
    const working = state.requesting === orderId;
    buttons.push(
      h(
        "button",
        { class: "btn btn-primary", type: "button", disabled: working, "aria-busy": String(working), onclick: () => requestRefund(orderId) },
        working ? "Requesting…" : "Request refund",
      ),
    );
  }

  // A committed refund has its check in the callout; an unknown one needs it here.
  if (status === "unknown") buttons.push(verifyButton(orderId));

  if (["unknown", "failed", "lookup_failed"].includes(status)) {
    buttons.push(
      h("button", { class: "btn btn-quiet", type: "button", onclick: () => refreshRefund(orderId) }, icon("refresh"), "Refresh"),
    );
  }

  return buttons.length ? h("div", { class: "actions" }, buttons) : null;
}

function idLine(label, value) {
  return h(
    "div",
    { class: "idline" },
    h("span", { class: "visually-hidden" }, `${label} ID`),
    h("span", { class: "mono", title: `${label} ID` }, value),
    h("button", { class: "copy", type: "button", "aria-label": `Copy ${label.toLowerCase()} ID`, title: "Copy", onclick: () => copy(value) }, icon("copy")),
  );
}

const STAGE_ICONS = { ok: "check", warn: "info", skip: "minus", pending: "dot", held: "clock", bad: "x" };

function stageTone(stage, result) {
  if (stage.key === "policy" && result.status === "pending_approval") return "held";
  if (["ok", "warn", "skip", "pending"].includes(stage.state)) return stage.state;
  return "bad";
}

function traceBlock(result, previous) {
  const items = result.stages.map((stage) => {
    const tone = stageTone(stage, result);
    const before = previous?.stages?.find((s) => s.key === stage.key);
    const changed = before && (before.state !== stage.state || before.value !== stage.value);
    return h(
      "li",
      { class: `stage is-${tone}${changed ? " just-changed" : ""}` },
      h("span", { class: "stage-icon" }, icon(STAGE_ICONS[tone] || "info")),
      h(
        "div",
        null,
        h("div", { class: "stage-line" }, h("span", { class: "stage-label" }, stage.label), h("span", { class: "stage-value" }, stage.value)),
        stage.detail ? h("p", { class: "stage-detail", title: stage.detail }, stage.detail) : null,
      ),
    );
  });

  return h(
    "section",
    { class: "block" },
    h("div", { class: "block-head" }, h("h3", null, icon("receipt"), "Invoke trace"), result.effect_id ? idLine("Effect", result.effect_id) : null),
    h("ol", { class: "stages" }, items),
  );
}

function renderRefund(previous) {
  const panel = $("#panel-refund");

  if (state.ordersFailed) {
    panel.replaceChildren(h("div", { class: "callout is-bad" }, icon("alert"), h("div", null, h("p", { class: "callout-title" }, "Couldn't load the demo orders"), h("p", null, "Check that RecallDesk is running, then reload."))));
    return;
  }

  if (!state.orders.length || !state.selectedOrder) {
    panel.replaceChildren(h("div", { class: "skel-lines" }, h("span", { class: "skel-line" }), h("span", { class: "skel-line" }), h("span", { class: "skel-line" })));
    return;
  }

  const orderId = state.selectedOrder;
  const order = state.orders.find((o) => o.order_id === orderId);
  const result = state.refunds[orderId];
  const meta = refundMeta(result?.status ?? "loading");

  const card = h(
    "div",
    { class: "order-card" },
    h("div", { class: "order-card-head" }, h("h2", { class: "order-id" }, orderId), pill(meta.tone, meta.label)),
    h(
      "p",
      { class: "order-meta" },
      money(order.amount, order.currency),
      " · charge ",
      h("span", { class: "mono" }, order.charge),
      ` · ${order.customer} (synthetic)`,
    ),
    statusCallout(orderId, result),
    refundActions(orderId, result),
  );

  const blocks = [card];
  if (result?.stages?.length) blocks.push(traceBlock(result, previous));
  else if (result?.status === "not_requested") {
    blocks.push(h("p", { class: "trace-note" }, "Invoke's trace for this refund appears here once it's requested: who asked, which policy held it, who approved it, and the receipt."));
  }
  if (state.verifications[orderId]) {
    const block = verificationBlock(state.verifications[orderId]);
    block.id = "refund-verification";
    blocks.push(block);
  }

  panel.replaceChildren(...blocks);
  startHoldTimer(result || {});
}

async function refreshRefund(orderId) {
  const previous = state.refunds[orderId];
  const result = await api(`/demo/refunds/${encodeURIComponent(orderId)}/status`);
  const next = result.ok && result.data?.status ? result.data : { status: "lookup_failed", order_id: orderId };
  state.refunds[orderId] = next;

  if (previous?.status === "pending_approval" && next.status === "committed") {
    toast(`${orderId} was approved in Invoke. Receipt ${next.receipt_number || "issued"}.`);
  }

  renderOrders();
  renderTabBadge();
  if (orderId === state.selectedOrder) renderRefund(previous);
  schedulePoll();
}

let pollTimer = null;

function schedulePoll() {
  clearTimeout(pollTimer);
  const watching = state.orders
    .map((order) => order.order_id)
    .filter((id) => ["pending_approval", "reserved"].includes(state.refunds[id]?.status));
  if (!watching.length) return;
  pollTimer = setTimeout(() => Promise.all(watching.map(refreshRefund)), POLL_MS);
}

function requestErrorText(result) {
  if (result.network) return "RecallDesk didn't answer, so nothing was requested.";
  const status = result.data?.status;
  if (status === "denied") return "Invoke policy denied this refund. Nothing ran.";
  if (status === "rejected") return "This order isn't in the demo dataset.";
  if (status === "unknown") return "Invoke can't confirm what happened. Don't request it again.";
  return "Invoke couldn't process the refund. The details are in the server log.";
}

async function requestRefund(orderId) {
  state.requesting = orderId;
  renderRefund();

  const result = await api("/demo/refunds/request", { method: "POST", body: JSON.stringify({ order_id: orderId }) });
  state.requesting = null;

  if (!result.ok) toast(requestErrorText(result));
  else if (result.data?.status === "pending_approval") toast(`${orderId} is held for owner approval in Invoke.`);

  save();
  await refreshRefund(orderId);
}

async function verifyRefund(orderId) {
  state.verifying = orderId;
  renderRefund();

  const result = await api(`/demo/refunds/${encodeURIComponent(orderId)}/verify`);
  state.verifying = null;
  state.verifications[orderId] = result.data?.status
    ? { order_id: orderId, ...result.data }
    : { order_id: orderId, status: "unknown", reason: "lookup_failed" };

  save();
  renderRefund();
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  $("#refund-verification")?.scrollIntoView({ block: "nearest", behavior: reduce ? "auto" : "smooth" });
}

async function loadOrders() {
  const result = await api("/demo/orders");
  if (!result.ok || !Array.isArray(result.data?.orders)) {
    state.ordersFailed = true;
    renderOrders();
    renderRefund();
    return;
  }

  state.orders = result.data.orders;
  if (!state.orders.some((o) => o.order_id === state.selectedOrder)) state.selectedOrder = null;
  renderOrders();

  await Promise.all(state.orders.map((order) => refreshRefund(order.order_id)));

  if (!state.selectedOrder) {
    const fresh = state.orders.find((o) => state.refunds[o.order_id]?.status === "not_requested");
    state.selectedOrder = (fresh || state.orders[0]).order_id;
  }
  renderOrders();
  renderRefund();
}

// ---------- Start ----------

function wireTabs() {
  for (const tab of TABS) {
    $(`#tab-${tab}`).addEventListener("click", () => setTab(tab));
  }
  $(".tabs").addEventListener("keydown", (event) => {
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    const index = TABS.indexOf(state.tab);
    const next =
      event.key === "Home" ? 0 :
      event.key === "End" ? TABS.length - 1 :
      (index + (event.key === "ArrowRight" ? 1 : -1) + TABS.length) % TABS.length;
    setTab(TABS[next]);
    $(`#tab-${TABS[next]}`).focus();
  });
}

function wireComposer() {
  const textarea = $("#message");
  $("#composer").addEventListener("submit", (event) => {
    event.preventDefault();
    send(textarea.value);
  });
  textarea.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
      event.preventDefault();
      send(textarea.value);
    }
  });
}

function start() {
  restore();
  renderServices();
  renderSuggestions();
  renderThread();
  renderSources();
  renderRefund();
  wireTabs();
  wireComposer();

  $("#services-refresh").addEventListener("click", loadServices);
  $("#clear-thread").addEventListener("click", clearThread);

  loadServices();
  loadOrders();
}

start();
