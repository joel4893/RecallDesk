---
name: RecallDesk
description: A light three-pane support desk where every answer shows its sources and every money action shows who held it and who cleared it.
colors:
  ground: "#f4f5f7"
  pane: "#ffffff"
  pane-2: "#fafbfc"
  line: "#e3e6ea"
  line-strong: "#d3d8de"
  hover: "#f0f2f5"
  ink: "#14171a"
  ink-2: "#48505a"
  ink-3: "#5f6873"
  accent: "#2f5bea"
  accent-hover: "#244bd0"
  accent-press: "#1f42b8"
  accent-tint: "#eef2fe"
  accent-line: "#c9d6fb"
  ok: "#15803d"
  ok-tint: "#eaf6ee"
  ok-line: "#bfe3cb"
  held: "#9a5800"
  held-tint: "#fff5e5"
  held-line: "#f0d29c"
  unk: "#4b5a70"
  unk-tint: "#eef1f5"
  unk-line: "#d3dae4"
  bad: "#c0262d"
  bad-tint: "#fdedee"
  bad-line: "#f4c4c6"
typography:
  brand:
    fontFamily: "system-ui, -apple-system, \"Segoe UI Variable Text\", \"Segoe UI\", Roboto, \"Helvetica Neue\", Arial, sans-serif"
    fontSize: "1rem"
    fontWeight: 700
    letterSpacing: "-0.01em"
  headline:
    fontFamily: "system-ui, -apple-system, \"Segoe UI Variable Text\", \"Segoe UI\", Roboto, \"Helvetica Neue\", Arial, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 600
    letterSpacing: "-0.01em"
    fontFeature: "tnum"
  title:
    fontFamily: "system-ui, -apple-system, \"Segoe UI Variable Text\", \"Segoe UI\", Roboto, \"Helvetica Neue\", Arial, sans-serif"
    fontSize: "1rem"
    fontWeight: 600
    letterSpacing: "-0.01em"
  message:
    fontFamily: "system-ui, -apple-system, \"Segoe UI Variable Text\", \"Segoe UI\", Roboto, \"Helvetica Neue\", Arial, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.5
  body:
    fontFamily: "system-ui, -apple-system, \"Segoe UI Variable Text\", \"Segoe UI\", Roboto, \"Helvetica Neue\", Arial, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.5
  label:
    fontFamily: "system-ui, -apple-system, \"Segoe UI Variable Text\", \"Segoe UI\", Roboto, \"Helvetica Neue\", Arial, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 600
  small:
    fontFamily: "system-ui, -apple-system, \"Segoe UI Variable Text\", \"Segoe UI\", Roboto, \"Helvetica Neue\", Arial, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 400
  caption:
    fontFamily: "system-ui, -apple-system, \"Segoe UI Variable Text\", \"Segoe UI\", Roboto, \"Helvetica Neue\", Arial, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 400
    lineHeight: 1.35
  mono:
    fontFamily: "ui-monospace, \"Cascadia Mono\", \"SF Mono\", Menlo, Consolas, monospace"
    fontSize: "0.8125rem"
    fontWeight: 400
    fontFeature: "tnum"
rounded:
  xs: "4px"
  sm: "6px"
  md: "8px"
  lg: "12px"
  full: "999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "20px"
  2xl: "24px"
