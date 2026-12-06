> **Status:** In progress (2026-12-04) — tracked on the [board](../../ROADMAP.md).

# spec-studio — tasks

Waves run in order; the tasks within a wave are independent, and each wave builds on the
last. T4f's Playwright check, written in Wave 12, became the browser half of the gates of
T3c, T3d, T3f, T3h, and T3k, which shipped earlier with manual browser runs. Each code
task is TDD (its test lands red first); T0, T3a, and T5 author content, and T6 reviews.
Every task names its gate. New code lives in `src/foundry/studio/`; it reuses the
prototype's server pattern, and T5 retires the rest. "design.md Public surface" below
means its structs, Interfaces, and Wire formats.

## Wave 0 — settle the source + a sample
- **T0** Record the source, renderer, anchoring, and name decisions (design.md Decisions).
  Author the dog-food model `roadmap/specs/spec-studio/design-model.toml` — this tool's
  own design. *Gate: decisions recorded; T1's test loads the sample.*

## Wave 1 — the model
- **T1** `studio/model.py` (structs + `ModelError`) and `studio/load.py` (`load_model`,
  `anchor_ids`). Each rule in design.md Public surface gets a seeded defect that must
  raise `ModelError`: unknown key, missing required key, empty or whitespace name,
  duplicate name in scope, element-id collision, dangling reference, bad enum,
  story/category wrong for the kind, a story id off `US-<n>`, a non-EARS or `SHALL be able
  to` functional statement, and a `feature` that differs from the directory name. *Gate:
  pytest — loads the sample; every seeded defect fails. (T4d later replaced T1's drift
  test with the generated-block check.)*

## Wave 2 — the two views
- **T2** `studio/render.py`: `to_dot` for both views — architecture (components +
  interactions + decisions) and data-model (entities + **field names** + relationships) —
  `run_dot` (system `dot` ≥ 2.42, `RendererError` when missing or failing), and `layout`;
  the page draws each view and lets the engineer drag design cards, pan, and zoom
  (AC-1.3). CI installs graphviz. *Gate: pytest — each view's clickable ids are placed in
  its layout; a seeded missing row fails; design cards never overlap; layout latency on
  the sample recorded (< 1 s).*

## Wave 3 — the review UI + comments
- **T3** `foundry studio <feature>`: serve the UI — a collapsible navigation pane (now the
  Explorer), center canvas (both views), a collapsible comments pane (now the side bar's
  Comments view; resolve/reopen; orphaned comments flagged). Click an element →
  `post_comment`; comments persist to `design-comments.json`. *Gate: `foundry gate`;
  `tests/test_studio_server.py` posts and resolves a comment over real HTTP; selecting in
  the page is T4f's.*

## Wave 4 — the system model (US-6)
- **T3a** Seed the system model `knowledge/architecture/design-model.toml`: foundry's own
  architecture and data model, drafted from the code. *Gate: it loads; `foundry gate`.*

## Wave 5 — feature deltas (US-6)
- **T3b** `base` + `[[touch]]` + requirement `touches` in the loader, `focus_set`, and the
  merge; one seeded defect per rule (dangling touch, redefinition, touches outside the
  focus set). Make spec-studio's own model the first delta on the system model. *Gate:
  pytest — every seeded defect fails; the dog-food delta loads.*

## Wave 6 — focus and decisions on the canvas (US-6)
- **T3c** `layout(..., scope=)` and a Focus / System scope toggle on the canvas: design
  cards badged Added / Modified / Uses / Impact, one hop of faded context, the rest
  hidden. *Gate: pytest on the focus layout (`test_studio_render.py`); the Playwright
  check (T4f) toggles both scopes.*
