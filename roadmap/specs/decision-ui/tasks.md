> **Status:** In progress (2026-12-04) — tracked on the [board](../../ROADMAP.md).

# decision-ui — tasks

Waves ordered; each task is TDD and names its gate. Build the design-review tool; reuse the
prototype's ADR/glossary/derived-server pieces, supersede its card/game surfaces.

## Wave 0 — settle the source + a sample
- **T0** Resolve open-question #1 (where the `DesignModel` source lives) and #2 (Graphviz
  delivery). Author one sample model — dog-food: **this tool's own design** — so there's a
  real model to render and review. *Gate: a recorded decision; the sample loads.*

## Wave 1 — model + the two views
- **T1** `DesignModel` + `load_model` (+ dangling-anchor and EARS checks). *Gate: pytest —
  loads the sample, rejects a bad model.*
- **T2** `to_dot` + `render_svg` for both views: architecture (components + interactions +
  decisions) and data-model (entities + **field names** + relationships), well-styled.
  *Gate: pytest — the DOT contains the entities, their fields, and the interactions.*

## Wave 2 — the review UI + comments
- **T3** `foundry design`: serve the UI — left TOC pane (collapsible), center canvas (both
  diagrams), right comments pane (collapsible, resolve/reopen). Select a node/edge/section →
  `post_comment`; comments persist as version-controlled files. A feature Scenario drives
  select→comment→resolve through the real entrypoint. *Gate: `foundry gate`; Scenario green.*

## Wave 3 — compile to spec
- **T4** `generate_specs(model) -> SpecBundle`: emit `roadmap/specs/<feature>/{requirements,
  design,tasks}.md` from the aligned model, functional + non-functional requirements, in the
  repo's spec format. *Gate: pytest — the generated spec passes the spec-stage checks
  (Public surface + Invariants present; `foundry rubric spec` obligations).*

## Wave 4 — close
- **T5** Knowledge (glossary terms: design model, design-review, the two view kinds), board
  row, rename the card if adopted (OQ #6). Dog-food: review this tool's own design in the
  tool and generate its next spec. *Gate: `foundry gate`.*
- **T6** Fresh-context `code-review`; apply findings. *Gate: `CODE_REVIEW: PASS`.*