components:
  button-primary:
    backgroundColor: "{colors.accent}"
    textColor: "{colors.pane}"
    typography: "{typography.body}"
    rounded: "{rounded.md}"
    padding: "0 14px"
    height: "36px"
  button-primary-hover:
    backgroundColor: "{colors.accent-hover}"
  button-primary-active:
    backgroundColor: "{colors.accent-press}"
  button-secondary:
    backgroundColor: "{colors.pane}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "0 14px"
    height: "36px"
  button-secondary-hover:
    backgroundColor: "{colors.hover}"
  button-quiet:
    backgroundColor: "transparent"
    textColor: "{colors.ink-2}"
    rounded: "{rounded.md}"
    padding: "0 14px"
    height: "36px"
  button-quiet-hover:
    backgroundColor: "{colors.hover}"
    textColor: "{colors.ink}"
  button-sm:
    rounded: "{rounded.md}"
    padding: "0 10px"
    height: "28px"
  composer-box:
    backgroundColor: "{colors.pane}"
    rounded: "{rounded.lg}"
    padding: "8px"
  bubble-agent:
    backgroundColor: "{colors.accent-tint}"
    textColor: "{colors.ink}"
    typography: "{typography.message}"
    rounded: "{rounded.lg}"
    padding: "10px 14px"
  bubble-customer:
    backgroundColor: "{colors.pane}"
    textColor: "{colors.ink}"
    typography: "{typography.message}"
    rounded: "{rounded.lg}"
    padding: "10px 14px"
  pill:
    backgroundColor: "{colors.hover}"
    textColor: "{colors.ink-2}"
    rounded: "{rounded.full}"
    padding: "0 9px"
    height: "22px"
  pill-ok:
    backgroundColor: "{colors.ok-tint}"
    textColor: "{colors.ok}"
  pill-held:
    backgroundColor: "{colors.held-tint}"
    textColor: "{colors.held}"
  pill-unk:
    backgroundColor: "{colors.unk-tint}"
    textColor: "{colors.unk}"
  pill-bad:
    backgroundColor: "{colors.bad-tint}"
    textColor: "{colors.bad}"
  chip:
    backgroundColor: "{colors.hover}"
    textColor: "{colors.ink-2}"
    rounded: "{rounded.sm}"
    padding: "0 8px"
    height: "24px"
  suggestion:
    backgroundColor: "{colors.pane}"
    textColor: "{colors.ink-2}"
    rounded: "{rounded.full}"
    padding: "0 12px"
    height: "30px"
  suggestion-hover:
    backgroundColor: "{colors.accent-tint}"
    textColor: "{colors.accent-press}"
  convo-row-active:
    backgroundColor: "{colors.accent-tint}"
    rounded: "{rounded.md}"
    padding: "10px"
  tab:
    textColor: "{colors.ink-3}"
    padding: "0 10px"
    height: "48px"
  tab-selected:
    textColor: "{colors.ink}"
  callout-held:
    backgroundColor: "{colors.held-tint}"
    textColor: "{colors.held}"
    rounded: "{rounded.md}"
    padding: "12px 14px"
  evidence-card:
    backgroundColor: "{colors.pane-2}"
    rounded: "{rounded.md}"
    padding: "10px 12px"
---

# Design System: RecallDesk

## Overview

**Creative North Star: "The Evidence Desk"**

RecallDesk is the helpdesk every support lead already knows, executed straight: three panes on a cool grey ground, white working surfaces, hairline dividers, and a single blue voice. The craft bar is the finish level of the best modern support inboxes, never their brand. Nothing on the screen is themed; the distinction lives in what the desk shows beside each answer (what was remembered, what was checked) and beside each money action (who held it, who cleared it).

Density is operational. Body copy sits at 14px, labels at 13px and captions at 12px, so the inbox, the thread and a ten-stage trace all read at 1440×900 without scrolling past the fold. Colour is rationed: the blue accent marks action, selection and the agent's own voice, and the four state colours appear only where there is evidence to report. The system refuses the dark "AI ops" dashboard and any costume.

Motion is one thing: a trace stage that changes resolves in place. Everything else is a 150ms colour or border transition.

**Key Characteristics:**
- Light, three-pane, flat surfaces separated by 1px hairlines, not shadows.
- One blue accent; state colour is reserved for evidence.
- System UI type in two working weights (400, 600), brand name at 700; tabular figures for every ID, amount and time.
- Drawn SVG line icons from one sprite, one stroke (1.75, round caps and joins).
- The live Invoke trace is the signature component.

## Colors

A cool neutral ground with white panes, one saturated blue, and four muted state families each shipped as a trio (ink, tint, line).

