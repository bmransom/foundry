> **Status:** In progress (2026-12-04) — tracked on the [board](../../ROADMAP.md).

# spec-studio — requirements

A local, collaborative **design-review tool**: it renders a repo's design as two
well-styled Graphviz views — an **architecture** diagram and a **data model** (with field
names) — lets the engineer select and comment on any part, feeds those comments back to the
backend to iterate the design, and once aligned **compiles the design to the foundry spec
markdown** (`requirements.md`/`design.md`/`tasks.md`) an agent then builds from. Reviewed
against both **functional and non-functional** requirements. Dog-fooded: foundry's own
design is the first thing it reviews.

This supersedes the earlier decision-card / "gut-check game" explorations (kept in git
history as throwaway prototypes). What carries forward: the derived-from-source backbone,
knowledge/ADR persistence, and glossary wiring.

## Functional requirements

### US-1 See the design as two diagrams
- AC-1.1 THE tool SHALL render an **architecture** Graphviz view (components/services and
  their interactions, plus architecture decisions) and a **separate data-model** Graphviz
  view showing entities and their **field names**, both derived from the design source.
- AC-1.2 THE diagrams SHALL be well-styled (readable typography, clear edges, grouping) and
  derived read-only — the tool never hand-edits a diagram, it regenerates from the model.

### US-2 Select and comment on any part
- AC-2.1 WHEN the engineer selects a node, edge, or region of either diagram (or a
  requirement/section), THE tool SHALL let them attach a comment anchored to that target.
- AC-2.2 WHEN a comment is submitted, THE tool SHALL send it to the backend so the agent can
  act on it to iterate the design and the views.
- AC-2.3 THE engineer SHALL be able to **resolve** (and reopen) a comment.

### US-3 Two collapsible panes
- AC-3.1 THE right pane SHALL list all conversations/comments with their resolve state and
  be collapsible.
- AC-3.2 THE left pane SHALL show a table of contents of the design (requirements, both
  diagrams, decisions) for quick navigation, and be collapsible.

### US-4 Align, then generate the spec
- AC-4.1 WHEN the design is aligned (comments resolved to the engineer's satisfaction), THE
  tool SHALL generate the foundry spec files (`requirements.md`, `design.md`, `tasks.md`)
  from the design model, in the repo's spec format.
- AC-4.2 THE generated spec SHALL be what an agent picks up to build — i.e. it passes the
  repo's spec-stage gate (Public surface + Invariants present, glossary vocabulary).

### US-5 Review both requirement kinds
- AC-5.1 THE review SHALL cover **functional** requirements (behavior, EARS) and
  **non-functional** requirements (performance, security, reliability, operability, cost),
  each visible and commentable.

## Non-functional requirements

- NFR-1 **Local & self-contained** — runs from one command (`foundry studio <feature>`)
  against the current repo, no external service; stdlib + the system Graphviz `dot` (≥ 2.42).
- NFR-2 **Derived / single-source** — every view and the generated spec come from one design
  model; the UI cannot desync from it (the correctness stance the 2026-12-02 research and
  foundry's docs-sync both favor).
- NFR-3 **Durable, inspectable state** — the design model (`design-model.toml`) and its
  comments (`design-comments.json`) persist as version-controlled files in the spec
  directory (reviewable, diffable), not a hidden database.
- NFR-4 **Responsive** — diagram render + comment round-trip feel immediate at a human-design
  scale (tens of entities/components), not enterprise scale.
- NFR-5 **Honest provenance** — generated specs and decisions use the glossary's canonical
  vocabulary; a coined term is flagged to register (carries from the prototype).

## Out of scope (first build)
Real-time multi-user collaboration; two-way editing of code from the UI; auto-layout beyond
Graphviz; rendering a live codebase's actual architecture (that's the conformance/drift
problem — a later card). The first build reviews the *design*, not the running system.
