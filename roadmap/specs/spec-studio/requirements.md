> **Status:** In progress (2026-12-04) — tracked on the [board](../../ROADMAP.md).

# spec-studio — requirements

A local, collaborative **design-review tool**: it renders a feature's design model as two
Graphviz views — an **architecture** diagram and a **data model** (with field names) — lets
the engineer comment on any element, persists those comments where the agent reads them to
iterate the design, and once aligned **compiles the model to the foundry spec markdown**
(`requirements.md`/`design.md`/`tasks.md`) an agent then builds from. It reviews both
**functional and non-functional** requirements. Dog-fooded: its own design
(`design-model.toml` beside this file) is the first thing it reviews.

This supersedes the decision-card / "gut-check game" prototype (`foundry decide`); its
stdlib server pattern carries forward, and T5 retires the rest.

## Persona and journey

The user is a **Principal Engineer designing a new feature** in a system they know well but
not perfectly. They live in an IDE, think in dependencies and contracts, and need to hand an
agent a spec it can build without guessing. Their journey, and what the studio owes them at
each step:

| Stage | Their question | The studio's answer |
|---|---|---|
| Orient | What exists around this area today, and who depends on what? | the system model in an explorer, quick open, find references |
| Frame | What does this feature add, modify, and rely on? | a Changes view of the delta (A / M / U), decorations everywhere |
| Shape | Is the design sound, and what does it put at risk? | diagram and source side by side, impact with its dependency path |
| Decide and specify | Are the decisions made and every criterion traced? | an inspector per element: definition, relations, traces, decisions |
| Review | What do reviewers want changed? | comment threads on elements, resolved in place |
| Ready | What is left before an agent can build it? | a problems panel (F8) and a status bar with the count |

## Functional requirements

Generated from `design-model.toml`: edit the model, then run
`foundry studio spec-studio --generate`.

<!-- generated:functional-requirements · edit design-model.toml, not this block -->
### US-1 See the design as two diagrams
- AC-1.1 THE tool SHALL render an architecture view (components, interactions, decisions)
  and a separate data-model view (entities with their field names), both derived from the
  design model.
- AC-1.2 THE tool SHALL regenerate both views from the model and never hand-edit a
  diagram.
- AC-1.3 WHEN the engineer drags a card, THE tool SHALL move it with its edges.
- AC-1.4 WHEN the engineer double-clicks a card or a context group, THE tool SHALL zoom to
  fit it with its neighbors.
- AC-1.5 WHEN the engineer reopens the studio, THE tool SHALL show each dragged card where
  the engineer left it, until the engineer resets the layout.

### US-2 Select and comment on any part
- AC-2.1 WHEN the engineer selects a diagram element or a requirement, THE tool SHALL show
  a comment composer anchored to that element.
- AC-2.2 WHEN a comment is submitted, THE tool SHALL persist it where the agent reads it
  to iterate the design.
- AC-2.3 WHEN the engineer resolves or reopens a comment, THE tool SHALL persist the new
  status.

### US-3 Panes that fold away
- AC-3.1 THE tool SHALL list every comment with its status in the side bar's Comments
  view, which folds away.
- AC-3.2 THE tool SHALL show a side bar Explorer, which folds away, listing the
  requirements, both views, and the decisions.

### US-4 Align, then generate the spec
- AC-4.1 WHEN the engineer generates the spec, THE tool SHALL write the blocks the model
  owns into `requirements.md` and `design.md`.
- AC-4.2 THE spec files the tool writes SHALL pass the repo's deterministic spec checks:
  EARS criteria, the prose linter, and the generated-block check.
- AC-4.3 WHEN the engineer regenerates the spec, THE tool SHALL rewrite only the blocks it
  marks as generated and keep every hand-written line.
- AC-4.4 WHEN a generated block no longer matches the model, THE tool SHALL list it on the
  punch list and fail the gate.
- AC-4.5 WHEN the engineer generates the spec and a spec file is missing, THE tool SHALL
  create it, `tasks.md` included, from the spec format's skeleton.

### US-5 Review both requirement kinds
- AC-5.1 THE tool SHALL show functional and non-functional requirements, each commentable.

### US-6 Focus on a feature
A feature's model is a delta on the repo's system model
(`knowledge/architecture/design-model.toml`), linked by element id, so the studio can show
just what the feature touches.
- AC-6.1 WHEN a feature model names a base system model, THE tool SHALL resolve each
  touched element id against it and reject an id that does not resolve.
- AC-6.2 WHEN a feature model defines an element its base already has, THE tool SHALL
  reject the redefinition and point to a touch instead.
- AC-6.3 THE tool SHALL show a Focus view of a feature's changes, the elements that depend
  on them, and the elements they depend on, and hide the rest.
- AC-6.4 WHEN the engineer switches to the System view, THE tool SHALL show the whole
  system model with the feature's elements marked by change.
- AC-6.5 WHEN a requirement lists the element ids it touches, THE tool SHALL reject an id
  outside the feature's focus set.
- AC-6.6 WHEN a decision affects several elements, THE tool SHALL show it on every
  affected card.
- AC-6.7 WHEN a decision names an affected element id that does not resolve, THE tool
  SHALL reject it.
