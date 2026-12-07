> **Status:** Done (2026-12-06) — built, `CODE_REVIEW: PASS`, folded into the system model; merged via #102; tracked on the [board](../../ROADMAP.md).

# spec-studio — requirements

A local, collaborative **design-review tool**: it renders a feature's design model as two
views laid out by Graphviz — an **architecture** diagram and a **data model** (with field
names) — lets the engineer comment on any element, keeps those comments where the agent
reads them to iterate the design, and **generates the model-owned blocks of the foundry
spec** (the requirement lists here, the diagrams in `design.md`) that an agent builds
from. It reviews both **functional and non-functional** requirements. Dog-fooded: its own
design (`design-model.toml` beside this file) is the first thing it reviews.

This supersedes the decision-surface prototype (`foundry decide`) and its unshipped
"gut-check game"; its stdlib server pattern carries forward, and T5 retired the rest.

## Persona and journey

The user is a **Principal Engineer designing a new feature** in a system they know well
but not perfectly. They live in an IDE, think in dependencies and contracts, and need to
hand an agent a spec it can build without guessing. Their journey, and what the studio
owes them at each step:

| Stage | Their question | The studio's answer |
|---|---|---|
| Orient | What exists around this area today, and who depends on what? | the system model in the Explorer, the command palette, Depends on / Used by in the Inspector |
| Frame | What does this feature add, modify, and rely on? | a Changes view of the delta (A / M / U / D / I), decorations everywhere |
| Shape | Is the design sound, and what does it put at risk? | diagram and source one keystroke apart (F12), impact with its dependency path |
| Decide and specify | Are the decisions made and every criterion traced? | an Inspector per element: definition, relations, traces, decisions |
| Review | What do reviewers want changed? | comment threads on elements, resolved in place |
| Ready | What is left before an agent can build it? | a Problems panel (F8) and a status bar with the count |

## Functional requirements

Generated from `design-model.toml`: edit the model, then run
`foundry studio spec-studio --generate`.

<!-- generated:functional-requirements · edit design-model.toml, not this block -->
### US-1 See the design as two diagrams
A reviewer understands a design from its shape: how the parts talk and what the data
holds. Two views drawn from one model show both.
- AC-1.1 THE tool SHALL render an architecture view of the components, interactions, and
  decisions, derived from the design model.
- AC-1.2 WHEN the design model changes, THE tool SHALL redraw both views from it.
- AC-1.3 WHEN the engineer drags a design card, THE tool SHALL move it with its edges.
- AC-1.4 WHEN the engineer double-clicks a design card, THE tool SHALL zoom to fit it with
  its neighbors.
- AC-1.5 WHEN the engineer reopens the studio, THE tool SHALL show each dragged design
  card where the engineer left it.
- AC-1.6 THE tool SHALL render a data-model view of the entities with their field names,
  derived from the design model.
- AC-1.7 WHEN the engineer double-clicks a bounded-context group, THE tool SHALL zoom to
  fit the group.
- AC-1.8 WHEN the engineer resets the layout, THE tool SHALL return every design card to
  its laid-out place.
- AC-1.9 IF the design model does not load, THEN THE tool SHALL show the error, naming the
  file and the element, instead of a view.
- AC-1.10 IF Graphviz dot is missing or older than 2.42, THEN THE tool SHALL name the
  command that installs it.

### US-2 Select and comment on any part
Feedback is only actionable when it points at something, so every comment anchors to one
element and the agent knows exactly what to change.
- AC-2.1 WHEN the engineer selects a diagram element or a requirement, THE tool SHALL show
  a comment composer anchored to that element.
- AC-2.2 WHEN a comment is submitted, THE tool SHALL persist it in the feature's
  `design-comments.json`.
- AC-2.3 WHEN the engineer resolves or reopens a comment, THE tool SHALL persist the new
  status.
- AC-2.4 IF a comment names an element the model does not have, THEN THE tool SHALL reject
  it and store nothing.
- AC-2.5 WHILE a comment's element is no longer in the model, THE tool SHALL list the
  comment flagged orphaned.

