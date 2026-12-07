> **Status:** Done (2026-12-06) — built, `CODE_REVIEW: PASS`, folded into the system model; merged via #102; tracked on the [board](../../ROADMAP.md).

# spec-studio — design

A design-review tool built on one **design model** — the single source for everything the
UI shows and everything it emits. It renders two views laid out by Graphviz (architecture;
data model with field names), carries the functional and non-functional requirements and
the decisions, collects anchored comments, and generates the model-owned blocks of the
foundry spec. The tool reads the model and never writes it; the model, the comments, the
spec, and the fold log live in version-controlled files; the tool flags coined terms.

## Decisions

| Question | Decision | Why |
|---|---|---|
| Roadmap card name | **spec-studio** (was `decision-ui`); CLI `foundry studio` | names the output — a spec an agent builds from |
| Model source | `roadmap/specs/<feature>/design-model.toml`, read with stdlib `tomllib` | human- and agent-authorable, diffable, multi-line strings; zero dependencies; the tool never writes it |
| Graphviz delivery | system `dot` (≥ 2.42) **lays out** each view (`dot -Tjson0`); the page draws it | fully local (NFR-1); drawing in the browser lets the engineer drag design cards, pan, and zoom (AC-1.3) — a Graphviz SVG cannot re-route edges when a node moves; one `apt-get install graphviz` in CI |
| Browser checks (2026-12-05) | Playwright (Python, a dev dependency) drives the page headless in `tests/test_studio_browser.py`; CI installs Chromium; locally the tests skip when no browser is installed (decision `browser-checks`) | the engineer's choice; NFR-1's stdlib rule covers the tool at run time, not its tests |
| Comment anchoring | click a drawn element; its `data-anchor` **is** the element id | design cards, the rows inside them, and edges each carry their element id, so a click posts a resolvable target; requirements and stories anchor from the Spec tab and the Explorer |
| ADR persistence | out of scope; `Decision.adr_ref` is an authored pointer | the prototype's `persist_adr` also needs a rationale; the studio `Decision` carries the question, options, and choice (AC-7.8), not the rationale |
| Validation | the dataclasses are the one schema: fields carry their TOML key, owner, and name rules; `schema.py` loads from them and emits JSON Schema | foundry-v2 NF-2 keeps runtime deps stdlib-only, so Pydantic is out; this keeps its two wins (declarative fields, an editor schema) — cross-struct rules are custom either way |
| Graph shape | each view is a directed graph; ownership (`has-one`/`has-many`) may not loop except a type containing itself; every other edge may (the gate and the generator use each other: the gate's drift check calls the generator, which calls the gate's prose linter; their modules do not cycle) | data models carry back-references (Component ↔ Interaction) and recursion (TreeItem); a cycle collapses into one wave of `build_order` |
| Feature focus | a feature model is a **delta** on the system model (its snapshot `knowledge/architecture/design-model.toml`, which `base` names, plus the fold log), naming the existing elements it modifies, uses, or removes by element id (`[[touch]]`); a dangling id fails the load | element ids are already unique and stable across canvas, comments, and graph, so the link is deterministic; the system model's snapshot lives under `knowledge/architecture/`, and each feature is folded into the system model by its merging PR (see §Folding) |
| Open questions settled (2026-12-04) | a component touch may add outgoing interactions (`[[touch.interaction]]`; the note-only default could not connect new parts to existing callers), other edits are a note; a merged feature is folded (see §Folding); renames fail loudly; only `@AC` Scenario tags count as checks; the punch list ignores source paths; Done is not gated on it yet; dragged positions stay per browser | the engineer's call: build with the recommended defaults, revisit any by commenting |
| Generate direction (2026-12-05) | **regenerate in place**: `write_specs` rewrites only the blocks it marks as generated (`<!-- generated:<name> -->` … `<!-- /generated:<name> -->`); hand-written sections between them are kept; `foundry studio <feature> --check` and the gate fail when a generated block no longer matches the model | the engineer's choice (review c5): the model stays the single source (NFR-2), and kept hand-written sections mean the model need not carry everything |
| What the model generates (2026-12-05) | **hand-written sections**: the model generates the requirements (functional by story, non-functional) and both diagrams (components, classes); the vocabulary, the Public surface, invariants, metrics, and tasks stay hand-written sections `write_specs` keeps | the engineer approved the recommendation (`spec-feasibility`): rationale and other prose fit TOML poorly; a section moves into the model once its hand-written text starts repeating the model. No tool checks a hand-written section against the model; the spec review does |
| Folding (2026-12-06) | **a fold log**: a merged feature is recorded, never copied; the system model is the snapshot plus every fold, in order. The rules are in §Folding | the engineer's choice (decision `fold-at-merge`): copying a merged feature's elements made it redefine its own base, so the gate went red on a correct merge. Event sourcing (state is a fold over immutable events), migration history tables (Flyway, Liquibase: applied once, checksummed), and Git (a commit records its parent's hash) keep history and derive the current state |
| Prototype decisions (2026-12-05) | the prototype's open `two-way-sync` is answered **read-only** (the tool never writes the model); its open `vocab-linter` is answered **a soft flag** (`vocabulary_flags`) plus the name check. T5 then deleted `roadmap/decisions/` | this row records both outcomes, so T5 deleted the files |
| Unattended answers (2026-12-05) | **a follow-up roadmap card** (`studio-agent`); a listening session answers until then | the engineer approved the recommendation (`headless-agent`): answering with no session open needs its own spec for cost per comment and whether that agent may edit the model |

## Vocabulary and provenance

spec-studio's canonical names and their prior art live in `knowledge/glossary.md`, in the
spec-studio rows T5 moved there.

`Comment` (a `target` plus a `body`) follows the W3C Web Annotation Data Model. Three
senses of "context" stay distinct: a **bounded context** (`context` on a component or
entity), the `context` **focus tier**, and a decision's `context` (why it needs deciding
now). The Focus and System **scopes** apply to both views. "Merge" means only a git merge:
the system model with a feature's authored elements laid over it is the **overlaid model**
(Kustomize's base and overlay), and a fold is never called a merge.

## Bounded contexts

| Context | Owns | Boundary |
|---|---|---|
| Design model | stories, requirements, components, entities, decisions, and the fold log — the single source | the model is authored; `--fold` appends to the fold log or re-records its last entry; the tool reads both |
| Review | anchored comments and their resolve state, the event log and the agent's heartbeat, the punch list | reads the model; writes `design-comments.json` (under a cross-process lock), `events.jsonl`, and the heartbeat |
| Rendering | the two Graphviz views + the UI (Explorer, canvas, Inspector, Comments view) | views derive from the model; the Explorer's checks also read the Scenarios; the UI overlays comment badges by element id; it writes only browser storage |
| Analysis | the view graphs and what they answer: ownership cycles, a feature's focus and impact paths, build order | derived from the model on every load, never stored; read by validation, focus, the punch list, and the layout |
| Emit | the generated blocks of `requirements.md` and `design.md`, and the skeleton of a missing spec file | derived from the model on every call; linted with the gate's prose linter |

## Public surface

Structs first — the design model is the spine: views and the spec bundle derive from it,
and comments anchor to its elements. All structs are frozen dataclasses, and the authored
ones are the schema: each field declares its TOML key, whether the parent table supplies
it, and whether it is a **name** (story/requirement/decision id, component, entity, field,
relationship label, decision option, touch id: non-empty, no whitespace). In the authored
structs, enums are `Literal` types; the derived structs carry plain strings whose values
are listed here.

- **`DesignModel`** — `feature` (equals the name of the directory holding the file; the
  snapshot's is `architecture`), `title`, `summary`, `stories` (list of `Story`),
  `requirements` (list of `Requirement`), `components` (list of `Component`), `entities`
  (list of `Entity`), `decisions` (list of `Decision`), `base` (optional path, relative to
  this file, to the snapshot the system model derives from), `touches` (list of `Touch`),
  `system` (derived, never authored: the system model as `system_model` derives it, for a
  delta; else absent).
- **`Fold`** — one entry of the fold log `knowledge/architecture/folds.toml`: `feature` (a
  `roadmap/specs/` directory name, unique in the log), `folded_on` (the UTC day of the
  fold), `checksum` (the checksum of the feature's structure), `parent` (the checksum of
  the system model's structure before the fold). See §Folding for the rules and Wire
  formats for the bytes.
- **`Touch`** — an existing system element this feature changes or relies on: `id` (the
  element id of a component, an entity, or a field; unique among the touches; resolves in
  the system model — an interaction or a relationship changes through its owner), `change`
  (`modify` | `use` | `remove`; `remove` is in §Folding), `note` (optional),
  `interactions` (new outgoing edges from a touched component; the overlaid model carries
  them).
- **`Story`** — `id` (`US-<n>`, unique), `title`, `summary` (optional: the story's why,
  generated under its heading).
- **`Requirement`** — `id` (unique; a functional one is `AC-<n>.<m>`, the only form a
  Scenario tag can check), `kind` (`functional` | `non-functional`), `statement`, `story`
  (functional: required, resolves to a `Story`; NFR: absent), `category` (NFR: required,
  one of `performance` | `security` | `reliability` | `operability` | `maintainability` |
  `cost` | `usability`; functional: absent), `title` (NFR: its short name, set in bold
  when generated; optional). A functional `statement` is EARS: it opens with `WHEN`,
  `WHILE`, `IF`, `WHERE`, or `THE`, contains `SHALL`, and never `SHALL be able to` (a user
  capability, not a system response). `touches` (optional list of element ids) traces the
  requirement to the elements it changes; each must be in the feature's focus set.
- **`Component`** — an architecture node. `name` (unique), `kind` (`service` | `module` |
  `store` | `external`), `summary`, `interactions` (list of `Interaction`), `context`
  (optional bounded-context name; groups the node in its view).
- **`Interaction`** — `from_component` (the owning component's name — for a touch's
  interaction, the component the touch names), `to_component` (resolves to a `Component`),
  `label`. The `(from_component, to_component)` pair is unique.
- **`Entity`** — a data-model node. `name` (unique), `summary`, `fields` (list of
  `Field`), `relationships` (list of `Relationship`), `context` (optional bounded-context
  name).
- **`Field`** — `name` (unique within its entity), `type` (free text, e.g. `list[Story]`),
  `optional` (bool, default false).
- **`Relationship`** — `from_entity` (the owning entity), `to_entity` (resolves to an
  `Entity`), `kind` (`has-one` | `has-many` | `references` | `depends-on`), `label`
  (unique within its entity).
- **`Decision`** — a design decision on the canvas. `id` (unique), `title`, `status`
  (`open` | `accepted` | `superseded`), `affects` (element ids in either view —
  components, entities, fields; each resolves), `adr_ref` (path of an ADR, optional;
  authored). An open decision may carry what the engineer needs to settle it (AC-7.8):
  `question`, `context`, `options` (list of `DecisionOption`: `name`, `summary`,
  `tradeoffs`), and `recommended` (the agent's pick); `chosen` records the engineer's.
  `recommended` and `chosen` each name one of its options; an open decision may omit them,
  and the Inspector then says so. It shows on every design card it affects; the copies are
  one element, so selecting any selects all.
- **`TargetRef`** — what a comment anchors to. `kind` (`story` | `requirement` |
  `component` | `interaction` | `entity` | `field` | `relationship` | `decision`), `ref`.
  `str(target)` is `<kind>:<ref>` — the element id below; `TargetRef.parse(id)` splits on
  the first `:`.
- **`Comment`** — the root of a thread. `id` (`c<n>`, sequential), `target` (`TargetRef`),
  `body`, `status` (`open` | `resolved`), `thread` (list of `Reply`), `created_at`
  (ISO-8601 UTC), `author` (`engineer` | `agent`: who opened the thread, W3C Web
  Annotation's `creator`; `engineer` when a file predates it).
- **`Reply`** — `author` (`engineer` | `agent`), `body`, `created_at`.
- **`TreeItem`** — one row of a side-bar tree: `id` (an element id, or `group:<path>` for
  a folder), `label`, `kind` (the icon: `story` | `requirement` | `component` | `entity` |
  `field` | `decision` | `group` | `context`), `description` (secondary text: a story's
  title, a field's type, a touch's note, e.g.; optional), `decoration` (`A` | `M` | `U` |
  `D` | `I`; feature models only), `checked` (requirements: whether a Scenario checks it),
  `children` (list of `TreeItem`). Derived, never stored.
- **`Graph`** — one view's topology: `kind` (`architecture` | `data-model`), `nodes` (list
  of `Node`), `edges` (list of `Edge`). Derived; never authored.
- **`Node`** — `id` (the element id), `label`, `kind` (a component kind, or `entity`),
  `context`.
- **`Edge`** — `id` (the element id), `source`, `target` (node ids; the source depends on
  the target), `label`, `kind` (`interaction` | `has-one` | `has-many` | `references` |
  `depends-on`), `source_row` (the field the edge leaves from, if its label names one). A
  layout edge names the same ends `from`, `to`, and `from_row`.
- **`VocabularyFlag`** — `term`, `where` (the element id whose text uses it). NFR-5.
- **`SpecBundle`** — `feature`, `blocks` (list of `GeneratedBlock`). Derived from the
  `DesignModel` on every call; never stored.
- **`GeneratedBlock`** — `file` (`requirements.md` | `design.md`), `name`
  (unique per file: `functional-requirements`, `non-functional-requirements`,
  `architecture`, `class-model`), `body` (the markdown between the markers, ending in a
  newline).
- **`StudioEvent`** — one line of `.foundry/studio/<feature>/events.jsonl`, append-only
  and gitignored like the run ledger: `occurred_at` (when the action happened, ISO-8601
  UTC), `feature`, `event` (`comment.posted` | `comment.replied` | `comment.resolved` |
  `comment.reopened` | `decision.chosen` | `model.reloaded` | `problems.changed` |
  `selected`), `actor` (`engineer` | `agent` | `studio`); optional: `target` (an element
  id), `comment` (its id), `detail` (the body, the error, the counts).
  `design-comments.json` stays the versioned record; the log is what happened.
- **`PunchItem`** — one thing left: `kind` (`decide` | `resolve` | `rename` | `regenerate`
  | `check`), `target` (an element id, or `view:requirements` — the Spec tab — for a
  `regenerate` item), `reason` (one line), `location` (absent when no source line is
  found; else `path:line` of its source: the decision or the name in `design-model.toml`,
  the comment in `design-comments.json`, the block's marker in its spec file — the bare
  path when the marker is missing — or the criterion in `requirements.md`, falling back to
  its line in `design-model.toml`). Derived, never authored.
- **`ModelError`** — a `design-model.toml` violation, naming the file and the element.
  **`RendererError`** — `dot` missing or too old (naming the install command), or failing
  (with dot's error). **`CommentError`** — a rejected review action: unknown target or
  comment, empty body, bad author. **`GenerateError`** — a spec file lacks a block's
  markers; names the file and the block, and nothing is written.

**Element ids** — one per model element; ids are unique across the model (`load_model`
rejects a collision). The drawn element's id, the `TargetRef` string, and the Explorer
entry's id are the same string:

| Element | Id | Clickable in |
|---|---|---|
| story | `story:US-1` | Explorer + Spec tab |
| requirement | `requirement:AC-1.1` | Explorer + Spec tab |
| component | `component:<name>` | architecture + Explorer |
| interaction | `interaction:<from>-><to>` | architecture |
| decision | `decision:<id>` | architecture (a row on each component's design card it affects, else a design card of its own) + Explorer + Spec tab; also a row on each entity's design card it affects |
| entity | `entity:<name>` | data-model + Explorer |
| field | `field:<entity>.<name>` | data-model + Explorer |
| relationship | `relationship:<entity>.<label>` | data-model |

**Interfaces**

- **`load_model(path, system=None) -> DesignModel`** — parse and validate one
  `design-model.toml`; a `feature` that differs from the file's directory name is a
  `ModelError`. With a `base` it loads against the system model (§Folding, Loading a
  feature) and returns the overlaid model: the system model plus everything the feature
  authored, with each element it removes kept until its fold; `system` (internal) supplies
  that system model. The fold log is `folds.toml` beside the snapshot `base` names; the
  specs directory is the parent of the feature's own directory.
- **`parse_model(path) -> DesignModel`** — a model's tables, schema-checked only: not
  overlaid, no cross-struct checks. `load_model` and `system_model` both start from it.
- **`overlay(system, feature) -> DesignModel`** — the overlaid model: the system model
  with the feature's elements and touch interactions laid over it. `load_model` checks the
  result; `system_model` trusts a checksum-matched fold's.
- **`fold_log(snapshot) -> list[Fold]`** — the folds beside a snapshot, in order; a
  malformed entry, a duplicate feature, an unknown key, or a `feature` that is not a plain
  directory name (no `/`, not `.` or `..`) is a `ModelError` naming `folds.toml`.
- **`system_model(snapshot, specs_dir, before=None) -> DesignModel`** — the system model
  before the feature named `before` (§Folding, Deriving).
- **`fold_step(overlaid) -> DesignModel`** — one fold's step (§Folding, The fold step).
- **`structure(model) -> dict`**, **`checksum(structure) -> str`** — the feature form for
  a parsed model with a `base`, the system form for one without (Wire formats);
  `load_model`, `fold`, and `system_model` all pass the parsed, unmerged feature.
- **`fold(repo_root, feature) -> Fold`** — records or refolds a fold (§Folding,
  Recording). These live in `src/foundry/studio/fold.py`; `load_model` calls
  `system_model`, which starts from `parse_model`, so the two never recurse. Beside them:
  `fold_inputs(model_path)` — the snapshot, the folded models before the feature, and its
  own fold, read from `base` and the log alone so the server stamps them on every poll;
  `check_fold(entry, feature, system, snapshot, first)` — one message per checksum
  mismatch; `write_fold_log(snapshot, entries)` (Wire formats); `canonical(structure)`.
- **`focus_set(model) -> dict[str, str]`** — element id → `new` | `modify` | `use` |
  `remove`: every element the feature defines (and its fields, rows, edges) is `new`; each
  touch keeps its `change` (`modify`, `use`, or `remove`). Empty for a model without a
  `base`.
- **`anchor_ids(model) -> set[str]`** — every element id; the comment-anchor universe.
- **`to_dot(model, kind) -> str`** — the layout graph for one view: a fixed-size box per
  design card (sized from its text by `GEOMETRY`), a labelled edge per interaction or
  relationship, and one cluster per bounded context. A design card lists the decisions
  that affect it as rows (a decision affecting several elements appears on each); an
  entity's design card lists its fields first.
- **`to_graph(model, kind, kinds=None) -> Graph`** — the view's graph; `kinds` keeps only
  those edge kinds. **`strongly_connected(graph) -> list[list[str]]`** — every strongly
  connected group, single nodes included (Tarjan); the caller reads a group of more than
  one node as a cycle. **`build_order(graph) -> list[list[str]]`** — waves, a target
  before its source, a cycle whole in one wave (stdlib `graphlib`).
- **`json_schema() -> dict`** — the JSON Schema of `design-model.toml`, generated from the
  dataclasses; `foundry studio --schema` prints it, and the committed
  `src/foundry/studio/design-model.schema.json` must match.
- **`run_dot(dot, fmt="json0") -> str`** — run the system `dot`; raise `RendererError`
  when it is missing, older than 2.42, or fails.
- **`layout(model, kind) -> dict`** — `{kind, scope, geometry, nodes, edges, groups}`:
  each node a design card (`id`, center `x`/`y`, `w`/`h`, `title`, `subtitle`, `style`,
  `rows` (each `id`, `label`, `tooltip`, and a field's `detail` or a decision's `status`),
  `tooltip`, `context`, `tier`, `change` (when its focus tier is change or context: its
  focus-set entry, `new`, `modify`, `use`, or `remove`), `badge`; a decision's own design
  card adds `status`), each edge (`id`, `from`, `to`, `label`, `kind`, `from_row`), each
  group a context with its members. The page draws design cards, routes edges as curves
  between their sides (a relationship leaves its field's row), and lets the engineer drag
  them, pan, and zoom; dragged positions persist per browser until reset. `layout(model,
  kind, scope="focus")` lays out only a feature's focus tiers and hides the rest;
  `scope="system"` lays out everything and marks the focus tiers. Each design card carries
  its focus tier as `tier`: `change` (with `change` = `new` | `modify` | `remove`),
  `impact` (depends on a change, directly or transitively, but not past an element the
  feature declares `use` — re-check it), `context` (a change depends on it, or the feature
  declares `use`).
- **`focus_tiers(model, kind) -> dict[str, str]`** — node id → `change` | `impact` |
  `context`, computed from the focus set over the view's graph: impact walks edges
  backwards from the changes — new, modified, or removed elements — (stopping at a
  declared `use`, which is unchanged — interactions a `use` touch adds are the feature's
  additions, not a change to the component), context walks them forward one step.
- **`post_comment(feature_dir, model, target, body, actor="engineer", then=None) ->
  Comment`**, **`reply(feature_dir, id, author, body, then=None) -> Comment`** (`author`
  is its actor), **`resolve_comment(feature_dir, id, actor="engineer") -> Comment`**,
  **`reopen_comment(feature_dir, id, actor="engineer") -> Comment`** — the review loop
  over `<feature_dir>/design-comments.json`; `post_comment` checks the target against
  `anchor_ids(model)` and raises `CommentError` otherwise; only the engineer or the agent
  opens a thread, and any action with an unknown actor is rejected before anything is
  written. `then` (an event and its detail) is logged in the same write as the action's
  own event.
- **`decorations(model) -> dict[str, str]`** — element id → `A` (the feature adds it), `M`
  (modifies it), `U` (declares it uses it), `D` (removes it), or `I` (impact); empty
  without a base. Fields and relationships take `A` from an added owner. Design-card
  badges, the Explorer, and the Inspector all read this one map (AC-8.6); the Changes
  view's Added, Modified, Removed, and Impact groups do too, and its Uses group reads the
  focus set, so a declared use that a change impacts appears under both.
- **`explorer_tree(model, scope, evidence) -> list[TreeItem]`** — the Explorer:
  Requirements (stories with their criteria, then Non-functional), Architecture and Data
  model (each by bounded context; entities hold their fields), Decisions. `scope="focus"`
  keeps the focus-tier components and entities and the feature's own decisions; `evidence`
  (from `punch.evidence`) sets `checked`.
- **`changes_tree(model) -> list[TreeItem]`** — the Changes view: Added, Modified,
  Removed, Uses, and Impact (Impact with its dependency path); empty without a base. A
  touched field shows through its entity: the entity carries the letter, the field row
  none.
- **`EventLog(feature_dir)`** — `feature`, `directory` (`.foundry/studio/<feature>/`),
  `path` (`events.jsonl`), `heartbeat`; `append(event, actor, **fields)`,
  `append_all(events)` (several records in one write), `read(since=0) -> (events,
  next_offset)`, `size()`, `beat()` (the listener's heartbeat: touch
  `.foundry/studio/<feature>/agent.heartbeat`), `listening()` (a heartbeat under 60 s
  old), `presence()` (`{listening, last_seen}`). Every review action appends through it —
  `post_comment`, `reply`, `resolve_comment`, and `reopen_comment` take the `actor` — so
  the UI, the CLI, and a script all log alike.
- **Listening:** `foundry studio <feature> --wait [--since N] [--timeout S]` beats every
  15 s and returns when the engineer posts, replies to, or reopens a comment, or chooses a
  decision's option, after line `N` (a selection alone does not wake it, but rides along
  as context). It prints those events as JSON lines, then `next <offset>`, and exits 0; on
  `--timeout` it exits 124. `wait_for(feature_dir, since, timeout)` is the same in Python:
  the primitive any agent (a Claude Code session, a Codex run) loops on. `foundry studio
  <feature> --reply <comment> <text>` answers as the agent. `POST /api/events` takes the
  page's settled `selected` events; `GET /api/version` returns `{version, agent:
  {listening, last_seen}}`; `GET /api/events?since=N` returns `{events, next}`, at most
  the last 500 (400 when `since` is not a line offset). `POST /api/decisions/<id>/choose
  {"option": name}` (AC-7.9) posts "Chose <name>: <summary>" in the decision's open thread
  (a new one if none) and logs `decision.chosen` in the same write; the agent then records
  `chosen` and `status` in the model, so the tool still never writes it.
- **`punch_list(model, model_path, repo_root) -> list[PunchItem]`** — what is left, in
  order: open decisions (they unblock the design), open comments, names to spell out,
  out-of-date generated blocks, then acceptance criteria no Scenario checks, in
  `build_order` of the elements they touch. A criterion is checked when a
  `features/*.feature` Scenario carries its id as a tag (`@AC-7.1`); the checking
  Scenario's `path:line` is its evidence. A tag is a trace, not an execution: the tests a
  task's gate names prove the behavior; the repo runs no Gherkin. The Scenarios are read
  from every `*.feature` under `features/`. Scoped to the focus set for a feature delta.
  **`evidence(model, repo_root) -> dict[str, str]`** — criterion id → the checking
  Scenario's `path:line`.
- **`definitions(model, model_path, repo_root) -> dict[str, str]`** — element id → the
  `path:line` that defines it (the feature's file, the snapshot, or the folded feature's
  file that added it). **`impact_paths(model, kind) -> dict[str, list[str]]`** — impacted
  node id → its shortest dependency path to a change.
- **Name check** (`names.py`, AC-7.7): every name the feature defines (components,
  entities, fields, relationship labels, decision ids) is split into words; a word is
  flagged when it is a known abbreviation (`ts` → timestamp, `cfg` → config, `ctx` →
  context, …) or three letters or fewer with no vowel — unless the glossary defines it or
  it is on the allowlist of fluent terms (`id`, `url`, `api`, `cli`, … — `names.ALLOWED`);
  a final `y` counts as a vowel (`by`, `try`). Each flag is a `rename` punch item, after
  the comments and before the unchecked criteria, at the name's `path:line`, with a
  suggested spelling when the word is a known abbreviation.
- **CLI:** `foundry studio <feature> --check` prints the punch list grouped by kind, one
  `path:line  kind  target  reason` line per item, and exits 1 while it is not empty, 2
  when the model or the comments file does not load; `--json` prints `{feature, ready,
  items: [PunchItem…]}`.
- **`vocabulary_flags(model, terms) -> list[VocabularyFlag]`** — a backticked, word-like
  term (letters and spaces, not a path or a command) in a statement or summary that
  neither the glossary nor the model defines (a component, entity, or field name); `terms`
  from `names.glossary_terms`. Advisory: `--generate` prints them.
- **`generate_specs(model) -> SpecBundle`** — the blocks the model owns (US-4).
  `requirements.md`: `functional-requirements` (each story's heading, summary, and
  criteria) and `non-functional-requirements`. `design.md`: `architecture` (a Mermaid
  component diagram; in a feature, its own components plus the base ones it modifies
  (thick border), removes (red, dashed), or uses or reaches (dashed)) and `class-model`
  (every entity in the same scope and its relationships, no fields). Pure; prose wraps at
  90 columns.
- **`write_specs(bundle, spec_dir) -> list[Path]`** — rewrites each block between its
  markers and touches nothing else (AC-4.3). A missing file is created from a skeleton:
  the status header, the hand-written headings, and the blocks. An existing file without
  a block's markers raises `GenerateError` before anything is written. Returns the files
  it changed.
- **`drift(bundle, spec_dir) -> list[GeneratedBlock]`** — the blocks whose text on disk
  differs from the model's (AC-4.4). A feature with no markers in any spec file has never
  been generated and cannot drift.
- **Gate:** `foundry gate` runs `src/foundry/gate/generated.py` over every
  `roadmap/specs/*/design-model.toml` and fails on a drifted block, telling a missing
  block (add its markers) from a stale one, or on a model that does not load (so a
  criterion that is not EARS fails it too), printing the `ModelError` whole; and fails
  when the Done-card check finds an unfolded Done roadmap card (§Folding). The punch list
  lists a drifted block as `regenerate`.
- **HTTP:** requests: `POST /api/comments {target, body}`, `.../reply {body}`, `POST
  /api/events {event: "selected", target}`; responses: a comment carries `orphaned`,
  `/api/source` returns `{path, text}`, `GET /api/events?since=N` serves the log, and
  every error is `{error}` with 400, 403, 404, or 415. Routes: `GET /` (the page),
  `/api/version`, `/api/state`, `/api/source?path=`, `/api/events?since=`; `POST
  /api/events`, `/api/comments`, `/api/comments/<id>/{resolve,reopen,reply}`,
  `/api/decisions/<id>/choose` — JSON bodies only, on 127.0.0.1, with a localhost `Host`.
  `/api/state` carries `feature`, `version`, `title`, `summary`, `branch` (from `git`,
  when present), `repo_root` (for the editor link), `files` (`{model, base, folded}`: the
  model's path, the snapshot's, and each folded model's), `fold` (`{folded_on, checksum}`
  for a folded feature, else absent), `views_key` (changes when the overlaid model does),
  `has_focus`, the model (`stories`, `requirements`, `decisions`, `touches`), the `views`
  and `focus_views` layouts, the `explorer` and `changes` trees, `decorations`, `punch`,
  `evidence`, `definitions`, `impact_paths`, `comments`, `anchors`, and `error`. The
  editor link is VS Code's `vscode://file/<repo_root>/<path>:<line>`.
- **CLI:** `foundry studio <feature> [--port 8700]` serves the review UI; `foundry studio
  <feature> --generate` rewrites the generated blocks, then prints the files it changed,
  any vocabulary flags, and any banned filler in the generated text (exit 1 on banned
  filler; 2 when the model does not load or a file lacks a block's markers).

**Wire formats**

`roadmap/specs/<feature>/design-model.toml` — authored. Each table maps to one struct; an
unknown or missing required key is a `ModelError`. The parent table supplies
`from_component` / `from_entity`; they are never authored. A first line
`#:schema <path to design-model.schema.json>` gives editors validation and completion.

| Table | Struct | Required keys | Optional keys |
|---|---|---|---|
| top level | `DesignModel` | `feature`, `title`, `summary` | `base`; `story`, `requirement`, `component`, `entity`, `decision`, `touch` (arrays) |
| `[[touch]]` | `Touch` | `id`, `change` | `note`, `interaction` (array; component touches only) |
| `[[touch.interaction]]` | `Interaction` | `to` → `to_component`, `label` | — |
| `[[story]]` | `Story` | `id`, `title` | `summary` |
| `[[requirement]]` | `Requirement` | `id`, `kind`, `statement` | `story`, `category` (required by `kind`), `title`, `touches` |
| `[[component]]` | `Component` | `name`, `kind`, `summary` | `interaction` (array), `context` |
| `[[component.interaction]]` | `Interaction` | `to` → `to_component`, `label` | — |
| `[[entity]]` | `Entity` | `name`, `summary` | `fields` (inline tables), `relationship` (array), `context` |
| `fields` item | `Field` | `name`, `type` | `optional` (default false) |
| `[[entity.relationship]]` | `Relationship` | `to` → `to_entity`, `kind`, `label` | — |
| `[[decision]]` | `Decision` | `id`, `title`, `status` | `affects` (default empty), `adr_ref`, `question`, `context`, `recommended`, `chosen`, `option` (array of tables) |
| `[[decision.option]]` | `DecisionOption` | `name`, `summary` | `tradeoffs` |

```toml
#:schema ../../../src/foundry/studio/design-model.schema.json
feature = "spec-studio"
title = "spec-studio"
summary = "a design-review tool"

[[story]]
id = "US-1"
title = "See the design as two diagrams"

[[requirement]]
id = "AC-1.1"
kind = "functional"
story = "US-1"
statement = "THE tool SHALL render an architecture view derived from the design model."

[[component]]
name = "renderer"
kind = "module"
summary = "lays out each view"
[[component.interaction]]
to = "dot"
label = "dot -Tjson0"

[[component]]
name = "dot"
kind = "external"
summary = "Graphviz"

[[entity]]
name = "Entity"
summary = "a data-model node"
fields = [{ name = "name", type = "str" }]
[[entity.relationship]]
to = "Field"
kind = "has-many"
label = "fields"

[[entity]]
name = "Field"
summary = "one entity field"
fields = [
  { name = "name", type = "str" },
  { name = "optional", type = "bool" },
]

[[decision]]
id = "graphviz-delivery"
title = "System dot binary"
status = "accepted"
affects = ["component:renderer"]
```

`knowledge/architecture/folds.toml` — tool-written: a header comment, then one `[[fold]]`
table per folded feature in fold order, a blank line between tables, keys in the order
`feature`, `folded_on` (a TOML local date: the UTC day of the fold), `checksum`, and
`parent`, basic strings, and a trailing newline; `fold` rewrites it whole and keeps the
header. A structure is JSON with these keys, every list sorted (objects by their canonical
text). A feature's covers its own elements: `{components: [{name, kind, context,
interactions: [{to, label}]}], entities: [{name, context, fields: [name], relationships:
[{to, kind, label}]}], decisions: [{id, affects}], stories: [id], requirements: [id],
touches: [{id, change, interactions: [{to, label}]}]}`. The system model's is
`{components, entities, decisions}` in the same form, over all of it. Canonical JSON has
sorted keys, no whitespace, UTF-8, and unescaped non-ASCII, as RFC 8785 (JCS) has for the
strings, booleans, and nulls a structure holds; a checksum is `sha256:` plus the hex
SHA-256 of those bytes. Prose — summaries, statements, titles, notes, a field's type, a
decision's status — and the order of tables are outside it. Generated diagrams list
elements in model order, so reordering tables in the snapshot or a folded model drifts
later features' blocks until they regenerate. Story and requirement ids are in a feature's
structure so its Scenario tags stay valid: a folded feature gains no new criterion.

Generated blocks in `roadmap/specs/<feature>/*.md` — tool-written between hand-written
text: `<!-- generated:<name> · edit design-model.toml, not this block -->` on one line,
the body, then `<!-- /generated:<name> -->` on its own line. A marker never contains `--`
before its end, so CommonMark renderers keep it an HTML comment.

`roadmap/specs/<feature>/design-comments.json` — tool-written: `{"comments": [Comment,
…]}` sorted by id, 2-space indent, trailing newline, so diffs stay line-stable.

## Folding

How a merged feature becomes part of the system model (US-10; decision `fold-at-merge`).
These rules live here once; the Public surface, the Invariants, and the glossary point
here.

**Recording.** The merging PR's last commit runs `foundry studio <feature> --fold`. It
loads the feature with every check, appends a `Fold` to
`knowledge/architecture/folds.toml` (creating the file when absent), prints `folded
<feature> on <date>: <checksum>`, and exits 0; `fold()` raises `ModelError` with the
reason when it refuses. It exits 2, changing nothing, when the feature has no `base`, does
not load, or is folded but not the last fold.

**Refolding.** Folding the last fold's feature again re-records its entry: `fold` loads
that feature against the system model before it, checks every earlier fold, skips the
entry's own `checksum` and `parent`, recomputes both, and records the refold's day as
`folded_on`. The merging PR refolds after review findings, a rebase onto a newer fold, or
a structural edit. Only that PR refolds its entry; with no git in the loop nothing detects
a merge, so a merged fold refolded later is a known gap; so is a snapshot edit while the
log has one fold, which a refold of that fold absorbs.

**The fold step.** `fold_step(overlaid) -> DesignModel` turns one feature's overlaid model
into the next system model. It keeps the overlaid model's components, entities, and
decisions (touch interactions already sit on the touched components), applies each
`remove` touch, and drops the feature's stories, requirements, and touches. A removed
component leaves with every interaction to or from it; a removed entity leaves with its
fields and every relationship to or from it; the removed element's id, and a removed
entity's field ids, leave every decision's `affects`; a decision left affecting nothing
becomes a design card of its own. The result keeps the snapshot's `feature`, `title`, and
`summary`; a system model has no stories or requirements, and a snapshot with any is a
`ModelError`.

**Deriving the system model.** `system_model(snapshot, specs_dir, before=None)` starts
from the snapshot and, for each fold in order until `before`, parses that feature's tables
without the cross-struct checks, compares the fold's `parent` with the structure of the
system so far and its `checksum` with the feature's structure, then applies `fold_step` to
their overlaid model. A fold is trusted by its checksums, as Flyway trusts an applied
migration's; the full checks run when the feature folds and whenever it is loaded itself.
A mismatch is a `ModelError` naming the feature and its fold date, or the snapshot when
the first fold's `parent` no longer matches. A fold whose feature directory is gone, or a
folded model with no `base` or whose `base` names another snapshot is a `ModelError`
naming the fold; so is a `before` the log does not list. When both checksums mismatch, one
`ModelError` reports both. Results are cached by the stamps of the snapshot, the fold log,
and the folded models, so the server and the gate derive each system model once.

**Loading a feature.** With a `base`, an in-flight feature loads against the system model
after every fold. A folded feature loads against the system model before its own fold and
checks its own fold, so a lone fold cannot change silently; its System scope shows the
system as of its fold. Passing `system` (the internal path `fold` uses) skips that
own-fold check. The overlaid model keeps everything the feature authored and the elements
it removes.

**Removing.** A `remove` touch names a component or an entity of the system model and
carries no interactions. It is a change: `focus_set` marks it `remove`, its focus tier is
`change`, its dependents are impact, and `decorations` gives it, its fields, and every
edge to or from it `D`; a decision row keeps its decision's own decoration. The canvas
draws it struck red; the Explorer and the Changes view's Removed group list it; the
generated diagrams mark it (`classDef removed`, `<<removed>>`, and, in the architecture
block only when the feature removes something, a legend line: "Red, dashed: existing ones
it removes"). A feature may not add an edge to an element it removes or touch a field of
an entity it removes. A rename is a feature that removes the old element and adds the new
one. `definitions` points to the latest fold that defines an id, else the snapshot; a
folded feature's `files` and `/api/source` cover the folds before it.

**Immutability and repair.** The snapshot's structure freezes once the log has a fold, so
the system changes only through a feature and its fold. `--fold` refolds only the last
fold, and only the last fold's git merge may be reverted, which removes its entry; to undo
an older fold, a new feature removes what it added. A folded feature's spec directory is
permanent. A change that alters existing checksums — a loader rule that rejects an
already-folded model, or a change to `structure`, the canonical JSON, or `fold_step` —
ships with a re-record script in the same PR: it recomputes the affected entries with
`structure` and `checksum`, the one way to re-record a fold that is not the last.

**The Done-card check.** `gate/folds.py` reads the board with `foundry.board.parse_board`
and fails when a Done roadmap card's Spec column names a spec directory whose design model
has a `base` and that feature is missing from the fold log beside that base (AC-10.11). A
roadmap card is Done when its Status cell starts with `Done` or `**Done**`. The check
covers rows with an Id, as `parse_board` reads them, and roadmap cards whose Spec names
such a directory.

**Out of scope.** Squashing folds into the snapshot waits until a feature's load passes 1
s (the fold metric). Changing an existing element's structure, such as a new field on an
entity the system has, is a remove in one feature and a re-add in a later one, until
entity touches can add fields and relationships; until then the re-added entity loses the
relationships other entities had to it, and decisions lose their `affects` on it. A
decision's `status` is prose, so a later decision supersedes a folded one by a status edit
in the feature that recorded it; nothing structural in a folded model changes.

## Invariants

- **Single source**: every `Graph`, its layout, and the `SpecBundle` derive from the
  `DesignModel`; the tool regenerates them and never writes `design-model.toml` (NFR-2).
- Every cross-reference resolves — `Interaction.to_component`, `Relationship.to_entity`,
  `Decision.affects`, `Decision.recommended` and `chosen`, `Requirement.story`,
  `Requirement.touches` — names are unique in their scope, and element ids are unique
  across the model; a violation is a `ModelError` naming the file and the element.
- Ownership edges (`has-one` / `has-many`) never form a cycle except a type containing
  itself; a loop is a `ModelError` naming it. Other edges may cycle.
- Each view's system-scope layout places, as a design card, row, or edge, every id of the
  kinds the element-id table marks clickable in that view — a model element the engineer
  cannot click is a bug. The Focus scope hides the rest on purpose (AC-6.3). The
  Explorer's system tree holds every story, requirement, component, entity, field, and
  decision id; the side bar never builds a tree of its own.
- `post_comment` rejects a target absent from `anchor_ids(model)`. A stored comment whose
  target stops resolving shows as **orphaned** — never dropped.
- A functional `Requirement` is EARS; the review surfaces functional and non-functional
  alike (US-5).
- **Folding** (US-10): the system model is derived from the snapshot and the fold log,
  never copied in by hand, and every fold's checksums hold (§Folding). Decision ids are
  unique across the system model, since a decision cannot be touched.
- **Feature deltas** (US-6): every `Touch.id` resolves in the system model and names a
  component, an entity, or a field; a feature never redefines an element the system model
  has (it touches it instead); a `remove` touch follows §Folding (Removing); a
  requirement's `touches` stay inside the focus set, and so do its decisions' `affects`.
  Each is a `ModelError` naming the id. The system model is itself a design model with no
  `base`.
- Every review action appends its event with its actor (Choose appends two in one write:
  the comment's, then `decision.chosen`); the log is append-only and never read back into
  the model or the comments (US-9).
- An agent is **listening** only while its heartbeat is under 60 s old; the UI says so. An
  open thread whose last word — its root's or its last reply's — is the engineer's is
  marked as awaiting an answer: "waiting for the agent" while one listens, "no agent
  listening" otherwise.
- The **punch list** is derived on every read (never stored, never authored); empty means
  ready (US-7).
- The data-model view shows **field names** (US-1); the architecture view shows
  interactions and decisions.
- Model, comments, generated specs, and the fold log are **version-controlled files**
  (NFR-3). The only other state is per browser (dragged positions, open folders, hidden
  panes, the open tab, the Comments filter, the scope, the side-bar view, the panel tab)
  or under the gitignored `.foundry/studio/<feature>/` (the event log, the agent's
  heartbeat, the comments lock), and none of it feeds the model.
- The served `version` changes whenever an input of `/api/state` changes — the model, its
  snapshot, the fold log and each folded model, the comments, the Scenarios, the spec
  files, the glossary (the branch is only a label) — so the page never shows a stale punch
  list. `/api/source` serves only the model, its snapshot, and the folded models.
- No comment write is lost: every read-modify-write of `design-comments.json` holds an
  advisory `flock` on `.foundry/studio/<feature>/comments.lock`, so the server and
  `foundry studio --reply`, separate processes, never overwrite each other.
- A missing or too-old `dot` raises `RendererError` naming the install command, and a
  failing one raises it with dot's error — never a blank view.
- `--generate` lints each story and requirement text it generates — before wrapping, so a
  phrase its own wrap would split is still caught — with the gate's prose linter, and
  reports each banned phrase with its element (AC-4.2); the loader keeps every criterion
  EARS, and the gate's generated-block check keeps the blocks current. Diagram labels sit
  in fenced blocks, which the prose linter skips.
- Generation rewrites only the text between a block's markers; every other line of a spec
  file is the author's and survives (AC-4.3). A generated block equals what
  `generate_specs` yields for the current model, or the punch list and the gate say it
  does not (AC-4.4).

## UI style

A **design IDE** for a Principal Engineer (requirements.md §Persona and journey). It
borrows the workbench the engineer already lives in, so nothing needs learning:

| Region | Holds | Keys |
|---|---|---|
| Activity bar + side bar | **Explorer** (the model as a tree, A / M / U / D / I decorations as in source control, ✓ / ○ per criterion), **Changes** (the delta: Added, Modified, Removed, Uses, Impact with its path), **Comments** | ⌘B hides it, ⌘⇧E |
| Editor tabs + breadcrumbs | **Architecture** and **Data model** canvases, the **Spec** tab, and the model **source** (line numbers, TOML highlighting, the selection's line marked; feature or system file) | F12 go to definition |
| Inspector | the selection: definition (`path:line`, open in the editor), the comment composer (AC-2.1), why it is impacted, what the feature changes, depends on / used by, fields, traces, decisions, comments | Enter to comment, ⌘⌥B |
| Bottom panel | **Problems** (the punch list and any model error, each with its `path:line` when it has one), **Impact** (every impacted element and its path), **Activity** (the event log; AC-9.8) | F8 / ⇧F8 or N / ⇧N, ⌘J |
| Status bar | branch, model health, problem counts, the Focus / System scope, zoom, selection, whether an agent is listening, a folded feature's fold date | |
| Command palette | every element and command by fuzzy name | ⌘K / ⌘P |

- Canvases: white design cards on a dot grid; drag them, drag or scroll to pan, pinch or
  ⌘-scroll to zoom, double-click a design card to fit it with its neighbors or a
  bounded-context group to fit the group; below 60% an overview shows names only and the
  border carries the focus tier. The Focus scope (default for a delta) keeps the feature's
  changes, their impact, and their context; the System scope dims the rest.
- Color: neutral chrome, one blue accent (selection, comments, the primary action), and
  source-control decoration colors for change — Added green, Modified amber, Removed red,
  Impact orange, Uses grey. Tokens on `:root` with a system-dark block and a `?theme=`
  override.
- Type: system sans 12 / 13 px for chrome, monospace for ids, paths, and source. Motion
  only on user action (120 ms), off under `prefers-reduced-motion`.

## Metrics

| Metric | Target | Measured by |
|---|---|---|
| Anchor coverage | 100% of each view's clickable ids placed in its layout | T2 test, per view |
| Layout latency | < 1 s per view for the dog-food model (NFR-4) | T2 tracer: time `layout` on the sample |
| Comment round-trip | post → persisted → the server's new state carries it, < 300 ms (NFR-4) | `test_a_comment_round_trips_in_under_300_ms` (the dog-food model) |
| Fold load time | loading a feature with 50 folds before it takes < 1 s; past that, squashing comes into scope | `test_a_feature_loads_quickly_after_many_folds` (synthetic folds) |
| Spec acceptance | the regenerated dog-food spec is current, lint-clean, and earns `SPEC_REVIEW: CLEAN` | `test_the_dog_food_spec_is_generated_from_the_model_and_current`, the gate, and a fresh-context spec-review |

## Architecture

The components this feature adds, and the existing ones it touches or reaches:

<!-- generated:architecture · edit design-model.toml, not this block -->
```mermaid
flowchart LR
  c_engineer(["engineer"])
  c_cli["cli"]
  c_harness(["harness"])
  c_git(["git"])
  c_foundry_studio("foundry-studio")
  c_renderer["renderer"]
  c_dot(["dot"])
  c_design_model_toml[("design-model.toml")]
  c_system_snapshot[("system-snapshot")]
  c_fold_log[("fold-log")]
  c_event_log[("event-log")]
  c_design_comments_json[("design-comments.json")]
  c_punch_list["punch-list"]
  c_spec_generator["spec-generator"]
  subgraph g_Repo_state["Repo state"]
    c_roadmap[("roadmap")]
    c_knowledge_base[("knowledge-base")]
    c_scenarios[("scenarios")]
  end
  subgraph g_Checks["Checks"]
    c_gate_suite["gate-suite"]
  end
  c_engineer -->|"foundry #lt;command#gt;"| c_cli
  c_engineer -->|"reviews + comments"| c_foundry_studio
  c_cli -->|"gate"| c_gate_suite
  c_cli -->|"studio"| c_foundry_studio
  c_cli -->|"studio --generate"| c_spec_generator
  c_cli -->|"studio --wait"| c_event_log
  c_cli -->|"studio --reply"| c_design_comments_json
  c_cli -->|"studio --check"| c_punch_list
  c_cli -->|"studio --fold"| c_fold_log
  c_gate_suite -->|"board + prose"| c_roadmap
  c_gate_suite -->|"knowledge checks"| c_knowledge_base
  c_gate_suite -->|"Done roadmap cards folded"| c_fold_log
  c_gate_suite -->|"drift"| c_spec_generator
  c_harness -->|"reads"| c_design_comments_json
  c_harness -->|"edits"| c_design_model_toml
  c_harness -->|"foundry studio --wait, --reply, --check, --fold"| c_cli
  c_foundry_studio -->|"reads"| c_design_model_toml
  c_foundry_studio -->|"DesignModel"| c_renderer
  c_foundry_studio -->|"writes comments"| c_design_comments_json
  c_foundry_studio -->|"appends events"| c_event_log
  c_foundry_studio -->|"what's left"| c_punch_list
  c_foundry_studio -->|"branch"| c_git
  c_foundry_studio -->|"projects the system model"| c_fold_log
  c_renderer -->|"dot -Tjson0"| c_dot
  c_design_model_toml -->|"base"| c_system_snapshot
  c_punch_list -->|"open threads"| c_design_comments_json
  c_punch_list -->|"AC tags"| c_scenarios
  c_punch_list -->|"drift"| c_spec_generator
  c_punch_list -->|"glossary words"| c_knowledge_base
  c_punch_list -->|"reads spec files"| c_roadmap
  c_spec_generator -->|"writes generated blocks"| c_roadmap
  c_spec_generator -->|"glossary terms"| c_knowledge_base
  c_spec_generator -->|"prose lint"| c_gate_suite
  classDef modified stroke-width:3px
  classDef base stroke-dasharray:4 3
  class c_engineer base
  class c_cli modified
  class c_roadmap modified
  class c_knowledge_base modified
  class c_scenarios base
  class c_gate_suite modified
  class c_harness base
  class c_git base
```
Solid: this feature's components. Thick border: existing ones it modifies. Dashed:
existing ones it uses or reaches.
<!-- /generated:architecture -->

### Data flow

```mermaid
flowchart LR
  SRC["design-model.toml"] --> M["load_model"]
  SNAP["snapshot (design-model.toml)"] & FOLDS["fold log (folds.toml) + folded models"] --> SYS["system_model"]
  FOLDCLI["foundry studio --fold"] -->|appends| FOLDS
  SYS -->|"per fold: parse, check parent, check checksum, fold_step"| SYS
  SYS -->|base| M
  M --> AV["to_dot architecture → layout"]
  M --> DV["to_dot data-model (+fields) → layout"]
  M --> TREE["explorer_tree · changes_tree · decorations"]
  M --> PL["punch_list"]
  DOT["dot (system binary)"] -.-> AV & DV
  AV & DV & TREE & PL --> UI["foundry studio: Explorer · canvas · Inspector · Problems"]
  UI -->|element id → TargetRef| CM["post_comment · reply · resolve · reopen · Choose"]
  UI -->|selected| LOG["events.jsonl (the event log)"]
  CM --> STORE["design-comments.json"]
  STORE --> PL
  FEAT["features/*.feature"] -->|evidence| PL
  SPEC["spec files"] -->|drift| PL
  CM --> LOG
  LOG -.->|--wait| AG["the agent"]
  AG -.->|edits the model| SRC
  AG -.->|--reply| CM
  UI -->|model.reloaded · problems.changed| LOG
  M -->|--generate| GEN["generate_specs → write_specs: the generated blocks"]
  GEN -.->|drift| GATE["foundry gate"]
```

## Class model

<!-- generated:class-model · edit design-model.toml, not this block -->
```mermaid
classDiagram
  class DesignModel
  class Touch
  class Story
  class Requirement
  class Component
  class Interaction
  class Entity
  class Field
  class Relationship
  class Decision
  class DecisionOption
  class Fold
  class TargetRef
  class Comment
  class PunchItem
  class EventLog
  class StudioEvent
  class Reply
  class TreeItem
  class Graph
  class Node
  class Edge
  class SpecBundle
  class GeneratedBlock
  class GenerateError
  class ModelError
  class CommentError
  class RendererError
  class VocabularyFlag
  DesignModel "1" *-- "*" Story : stories
  DesignModel "1" *-- "*" Requirement : requirements
  DesignModel "1" *-- "*" Component : components
  DesignModel "1" *-- "*" Entity : entities
  DesignModel "1" *-- "*" Decision : decisions
  DesignModel "1" *-- "*" Touch : touches
  DesignModel --> DesignModel : system
  DesignModel ..> Graph : to_graph
  DesignModel ..> PunchItem : punch_list
  DesignModel ..> TreeItem : explorer_tree
  DesignModel ..> SpecBundle : generate_specs
  DesignModel ..> VocabularyFlag : vocabulary_flags
  DesignModel ..> ModelError : raises
  DesignModel ..> RendererError : layout
  DesignModel ..> CommentError : post_comment
  DesignModel ..> Fold : system_model
  Touch "1" *-- "*" Interaction : interactions
  Requirement --> Story : story
  Component "1" *-- "*" Interaction : interactions
  Interaction --> Component : to_component
  Entity "1" *-- "*" Field : fields
  Entity "1" *-- "*" Relationship : relationships
  Relationship --> Entity : to_entity
  Decision "1" *-- "*" DecisionOption : options
  Decision --> DecisionOption : recommended
  Decision --> DecisionOption : chosen
  Comment "1" *-- "1" TargetRef : target
  Comment "1" *-- "*" Reply : thread
  EventLog ..> StudioEvent : appends
  StudioEvent --> Comment : comment
  TreeItem "1" *-- "*" TreeItem : children
  Graph "1" *-- "*" Node : nodes
  Graph "1" *-- "*" Edge : edges
  Edge --> Node : source
  Edge --> Node : target
  SpecBundle "1" *-- "*" GeneratedBlock : blocks
  SpecBundle ..> GenerateError : raises
```
<!-- /generated:class-model -->

## Reuse and retirement

New package `src/foundry/studio/`. From the prototype (`src/foundry/decision/`) it reuses
the stdlib `http.server` pattern; it reads the glossary itself (`names.glossary_terms`).
The unshipped gut-check game is parked on `attic/decision-game`, a branch in the author's
clone only. T5 retired the rest of the prototype: `foundry decide`, the
`src/foundry/decision/` package and its tests, `roadmap/decisions/` (after recording the
two open decisions' outcomes, §Decisions), the **Decision outcome** and **Decision
surface** glossary rows, and the prototype ADR `knowledge/decisions/surface.md` with its
link in `knowledge/index.md`. The **Open decision** row stayed, redefined to the studio's.

## Open questions

```json
{"open_questions": [
  {"topic": "evidence", "question": "Scenario tags are global (@AC-n.m); once a second design-model feature reuses AC ids, its criteria count as checked by another feature's Scenarios. Scope tags per feature (a feature tag, or by .feature file) in a follow-up roadmap card?"}
]}
```