- AC-6.8 WHEN a feature's decision affects an element outside the feature's focus set, THE
  tool SHALL reject it.
- AC-6.9 WHEN an element depends on a feature's change, directly or through other
  elements, THE tool SHALL mark it as impact, unless it reaches the change only through an
  element the feature declares it uses.
- AC-6.10 WHEN the engineer selects one copy of a decision, THE tool SHALL highlight every
  copy.

### US-7 Know what's left
While building, the engineer needs everything still open in one place — decisions,
comments, criteria nothing checks yet — and a fast way to step through it, in the studio
and in the terminal. The **punch list** is that place: derived from the model, the
comments, and the Scenarios, never maintained by hand.
- AC-7.1 THE tool SHALL derive the feature's punch list from its open decisions, its open
  comments, its names to spell out, its out-of-date generated blocks, and the acceptance
  criteria no Scenario checks.
- AC-7.2 WHEN a Scenario in features/ is tagged with an acceptance criterion's id, THE
  tool SHALL count that criterion as checked.
- AC-7.3 THE tool SHALL list the punch list grouped by kind, each item linking to its
  element and its source location.
- AC-7.4 WHEN the engineer presses N, THE tool SHALL move the canvas to the next
  punch-list item.
- AC-7.5 WHEN the engineer runs foundry studio with --check, THE tool SHALL print the
  punch list and exit non-zero while it is not empty.
- AC-7.6 WHEN the punch list is empty, THE tool SHALL show the feature as ready.
- AC-7.7 WHEN a name the feature defines contains an abbreviation or a short word with no
  vowel, THE tool SHALL list it on the punch list with a suggested spelling, unless the
  glossary defines it.
- AC-7.8 WHEN the engineer selects an open decision, THE tool SHALL show its question,
  context, options with their trade-offs, and the agent's recommendation.
- AC-7.9 WHEN the engineer chooses a decision's option, THE tool SHALL post the choice in
  the decision's thread.
- AC-7.10 WHEN the engineer chooses a decision's option, THE tool SHALL wake a listening
  agent with a decision.chosen event.

### US-8 Work in a design IDE
The studio behaves like the IDE the engineer already uses: a workbench, keyboard-first,
with the model's source one keystroke from any element.
- AC-8.1 THE tool SHALL lay out as a workbench: an activity bar, a side bar, tabbed
  editors with breadcrumbs, an inspector, a bottom panel, and a status bar.
- AC-8.2 WHEN the engineer presses Cmd+K, THE tool SHALL open a command palette that finds
  any element or command by fuzzy name.
- AC-8.3 WHEN the engineer selects an element, THE tool SHALL show its definition site,
  relations, traced requirements, decisions, and comments in the inspector.
- AC-8.4 WHEN the engineer goes to an element's definition, THE tool SHALL show the model
  source at the element's line.
- AC-8.5 WHEN an element is impacted, THE tool SHALL show the dependency path from it to
  the change that impacts it.
- AC-8.6 THE tool SHALL decorate every element in the explorer with its change (added,
  modified, uses, impact), as a source-control view does.
- AC-8.7 WHEN the engineer views an element's definition, THE tool SHALL link to the same
  line in their editor.

### US-9 Stay in the loop with the agent
A comment is only useful if someone answers it. Every review action lands in an event log
the agent listens to, and the engineer can see whether anyone is listening.
- AC-9.1 WHEN the engineer or the agent posts, replies to, resolves, or reopens a comment,
  THE tool SHALL append the event, with its actor, to the feature's event log.
- AC-9.2 WHEN the model reloads or the punch list changes, THE tool SHALL append the event
  to the feature's event log.
- AC-9.3 WHEN the engineer's selection settles on an element, THE tool SHALL append a
  selected event to the feature's event log.
- AC-9.4 THE tool SHALL show whether an agent is listening, from the age of the agent's
  heartbeat.
- AC-9.5 WHEN an engineer's comment has no agent reply after it, THE tool SHALL mark the
  thread as waiting for the agent.
<!-- /generated:functional-requirements -->

## Non-functional requirements

<!-- generated:non-functional-requirements · edit design-model.toml, not this block -->
- NFR-1 **Local & self-contained** (operability) — runs from one command (`foundry studio
  <feature>`) against the current repo with no external service: stdlib plus the system
  Graphviz `dot` (≥ 2.42).
- NFR-2 **Derived / single-source** (reliability) — every view and every generated block
  derive from one design model; the UI cannot desync from it.
- NFR-3 **Durable, inspectable state** (maintainability) — the model (`design-model.toml`)
  and its comments (`design-comments.json`) persist as version-controlled files in the
  spec directory.
- NFR-4 **Responsive** (performance) — a view renders in under 1 s and a comment
  round-trips in under 300 ms at tens of elements.
- NFR-5 **Honest provenance** (maintainability) — generated specs use the glossary's
  canonical vocabulary and flag a coined term.
<!-- /generated:non-functional-requirements -->

## Out of scope (first build)
Real-time multi-user collaboration; anchoring to diagram regions (clusters) or prose
sections; persisting ADRs from the UI; two-way editing of code from the UI; auto-layout
beyond Graphviz; rendering a live codebase's actual architecture (the conformance/drift
problem — a later card). The first build reviews the *design*, not the running system.