### US-3 A side bar for the model and its comments
The engineer wants the whole model and every thread one click away, and the canvas to
themselves when they need it.
- AC-3.1 THE tool SHALL list every comment with its status in the side bar's Comments
  view.
- AC-3.2 THE tool SHALL show an Explorer in the side bar listing the stories with their
  requirements, the components, the entities with their fields, and the decisions.
- AC-3.3 WHEN the engineer presses Cmd+B, THE tool SHALL hide the side bar.

### US-4 Align, then generate the spec
Once the design is agreed, the spec should say the same thing, without anyone retyping it.
- AC-4.1 WHEN the engineer generates the spec, THE tool SHALL write the blocks the model
  owns into `requirements.md` and `design.md`.
- AC-4.2 WHEN the engineer generates the spec, THE tool SHALL report each phrase the
  repo's prose linter bans in the text it generated.
- AC-4.3 WHEN the engineer regenerates the spec, THE tool SHALL rewrite only the blocks it
  marks as generated and keep every hand-written line.
- AC-4.4 WHILE a generated block differs from the model, THE tool SHALL list it on the
  punch list.
- AC-4.5 WHEN the engineer generates the spec and a spec file is missing, THE tool SHALL
  create it, `tasks.md` included, from a skeleton: the status header, the spec format's
  required headings, and the generated blocks.
- AC-4.6 WHILE a generated block differs from the model, THE gate SHALL fail, naming the
  block.
- AC-4.7 WHEN the engineer runs foundry studio with --schema, THE tool SHALL print the
  JSON Schema of design-model.toml.

### US-5 Review both requirement kinds
Performance, reliability, and the other qualities shape a design as much as features do,
so they get the same review.
- AC-5.1 THE tool SHALL show the functional and the non-functional requirements.
- AC-5.2 WHEN the engineer comments on a non-functional requirement, THE tool SHALL accept
  the comment as it does for a functional one.

### US-6 Focus on a feature
A feature's model is a delta on the repo's system model (its snapshot
`knowledge/architecture/design-model.toml` plus the fold log), linked by element id, so
the studio can show just what the feature touches.
- AC-6.1 IF a feature model touches an element id the system model does not have, THEN THE
  tool SHALL reject the model, naming the id.
- AC-6.2 IF a feature model defines an element the system model already has, THEN THE tool
  SHALL reject the redefinition and point to a touch instead.
- AC-6.3 WHERE the model is a feature delta, THE tool SHALL show a Focus scope of the
  feature's changes, the elements that depend on them, the elements they depend on
  directly, and the elements the feature declares it uses, and hide the rest.
- AC-6.4 WHEN the engineer switches to the System scope, THE tool SHALL show the whole
  system model with the feature's elements marked by change.
- AC-6.5 IF a requirement lists an element id outside the feature's focus set, THEN THE
  tool SHALL reject the model, naming the id.
- AC-6.6 WHILE a decision affects several elements, THE tool SHALL show it on every
  affected design card.
- AC-6.7 IF a decision names an affected element id that does not resolve, THEN THE tool
  SHALL reject the model, naming the id.
- AC-6.8 IF a feature's decision affects an element outside the feature's focus set, THEN
  THE tool SHALL reject the model, naming the id.
- AC-6.9 WHILE an element depends on a feature's change, directly or through other
  elements, THE tool SHALL mark it as impact, unless it reaches the change only through an
  element the feature declares it uses.
- AC-6.10 WHEN the engineer selects one copy of a decision, THE tool SHALL highlight every
  copy.
- AC-6.11 IF a feature model touches the same element id twice, THEN THE tool SHALL reject
  the model, naming the id.

### US-7 Know what's left
While building, the engineer needs everything still open in one place — decisions,
comments, names to spell out, out-of-date generated blocks, criteria nothing checks yet —
and a fast way to step through it, in the studio and in the terminal. The **punch list**
is that place: derived from the model, the comments, and the Scenarios, never maintained
by hand.
- AC-7.1 THE tool SHALL derive the feature's punch list from its open decisions, its open
  comments, its names to spell out, its out-of-date generated blocks, and the acceptance
  criteria no Scenario checks.