### Primary
- **Desk Blue** (`accent`): primary buttons, the selected conversation and order, the selected tab's underline, focus rings, links, the caret, and the agent's reply bubbles (as its tint and line). Hover and pressed states deepen to **Pressed Blue** (`accent-hover`, `accent-press`). **Blue Wash** (`accent-tint`) and **Blue Hairline** (`accent-line`) carry the agent's bubbles and suggestion hovers.

### Neutral
- **Cool Ground** (`ground`): the app background behind the panes.
- **Pane White** (`pane`): thread, side panel, top bar, customer bubbles, inputs.
- **Inbox Grey** (`pane-2`): the inbox pane and quiet containers (memory cards, neutral callouts).
- **Hairline** (`line`) and **Firm Hairline** (`line-strong`): dividers and borders; the firm hairline outlines inputs, secondary buttons, suggestions and the selected order.
- **Hover Grey** (`hover`): hover fill for rows and quiet buttons; also the neutral chip and pill fill.
- **Ink** (`ink`), **Ink Two** (`ink-2`), **Ink Three** (`ink-3`): primary text, secondary text, and metadata. Ink Three is the floor for text; nothing lighter carries words.

### State (evidence only)
- **Confirmed Green** (`ok`, `ok-tint`, `ok-line`): a fact checked against a source and found true: refunded, provider confirmed, a passing trace stage, a matching provider field.
- **Held Amber** (`held`, `held-tint`, `held-line`): a money action waiting for a human. Only that.
- **Caveat Slate** (`unk`, `unk-tint`, `unk-line`): unknown, unconfirmed, cancelled, expired, or a trace stage carrying a warning.
- **Failure Red** (`bad`, `bad-tint`, `bad-line`): failure or contradiction: a service down, a mismatch, an outcome that did not happen.

### Named Rules
**The Evidence Colour Rule.** Green, amber, slate and red appear only where there is evidence to report. Decoration, emphasis and branding never borrow them.

**The Amber Means Held Rule.** Amber is used only for a held money action: the Held pill, the held callout and its timer, the held Policy stage, and the Refund tab's count badge. Nothing else is ever amber.

**The Unknown Stays Slate Rule.** An unconfirmed outcome is slate, never green or red. Rounding an unknown up to success or down to failure is a colour error as well as a product one.

**The One Blue Rule.** Blue marks action, selection and the agent's voice. There is no second accent hue.

## Typography

**Body Font:** the system UI stack (Segoe UI on Windows, San Francisco on Apple platforms, Roboto on Android)
**Mono Font:** the system monospace stack (Cascadia Mono, SF Mono, Menlo, Consolas)

**Character:** A working instrument's type: native, unbranded, compact. Hierarchy comes from size steps of 1px to 2px and one weight change, never from display faces.

### Hierarchy
- **Brand** (700, 16px, -0.01em): the RecallDesk name in the top bar. The only use of 700.
- **Headline** (600, 18px, -0.01em, tabular): the order ID heading the refund card.
- **Title** (600, 16px, -0.01em): the thread's customer name and empty-state headings.
- **Message** (400, 15px, 1.5): text inside conversation bubbles and the composer.
- **Body** (400, 14px, 1.5): the default for the whole desk; button text sits here at 600.
- **Label** (600, 13px): pane titles, the composer label, block headings at 14px/600, stage labels.
- **Small** (400, 13px): previews, callout copy, facts tables, suggestions, toasts.
- **Caption** (400, 12px, 1.35): timestamps, message meta, trace stage detail, pane footers.
- **Mono** (400, 13px, tabular; 12px inline): effect IDs, charge IDs, receipt numbers.

### Named Rules
**The Two Weights Rule.** Text uses 400 and 600; the brand name alone uses 700. Never 650: Segoe UI has no 650 and renders it Bold. Treat 500 as 400, because Segoe UI has no 500 either.

**The Tabular Figures Rule.** Every order ID, amount, time, count and timer is set with tabular figures so columns and live timers do not jitter.

## Layout