- **T3d** Decisions span elements: `affects` takes element ids in either view (migrate the
  dog-food model's bare names); a decision row on every affected design card, copies
  selected together. *Gate: pytest — a dangling or out-of-focus `affects` id fails; the
  layout puts the row on each design card; the Playwright check (T4f) selects one copy and
  sees all highlighted.*

## Wave 7 — the punch list (US-7)
- **T3e** `punch_list` with `path:line` locations, and `foundry studio <feature> --check`
  (`--json`, exit 1 while items remain); tag `features/studio.feature` Scenarios with the
  criteria they check. *Gate: pytest — each item kind appears in order and disappears when
  resolved; an untagged criterion is listed with its requirements.md line; `--check` exits
  1, then 0 once the list is empty.*

## Wave 8 — Problems, names, and decisions you can settle (US-7)
- **T3f** The punch list in the **Problems** panel (grouped, counts, rows link to the
  canvas, `N` / `Shift+N`) and the status bar's count. *Gate: the Playwright check (T4f)
  steps to the next item with `N`.*
- **T3j** *(from review c7, c9)* The name check (AC-7.7, `names.py`, a `rename` punch
  item) and decisions you can settle (AC-7.8–7.10: `DecisionOption`, the Inspector's
  options with **Choose**, `POST /api/decisions/<id>/choose`, `decision.chosen` wakes the
  agent). *Gate: pytest — an abbreviation is flagged and a glossary word is not;
  `recommended`/`chosen` must name an option; choosing posts in the thread and logs both
  events in one write.*

## Wave 9 — the event log (US-9)
- **T3g** `EventLog` + actors on the review loop + `model.reloaded` / `problems.changed` /
  `selected`; `--wait`, `--reply`, `/api/events`, presence on `/api/version`;
  `.foundry/studio/` gitignored. *Gate: pytest — each action appends with its actor;
  `--wait` returns on an engineer comment; presence follows the heartbeat's age.*

## Wave 10 — the loop on the page, and the workbench (US-8, US-9)
- **T3h** The status bar's listening indicator, the thread's awaiting-an-answer mark, and
  an Activity panel over the log; the session agent listens with `--wait`. *Gate: the
  Playwright check (T4f) sees a thread marked until the agent replies through the review
  API.*
- **T3k** The workbench: an activity bar; a side bar (Explorer with A/M/U/I decorations,
  Changes, Comments); tabs with breadcrumbs; the Inspector; a bottom panel (Problems,
  Impact; T3h adds Activity); a status bar; the command palette (Cmd+K); go to definition
  (F12) with the model source. *Gate: the Playwright check (T4f) covers the regions, the
  palette, the Inspector, the editor link, and folding the side bar; pytest covers go to
  definition (`test_studio_locate.py`).*

Moved out: T3i, `foundry studio <feature> --agent` (answer each new comment through a
harness with no session open; decision `headless-agent`), is the `studio-agent` roadmap
card.

## Wave 11 — what generation needs; one navigation tree
- **T4a** The model carries what generation needs: `Story.summary`, `Requirement.title`
  (an NFR's name); the dog-food model takes its stories' summaries, NFR titles, and
  statements verbatim from requirements.md; the error types become entities. *Gate:
  pytest — the dog-food model loads, and generating it reproduces requirements.md's
  criteria word for word.*
- **T4e** `tree.py` replaces `toc.py`: `decorations`, `TreeItem`, `explorer_tree`, and
  `changes_tree`, served in the state; the page renders the side bar from them and reads
  its decorations from the server; `toc` and `Section` retire. *Gate: pytest — the system
  tree holds every story, requirement, component, entity, field, and decision id; the
  focus tree holds only focus-tier components and entities and the feature's own
  decisions; a decoration follows its element's focus tier.*

## Wave 12 — the blocks; browser checks
- **T4b** `generate_specs(model) -> SpecBundle`: the `functional-requirements` and
  `non-functional-requirements` blocks, and the `architecture` and `class-model` Mermaid
  blocks. *Gate: pytest — every story, criterion, and NFR appears in model order; in a
  feature the diagrams hold its own elements plus the touched base ones (marked); the
  class diagram names every entity in scope and no field.*
- **T4f** Browser checks: Playwright drives the page in `tests/test_studio_browser.py` for
  the browser-only criteria (AC-1.3–1.5, 1.7, 1.8, 2.1, 3.1, 3.3, 6.4, 6.10, 7.4, 7.11,
  8.1–8.3, 8.6, 8.7, 9.5), each with a tagged Scenario; CI installs Chromium. *Gate: the
  tests pass in CI, and a seeded UI defect makes one fail. Recorded 2026-12-05: `decoOf`
  returning nothing failed the decorations test; marking only the clicked copy failed the
  decision copies test.*

## Wave 13 — write, drift, and the gate
- **T4c** `write_specs` / `drift`, the skeleton for a missing file, `GenerateError`,
  `vocabulary_flags`, the prose lint of generated text, `foundry studio <feature>
  --generate`, the `regenerate` punch item, and the gate check. *Gate: pytest —
  hand-written lines survive a regeneration byte for byte; a seeded model change makes the
  punch list list the block and `foundry gate` fail; a file without markers is refused
  with nothing written; banned filler in a statement is reported.*

## Wave 14 — dog-food
- **T4d** Put the markers into this spec's requirements.md and design.md, generate, and
  pass the gate. *Gate: `foundry gate`; a fresh-context spec-review of the regenerated
  spec returns `SPEC_REVIEW: CLEAN`.*

## Wave 15 — knowledge
- **T5** Move the design.md Vocabulary and provenance rows into `knowledge/glossary.md`;
  update its **Gate suite** row (it now runs the generated-block check), redefine **Open
  decision**, qualify **Card** as the roadmap card, narrow the "agent" debt entries, and
  broaden **Seeded defect** to a test's deliberate fault; delete `roadmap/decisions/`
  (design.md Decisions records the outcomes of its two open decisions); retire the
  prototype surfaces listed in design.md Reuse and retirement; set the roadmap row. *Gate:
  `foundry gate`; `grep -r foundry.decision src tests` finds nothing; each vocabulary
  row's term has a glossary row.*

## Wave 16 — the fold (US-10)
- **T7** `Fold`, `fold_log`, `system_model`, and `checksum`; `load_model` takes its base
  from `system_model`; `foundry studio <feature> --fold`; the served version covers the
  fold log and the folded models; the status bar shows a folded feature's date. *Gate:
  pytest — after feature A folds, feature B can touch A's component and redefining it
  fails; A still loads, its focus set still marks its elements `new`, and its generated
  blocks do not drift; a changed element in A fails the load, naming A and its date, while
  a prose edit does not; folding twice, without a base, or with a broken model changes
  nothing; Playwright shows the fold date.*
- **T9** Checks for the criteria the final spec review found unwritten: Playwright for the
  Changes view (AC-8.8) and the Activity panel (AC-9.8); pytest for `--schema` (AC-4.7),
  `dot`'s install command (AC-1.10), and `--wait` returning on a comment (AC-9.7); each
  with a tagged Scenario. *Gate: each test fails when its behavior is removed.*

## Wave 17 — dog-food the fold
- **T8** Fold spec-studio in its own merging PR: `foundry studio spec-studio --fold`.
  *Gate: `foundry gate`; spec-studio's generated blocks are unchanged; the system model
  now holds spec-studio's components.*

## Wave 18 — review
- **T6** A fresh-context `code-review`; apply its findings. *Gate: `CODE_REVIEW: PASS`.*