- AC-7.2 WHEN a Scenario in features/ is tagged with an acceptance criterion's id, THE
  tool SHALL count that criterion as checked.
- AC-7.3 THE tool SHALL list the punch list grouped by kind.
- AC-7.4 WHEN the engineer presses N, THE tool SHALL move the canvas to the next
  punch-list item.
- AC-7.5 WHEN the engineer runs foundry studio with --check, THE tool SHALL print the
  punch list grouped by kind.
- AC-7.6 WHILE the punch list is empty, THE tool SHALL show the feature as ready to build.
- AC-7.7 IF a name the feature defines contains a known abbreviation or a word of three
  letters or fewer with no vowel, THEN THE tool SHALL list the name on the punch list,
  with a suggested spelling for an abbreviation, unless the glossary or the allowlist
  defines the word.
- AC-7.8 WHEN the engineer selects an open decision, THE tool SHALL show the question,
  context, options with their trade-offs, and recommendation it carries.
- AC-7.9 WHEN the engineer chooses a decision's option, THE tool SHALL post the choice in
  the decision's thread.
- AC-7.10 WHEN the engineer chooses a decision's option, THE tool SHALL wake a listening
  agent with a decision.chosen event.
- AC-7.11 THE tool SHALL link each punch-list item to its element.
- AC-7.12 WHEN the engineer runs foundry studio with --check, THE tool SHALL exit non-zero
  while the punch list is not empty.
- AC-7.13 THE tool SHALL link each punch-list item to its source location.

### US-8 Work in a design IDE
The studio behaves like the IDE the engineer already uses: a workbench, keyboard-first,
with the model's source one keystroke from any element.
- AC-8.1 THE tool SHALL lay out as a workbench: an activity bar, a side bar, tabbed
  editors with breadcrumbs, an Inspector, a bottom panel, and a status bar.
- AC-8.2 WHEN the engineer presses Cmd+K, THE tool SHALL open a command palette that finds
  any element or command by fuzzy name.
- AC-8.3 WHEN the engineer selects an element, THE tool SHALL show its definition site,
  relations, traced requirements, decisions, and comments in the Inspector.
- AC-8.4 WHEN the engineer goes to an element's definition, THE tool SHALL show the model
  source at the element's line.
- AC-8.5 WHEN the engineer selects an impacted element, THE tool SHALL show the dependency
  path from it to the change that impacts it.
- AC-8.6 WHERE the model is a feature delta, THE tool SHALL decorate every element in the
  Explorer with its change (added, modified, used, impact), as a source-control view does.
- AC-8.7 WHEN the engineer views an element's definition, THE tool SHALL link to the same
  line in their editor.
- AC-8.8 WHERE the model is a feature delta, THE tool SHALL list the feature's added,
  modified, used, and impacted elements in a Changes view.

### US-9 Stay in the loop with the agent
A comment is only useful if someone answers it. Every review action lands in an event log
the agent listens to, and the engineer can see whether anyone is listening.
- AC-9.1 WHEN the engineer or the agent posts, replies to, resolves, or reopens a comment,
  THE tool SHALL append the event, with its actor, to the feature's event log.
- AC-9.2 WHEN the model reloads, THE tool SHALL append a model.reloaded event to the
  feature's event log.
- AC-9.3 WHEN the engineer's selection rests on an element for 800 ms, THE tool SHALL
  append a selected event to the feature's event log.
- AC-9.4 THE tool SHALL show whether an agent is listening, from the age of the agent's
  heartbeat.
- AC-9.5 WHILE an open thread's last word — its root's, or its last reply's — is the
  engineer's, THE tool SHALL mark the thread as awaiting an answer.
- AC-9.6 WHEN the punch list's counts change, THE tool SHALL append a problems.changed
  event to the feature's event log.
