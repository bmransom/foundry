> **Status:** In progress (2026-12-04) — tracked on the [board](../../ROADMAP.md).

# spec-studio — tasks

Waves ordered; each task is TDD (its test lands red first) and names its gate. New code
lives in `src/foundry/studio/`; reuse the prototype's ADR/glossary pieces, retire its
card/game surfaces.

## Wave 0 — settle the source + a sample
- **T0** Record the source, renderer, anchoring, and name decisions (design.md
  §Decisions). Author the dog-food model `roadmap/specs/spec-studio/design-model.toml` —
  this tool's own design. *Gate: decisions recorded; T1's test loads the sample.*

## Wave 1 — model + the two views
- **T1** `studio/model.py` (structs + `ModelError`) and `studio/load.py` (`load_model`,
  `anchor_ids`): unknown keys, dangling references, duplicate names, bad enums, and
  non-EARS functional requirements each raise `ModelError`. *Gate: pytest — loads the
  sample; each seeded defect fails.*
- **T2** `studio/render.py`: `to_dot` for both views — architecture (components +
  interactions + decisions) and data-model (entities + **field names** + relationships),
  styled — and `render_svg` (system `dot` ≥ 2.42, `RendererError` when missing). CI installs
  graphviz. *Gate: pytest — every view element id appears in the DOT and the SVG; render
  latency on the sample recorded (< 1 s).*

## Wave 2 — the review UI + comments
- **T3** `foundry studio <feature>`: serve the UI — left TOC pane (collapsible), center
  canvas (both views), right comments pane (collapsible; resolve/reopen; orphaned
  comments flagged). Click an element → `post_comment`; comments persist to
  `design-comments.json`. A feature Scenario drives select→comment→resolve through the
  real entrypoint. *Gate: `foundry gate`; Scenario green.*

## Wave 3 — compile to spec
- **T4** Settle the two open questions, then `generate_specs(model) -> SpecBundle` +
  `write_specs`: emit `roadmap/specs/<feature>/{requirements,design,tasks}.md` from the
  aligned model, functional + non-functional requirements, in the repo's spec format.
  *Gate: pytest — the generated spec passes the spec-stage checks (Public surface +
  Invariants present; `foundry rubric spec` obligations).*

## Wave 4 — close
- **T5** Knowledge: glossary terms (spec-studio, design model, element id) with
  provenance; board row. Retire the prototype surfaces listed in design.md §Reuse and
  retirement. Dog-food: review this tool's own design in the tool and generate its next
  spec. *Gate: `foundry gate`.*
- **T6** Fresh-context `code-review`; apply findings. *Gate: `CODE_REVIEW: PASS`.*