A full-height grid: a 56px top bar over a three-column desk of 280px inbox, flexible thread, and 400px side panel. Each pane scrolls on its own; the side panel's tab strip (Sources, Refund) stays sticky at its top. The thread is a three-row grid: header, scrolling messages, composer pinned at the bottom.

Spacing runs on a 4px base, mostly 8, 10, 12, 16 and 20px; panels pad 18px by 20px, messages sit 18px apart, blocks inside a panel 22px apart. Customer messages align left and agent replies align right, each capped at 78% of the thread width.

Responsive behaviour:
- **Up to 1279px:** the panes narrow to 240px and 360px, and the top bar's demo note hides.
- **Up to 1023px:** the desk stacks into one scrolling column (inbox orders as a card grid, then the thread at 80vh minimum, then the side panel). The service list scrolls horizontally under a fade mask; messages widen to 92%.
- **Up to 520px:** orders become a single list, the clear-conversation button drops to its icon, and suggested prompts become one horizontally scrolling row.

## Elevation & Depth

Flat by default. Depth comes from tonal layering (grey ground, white panes, off-white inbox) and 1px hairlines. Selection and state are drawn with inset hairlines and soft rings rather than lift.

### Shadow Vocabulary
- **Popover** (`box-shadow: 0 6px 20px rgba(20, 23, 26, 0.08), 0 1px 3px rgba(20, 23, 26, 0.06)`): the toast only.
- **Selected reply ring** (`box-shadow: 0 0 0 3px rgba(47, 91, 234, 0.14)` with an accent border): the agent bubble whose evidence is open in the side panel.
- **Input focus halo** (`box-shadow: 0 0 0 3px` Blue Wash with an accent border): the composer box while focused.
- **Inset hairline** (`box-shadow: inset 0 0 0 1px` Firm Hairline or Held Hairline): the selected order row and the held trace stage.
- **Tab underline** (`box-shadow: inset 0 -2px 0` Desk Blue): the selected tab.

### Named Rules
**The Flat Desk Rule.** Panes never cast shadows. Only the transient toast floats.

## Shapes

Gently rounded, never pill-shaped except where the shape means "status" or "suggestion". Controls, rows, cards and callouts use 8px; bubbles and the composer use 12px, with the corner nearest the speaker pinched to 4px (bottom-left for the customer, bottom-right for the agent). Chips use 6px; pills, suggestions, service indicators and the tab badge are fully rounded. Avatars are circles. Borders are 1px throughout. Icons are drawn line SVGs from one sprite at 18px (15px small, 14px in chips), stroke 1.75 with round caps and joins; the brand mark and agent avatar thicken to 2.4.

## Components

### Buttons
Solid, compact, quietly confident.
- **Shape:** gently rounded (8px), 36px tall, 14px side padding, 600 weight; a 28px small size for inline actions.
- **Primary:** Desk Blue fill with white text; deepens on hover and press with a 150ms ease-out colour transition.
- **Secondary:** white with a Firm Hairline border and Ink text; Hover Grey on hover.
- **Quiet:** transparent with Ink Two text; Hover Grey fill and Ink text on hover.
- **Danger quiet:** white with a Failure Red hairline and red text, for retry after a failure.
- **Disabled / busy:** flat light grey fill (`#e9ecf0`) with `ink-3` text (4.8:1); no opacity fades on buttons.
- **Focus:** a 2px Desk Blue outline offset by 2px, everywhere.

### Pills (status)
Fully rounded 22px capsules, 12px/600, with a 6px dot in the current colour drawn before the label. Each tone maps to evidence: Refunded (green), Held (amber), Unconfirmed, Cancelled or Expired (slate), Failed or Couldn't check (red), Running (blue wash), Not requested (neutral). A checking pill pulses its dot.

### Chips (source chips)
6px-rounded, 24px tall, 12px, each with a 14px icon. They sit under the agent's reply and name its sources ("3 memories", "Provider: confirmed"), coloured by the same evidence tones as pills.