- AC-9.7 WHEN the engineer posts, replies to, or reopens a comment, THE tool SHALL return
  a listening agent's --wait with the event.
- AC-9.8 THE tool SHALL show the feature's event log in an Activity panel.

### US-10 Fold a merged feature into the system model
When a feature merges, the system should learn what it added or removed without anyone
copying elements by hand, and the feature's own model should keep saying what it changed.
- AC-10.1 WHEN the engineer folds a feature the fold log does not list, THE tool SHALL
  append to the fold log the feature, the date, and checksums of the feature's structure
  and of the system model it was checked against.
- AC-10.2 THE tool SHALL derive the system model from its snapshot and every folded
  feature's delta, in fold order.
- AC-10.3 WHILE a feature is folded, THE tool SHALL check its model against the system
  model as it stood before its fold.
- AC-10.4 IF a folded feature's structure, or the structure of the system model before its
  fold, no longer matches its fold's checksums, THEN THE tool SHALL reject the model,
  naming the feature and its fold date, or the snapshot when the snapshot changed.
- AC-10.5 IF the engineer folds a feature that has no base, does not load (its own fold's
  checksums aside), or is folded but not the last fold, THEN THE tool SHALL refuse and
  change nothing.
- AC-10.6 WHILE a feature is folded, THE tool SHALL show its fold date in the status bar.
- AC-10.7 WHEN the engineer folds the feature that is the last fold, THE tool SHALL
  re-record its entry against the system model before it, even when its structure or that
  system changed.
- AC-10.8 WHILE a feature touches a component or an entity with change remove, THE tool
  SHALL mark the element removed on the canvas, in the Explorer, and in the Changes view.
- AC-10.9 WHILE a folded feature removes an element, THE tool SHALL leave out of the
  system model after its fold the element, every edge to or from it, and its id and its
  fields' ids in every decision's affects.
- AC-10.10 IF a touch with change remove names anything but a component or an entity, or
  carries interactions, THEN THE tool SHALL reject the model, naming the touch.
- AC-10.11 IF a Done roadmap card's Spec names a spec directory whose design model has a
  base, and that feature is missing from the fold log, THEN THE gate SHALL fail, naming
  the card.
- AC-10.12 IF a feature adds an edge to an element it removes, or touches a field of an
  entity it removes, THEN THE tool SHALL reject the model, naming the edge or the touch.
- AC-10.13 WHILE a feature removes an element, THE tool SHALL mark the element removed in
  the feature's generated diagrams.
<!-- /generated:functional-requirements -->

## Non-functional requirements

<!-- generated:non-functional-requirements · edit design-model.toml, not this block -->
- NFR-1 **Local & self-contained** (operability) — runs from one command (`foundry studio
  <feature>`) against the current repo with no external service: stdlib plus the system
  Graphviz `dot` (≥ 2.42); `git`, when present, names the branch.
- NFR-2 **Derived / single-source** (reliability) — every view and every generated block
  derive from one design model; the UI cannot desync from it.
- NFR-3 **Durable, inspectable state** (maintainability) — the model, its comments, and
  the fold log persist as version-controlled files: the model (`design-model.toml`) and
  its comments (`design-comments.json`) in the spec directory, the fold log in
  `knowledge/architecture/`.
- NFR-4 **Responsive** (performance) — a view lays out in under 1 s, and a comment
  round-trips through the server (post, persist, serve the new state) in under 300 ms, at
  the dog-food model's size.
- NFR-5 **Honest provenance** (maintainability) — `--generate` flags each backticked,
  word-like term that neither the glossary nor the model defines, and the punch list flags
  each name a reader must decode.
<!-- /generated:non-functional-requirements -->

## Out of scope (first build)
Real-time multi-user collaboration; anchoring to diagram regions (clusters) or prose
sections; persisting ADRs from the UI; editing the model from the UI; auto-layout beyond
Graphviz; rendering a live codebase's actual architecture (the conformance problem: the
`design-conformance` roadmap card). What the fold leaves out is listed in `design.md`
§Folding (Out of scope). The first build reviews the *design*, not the running system.
