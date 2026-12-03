> **Status:** In progress (2026-12-02) — tracked on the [board](../../ROADMAP.md).

# decision-ui — requirements (prototype)

A solo engineer makes high-level architectural decisions better when the options sit in
front of them with their tradeoffs, not buried in prose. This is the spec for a
**throwaway-grade prototype** — enough to *play with the interaction* and judge it before
the final design is locked, not the production tool. Deep research (2026-12-02) grounds
the shape: MADR-format decisions, a derived read-only surface, a human-in-the-loop widget
(not an agentation-style annotate-the-page loop), and the glossary as the vocabulary the
decisions must use.

Scope is deliberately thin. The prototype answers one question: **does presenting a
decision as an interactive card — options, consequences, pick, rationale — feel clean, and
does landing it as a glossary-wired ADR fit the foundry workflow?**

## US-1 See the open decisions

As the engineer, I want the prototype to show the decisions awaiting me, drawn from the
repo, so I review the real design, not a mock.

- AC-1.1 WHEN the prototype starts in a foundry repo, THE SYSTEM SHALL read the repo's open
  decisions from source and present each as a card showing its context, options, and each
  option's consequences.
- AC-1.2 WHEN the source has no open decisions, THE SYSTEM SHALL say so rather than show an
  empty or fabricated card.
- AC-1.3 THE presented view SHALL be **derived read-only** — the prototype never edits the
  design model or diagrams it renders.

## US-2 Make a decision

As the engineer, I want to choose an option and say why, in the UI, so the decision and its
rationale are captured together.

- AC-2.1 WHEN the engineer selects an option on a decision card and enters a rationale, THE
  SYSTEM SHALL record the chosen option, the rationale, and a timestamp.
- AC-2.2 WHEN no option is selected, THE SYSTEM SHALL NOT let the decision be recorded.
- AC-2.3 WHEN the engineer defers a decision, THE SYSTEM SHALL leave it open and move on.

## US-3 Land it as a glossary-wired ADR

As the engineer, I want a made decision to become a durable ADR in the knowledge base,
written in the project's vocabulary, so decisions are first-class knowledge.

- AC-3.1 WHEN a decision is recorded, THE SYSTEM SHALL write it as a `decision`-typed OKF
  record (MADR shape: context, considered options, outcome, consequences) under `knowledge/`.
- AC-3.2 THE written record SHALL be append-only: a later change supersedes it, never
  rewrites it.
- AC-3.3 WHEN a decision's text uses a domain term absent from `knowledge/glossary.md`, THE
  SYSTEM SHALL flag it (a soft vocabulary check), so the engineer coins-and-registers or
  rewords — it SHALL NOT silently accept undefined vocabulary.

## US-4 Playable in one sitting

As the engineer, I want to run the prototype locally with one command and exercise the full
loop, so I can judge the interaction before committing to the final design.

- AC-4.1 THE prototype SHALL launch from a single command against the current repo and need
  no service beyond the local machine.

## Out of scope (deferred to the final design)

Stated so the prototype stays thin and the review doesn't grade it as the product: the full
C4 model and drift/conformance check against code; two-way editing of diagrams or model;
adopting an agent-UI framework (AG-UI/CopilotKit) — the prototype uses a plain local web
view; a hard vocabulary linter in the gate; and a formal ADR↔board↔model link mechanism
(the prototype carries a free-text card reference).