### Conversation bubbles
- **Customer:** white with a hairline border, left-aligned, 12px corners with the bottom-left pinched to 4px.
- **Agent:** Blue Wash with a Blue Hairline, right-aligned, bottom-right pinched. The bubble is a button: it selects the reply whose evidence fills the side panel, gaining an accent border and soft blue ring when selected.
- **Pending:** a bubble-shaped shimmer skeleton in Blue Wash with a caption under it.
- **Error:** a full-width red-tint row with the plain failure and a retry button.

### Inputs / Fields
- **Composer:** a white 12px-rounded box with a Firm Hairline border holding an auto-growing textarea (15px) and the primary Send button. Focus turns the border Desk Blue with a 3px Blue Wash halo.
- **Suggestions:** fully rounded 30px prompts above the composer; hover turns them Blue Wash with pressed-blue text.

### Navigation
- **Inbox rows:** 8px-rounded rows with avatar, name (600), time (caption, tabular) and a one-line preview; Hover Grey on hover, Blue Wash when active.
- **Order rows:** ID (600, tabular), amount (small, Ink Three) and a status pill; selected rows turn white with an inset Firm Hairline.
- **Tabs:** 48px tall text tabs in Ink Three at 600; selected tabs turn Ink with a 2px Desk Blue underline. The Refund tab carries an amber count badge while a refund is held.
- **Service status:** fully rounded indicators in the top bar, each a dot and name; a down service turns red-tint with red text, a checking one pulses.

### Callouts / Containers
8px-rounded, 1px-bordered blocks with an icon column, a 600 title and 13px copy. Neutral callouts use Inbox Grey; state callouts use the tint fill, line border and ink-colour title and icon of their tone. Memory cards are Inbox Grey with a hairline and clamp at three lines with a "Show more" link.

### The Invoke Trace (signature component)
The live trace of one governed action: a vertical list of stages (Agent, Identity, Task, Context, Policy, Budget, Action, Result, Receipt, Trace), each a 22px icon column joined by a 1px Firm Hairline connector, a 600 label with its value, and a 12px detail line clamped to two lines.
- **Stage tones:** passed stages carry a green check; warnings a slate info icon; skipped and pending stages a grey icon with the label dropped to 400 in Ink Three; failures a red cross.
- **Held:** while the refund awaits approval, the Policy stage becomes an amber-tint row with a Held Hairline inset and amber icon, value and detail.
- **Resolve in place:** when a stage changes, its row settles from Confirmed Green tint to transparent over 250ms and its icon lands from 60% scale over 220ms, both on `cubic-bezier(0.16, 1, 0.3, 1)`. Under reduced motion both collapse to an instant change.
- **Stable frame:** the refund card's status callout holds a 100px minimum height, so the trace below does not move between held and committed.
- **Safety:** every value from the server is inserted as text nodes; data is never parsed as HTML.

## Do's and Don'ts

### Do:
- **Do** keep state colour for evidence: green confirmed, amber held, slate unknown or caveat, red failure.
- **Do** use Desk Blue (`#2f5bea`) for primary actions, selection, focus and the agent's replies, and nowhere else.
- **Do** set every ID, amount, time and count in tabular figures, with machine IDs in the mono stack.
- **Do** separate surfaces with 1px hairlines and tonal steps, and show selection with inset hairlines or a soft 3px ring.
- **Do** draw icons as line SVGs from the shared sprite at stroke 1.75.
- **Do** name a failed dependency in plain words inside a red callout or status indicator, with a way to retry.
- **Do** keep the trace's resolve motion to 250ms (row) and 220ms (icon), and honour reduced motion.

### Don't:
- **Don't** use amber for anything except a held money action.
- **Don't** show an unknown outcome in green or red.
- **Don't** add a second accent hue or tint decorative surfaces with state colours.
- **Don't** use weight 650 (Segoe UI renders it Bold) or any weight outside 400, 600 and the brand's 700.
- **Don't** cast shadows from panes or cards; only the toast floats.
- **Don't** build a dark "AI ops" theme or dress the desk in a costume; and never borrow another product's name, logo or identity.
- **Don't** insert server data with `innerHTML`.
