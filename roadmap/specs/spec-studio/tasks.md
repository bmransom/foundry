> **Status:** In progress (2026-12-04) — tracked on the [board](../../ROADMAP.md).

# spec-studio — tasks

Waves ordered; each task is TDD (its test lands red first) and names its gate. New code
lives in `src/foundry/studio/`; reuse the prototype's server pattern; T5 retires the rest.

## Wave 0 — settle the source + a sample
- **T0** Record the source, renderer, anchoring, and name decisions (design.md
  §Decisions). Author the dog-food model `roadmap/specs/spec-studio/design-model.toml` —
  this tool's own design. *Gate: decisions recorded; T1's test loads the sample.*

## Wave 1 — model + the two views
- **T1** `studio/model.py` (structs + `ModelError`) and `studio/load.py` (`load_model`,
  `anchor_ids`). Each rule in design.md §Public surface and §Wire formats gets a seeded
  defect that must raise `ModelError`: unknown key, missing required key, empty or
  whitespace name, duplicate name in scope, element-id collision, dangling reference, bad
  enum, story/category wrong for the kind, a story id off `US-<n>`, a non-EARS or
  `SHALL be able to` functional statement, and a `feature` that differs from the directory
  name. A drift test asserts each `AC-` criterion in `requirements.md` matches the model's
  statement once both collapse whitespace and drop backticks. *Gate: pytest — loads the sample; every seeded defect fails; the drift test
  fails on an edited statement.*
- **T2** `studio/render.py`: `to_dot` for both views — architecture (components +
  interactions + decisions) and data-model (entities + **field names** + relationships),
  per design.md §Interfaces — `run_dot` (system `dot` ≥ 2.42, `RendererError` when missing
  or failing), and `layout`; the page draws each view and lets the engineer drag cards,
  pan, and zoom (AC-1.3). CI installs graphviz. *Gate: pytest — each view's clickable ids
  are placed in its layout; a seeded missing row fails; cards never overlap; layout latency
  on the sample recorded (< 1 s).*

## Wave 2 — the review UI + comments
- **T3** `foundry studio <feature>`: serve the UI — a collapsible navigation pane (now the
  Explorer), center canvas (both views), a collapsible comments pane (now the side bar's
  Comments view; resolve/reopen; orphaned
  comments flagged). Click an element → `post_comment`; comments persist to
  `design-comments.json`. A feature Scenario drives select→comment→resolve through the
  real entrypoint. *Gate: `foundry gate`; Scenario green.*

## Wave 2b — feature focus (US-6)
- **T3a** Seed the system model `knowledge/architecture/design-model.toml`: foundry's own
  architecture and data model, drafted from the code. *Gate: it loads; foundry gate.*
- **T3b** `base` + `[[touch]]` + requirement `touches` in the loader, `focus_set`, and the
  merge; one seeded defect per rule (dangling touch, redefinition, touches outside the
  focus set). Make spec-studio's own model the first delta on the system model. *Gate:
  pytest — every seeded defect fails; the dog-food delta loads.*
- **T3c** `layout(..., scope=)` and a Focus / System toggle on the canvas: focus cards
  badged New / Modify / Use, one hop of faded context, the rest hidden. *Gate: pytest on
  the focus layout; the Playwright check (T4f) toggles both scopes.*
- **T3d** Decisions span elements: `affects` takes element ids in either view (migrate the
  dog-food model's bare names); a decision row on every affected card, copies selected
  together. *Gate: pytest — a dangling or out-of-focus `affects` id fails; the layout puts
  the row on each card; the Playwright check (T4f) selects one copy and sees all highlighted.*

## Wave 2c — know what's left (US-7)
- **T3e** `punch_list` with `path:line` locations, and `foundry studio <feature> --check`
  (`--json`, exit 1 while items remain); tag `features/studio.feature` Scenarios with the
  criteria they check. *Gate: pytest — each item kind appears in order and disappears
  when resolved; an untagged criterion is listed with its requirements.md line; `--check`
  exits 1, then 0 once the list is empty.*
- **T3f** The punch list in the **Problems** panel (grouped, counts, rows link to the canvas, `N` /
  `Shift+N`, Scenario stub to copy) and the status bar's count. *Gate: the Playwright check
  (T4f) steps to the next item with `N`.*
- **T3j** *(from review c7, c9)* The name check (AC-7.7, `names.py`, a `rename` punch
  item) and decisions you can settle (AC-7.8–7.9: `DecisionOption`, the Inspector's
  options with **Choose**, `POST /api/decisions/<id>/choose`, `decision.chosen` wakes the
  agent). *Gate: pytest — an abbreviation is flagged and a glossary word is not;
  `recommended`/`chosen` must name an option; choosing posts in the thread and wakes the
  agent.*

## Wave 2d — stay in the loop (US-9)
- **T3g** `EventLog` + actors on the review loop + `model.reloaded` / `problems.changed` /
  `selected`; `--wait`, `--reply`, `/api/events`, presence on `/api/version`;
  `.foundry/studio/` gitignored. *Gate: pytest — each action appends with its actor;
  `--wait` returns on an engineer comment; presence follows the heartbeat's age.*
- **T3h** The status bar's listening indicator, the thread's "waiting for the agent" mark,
  and an Activity panel over the log; the session agent listens with `--wait`. *Gate: the
  Playwright check (T4f) posts a comment and sees the thread marked waiting for the agent.*
- **T3i** *(moved to the `studio-agent` card)* `foundry studio <feature> --agent`: answer
  each new comment through a harness with no session open (decision `headless-agent`).

## Wave 2e — work in a design IDE (US-8)
- **T3k** *(built alongside Wave 2d)* The workbench: an activity bar; a side bar (Explorer
  with A/M/U/I decorations, Changes, Comments); tabs with breadcrumbs; the Inspector; a
  bottom panel (Problems, Impact, Activity); a status bar; the command palette (Cmd+K); go
  to definition (F12) with the model source. *Gate: the Playwright check (T4f) drives it by
  keyboard; Scenarios tagged `@AC-8.4` and `@AC-8.5`.*

## Wave 3 — compile to spec
- **T4a** The model carries what generation needs: `Story.summary`, `Requirement.title`
  (an NFR's name); the dog-food model takes its stories' summaries, NFR titles, and
  statements verbatim from requirements.md; the error types become entities. *Gate:
  pytest — the dog-food model loads and its criteria equal requirements.md's.*
- **T4b** `generate_specs(model) -> SpecBundle`: the `functional-requirements` and
  `non-functional-requirements` blocks, and the `architecture` and `class-model` Mermaid
  blocks. *Gate: pytest — every story, criterion, and NFR appears in model order; in a
  feature the diagrams hold its own elements plus the touched base ones (marked); the class
  diagram names every entity in scope and no field.*
- **T4c** `write_specs` / `drift`, the skeleton for a missing file, `GenerateError`,
  `vocabulary_flags`, `foundry studio <feature> --generate`, the `regenerate` punch item,
  and the gate check. *Gate: pytest — hand-written lines survive a regeneration
  byte-for-byte; a seeded model change makes the punch list list the block and `foundry
  gate` fail; a file without markers is refused with nothing written.*
- **T4d** Dog-food: put the markers into this spec's requirements.md and design.md,
  generate, and pass the gate. *Gate: `foundry gate`; a fresh-context spec-review of the
  regenerated spec returns `SPEC_REVIEW: CLEAN`.*

## Wave 3b — one navigation tree; browser checks in CI
- **T4e** `tree.py` replaces `toc.py`: `decorations`, `TreeItem`, `explorer_tree`, and
  `changes_tree`, served in the state; the page renders the side bar from them and reads its
  decorations from the server; `toc` and `Section` retire. *Gate: pytest — the system tree
  holds every story, requirement, component, entity, field, and decision id; the focus tree
  holds only focus-tier components and entities and the feature's own decisions; a
  decoration follows its element's focus tier.*
- **T4f** Browser checks: Playwright drives the page in `tests/test_studio_browser.py` for
  the UI criteria (AC-1.3–1.5, 3.1, 6.10, 7.4, 8.1–8.3, 8.6, 8.7, 9.5), each with a tagged
  Scenario; CI installs Chromium. *Gate: the tests pass in CI, and a seeded UI defect makes
  one fail.*

## Wave 4 — close
- **T5** Knowledge: move the design.md §Vocabulary and provenance rows into
  `knowledge/glossary.md`, update its **Gate suite** row (it now runs the generated-block
  check), and redefine **Open decision**; set the board row. Retire the prototype surfaces listed in design.md
  §Reuse and retirement. Dog-food: review this tool's own design in the tool and generate
  its next spec. *Gate: `foundry gate`.*
- **T6** Fresh-context `code-review`; apply findings. *Gate: `CODE_REVIEW: PASS`.*
