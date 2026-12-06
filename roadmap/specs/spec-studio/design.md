> **Status:** In progress (2026-12-04) — tracked on the [board](../../ROADMAP.md).

# spec-studio — design

A design-review tool built on one **design model** — the single source for everything the
UI shows and everything it emits. It renders two Graphviz views (architecture; data model
with field names), carries the functional + non-functional requirements and decisions,
collects anchored comments, and — once aligned — compiles to the foundry spec files. Derived
read-only: the tool regenerates views and specs from the model and never edits the model;
the model, comments, and specs live in version-controlled files; coined terms are flagged.

## Decisions (2026-12-04)

| Question | Decision | Why |
|---|---|---|
| Card name | **spec-studio** (was `decision-ui`); CLI `foundry studio` | names the output — a spec an agent builds from |
| Model source | `roadmap/specs/<feature>/design-model.toml`, read with stdlib `tomllib` | human- and agent-authorable, diffable, multi-line strings; zero dependencies; the tool never writes it |
| Graphviz delivery | system `dot` (≥ 2.42) **lays out** each view (`dot -Tjson0`); the page draws it | fully local (NFR-1); drawing in the browser lets the engineer drag cards, pan, and zoom (AC-1.3) — a Graphviz SVG cannot re-route edges when a node moves; one `apt-get install graphviz` in CI |
| Browser checks (2026-12-05) | Playwright (Python, a dev dependency) drives the page headless in `tests/test_studio_browser.py`; CI installs Chromium; locally the tests skip when no browser is installed | the engineer's choice; NFR-1's stdlib rule covers the tool at run time, not its tests |
| Comment anchoring | click a drawn element; its `data-anchor` **is** the element id | cards, rows inside cards, and edges each carry their element id, so a click posts a resolvable target; requirements and stories anchor from the Spec view and the outline |
| ADR persistence | out of scope; `Decision.adr_ref` is an authored pointer | the prototype's `persist_adr` also needs a rationale; the studio `Decision` carries the question, options, and choice (AC-7.8), not the rationale |
| Validation | the dataclasses are the one schema: fields carry their TOML key, owner, and name rules; `schema.py` loads from them and emits JSON Schema | foundry-v2 NF-2 keeps runtime deps stdlib-only, so Pydantic is out; this keeps its two wins (declarative fields, an editor schema) — cross-struct rules are custom either way |
| Graph shape | each view is a directed graph; ownership (`has-one`/`has-many`) may not loop except a type containing itself; every other edge may | data models carry back-references (Component ↔ Interaction) and recursion (TreeItem); a cycle collapses into one wave of `build_order` |
| Feature focus | a feature model is a **delta** on the system model `knowledge/architecture/design-model.toml` (`base`), naming the existing elements it modifies or uses by element id (`[[touch]]`); a dangling id fails the load | element ids are already unique and stable across canvas, comments, and graph, so the link is deterministic; the system model is evergreen architecture knowledge (the OKF `architecture` type), each feature's delta is dated and folds in at merge |
| Open questions settled (2026-12-04) | a component touch may add outgoing interactions (`[[touch.interaction]]`; the note-only default could not connect new parts to existing callers), other edits are a note; the agent folds deltas in at merge; renames fail loudly; only `@AC` Scenario tags count as checks; the punch list ignores source paths; Done is not gated on it yet; dragged positions stay per browser | the engineer's call: build with the recommended defaults, revisit any by commenting |
| Generate direction (2026-12-05) | **regenerate in place**: `write_specs` rewrites only the blocks it marks as generated (`<!-- generated:<name> -->` … `<!-- /generated:<name> -->`); hand-written sections between them are kept; `foundry studio --check` and the gate fail when a generated section no longer matches the model | the engineer's choice (review c5): the model stays the single source (NFR-2), and kept hand-written sections mean the model need not carry everything |
| What the model generates (2026-12-05) | **hand-written sections**: the model generates the requirements (functional by story, non-functional) and both diagrams (components, classes); the vocabulary, the Public surface, invariants, metrics, and tasks stay hand-written sections `write_specs` keeps | the engineer approved the recommendation (`spec-feasibility`): rationale and other prose fit TOML poorly; a section moves into the model once its hand-written text starts repeating the model |
| Unattended answers (2026-12-05) | **a follow-up card** (`studio-agent`); a listening session answers until then | the engineer approved the recommendation (`headless-agent`): answering with no session open needs its own spec for cost per comment and whether that agent may edit the model |

## Vocabulary and provenance

To add to `knowledge/glossary.md` in T5 (search-prior-art rule):

| Term | Definition | Prior art | Replaces (now debt) |
|---|---|---|---|
| **spec-studio** | The local tool that reviews a feature's design model and compiles it to the spec. | "Studio" as an authoring environment (Android Studio, Sanity Studio). | decision-ui |
| **Design model** | The authored `design-model.toml`: stories, requirements, components, entities, decisions — the single source views and specs derive from. | C4/Structurizr model-as-code: one model, many derived views; UML's model-vs-diagram split. | — |
| **Element id** | The one string naming a model element — its drawn element's id, its `TargetRef`, and its Explorer entry. | DOM/SVG `id`; W3C Web Annotation target. | — |
| **Orphaned comment** | A stored comment whose element id no longer resolves after the model changed. | Hypothesis "orphaned" annotations; GitHub "outdated" review comments. | — |
| **Punch list** | What is left before a feature is ready — open decisions, open comments, names to spell out, out-of-date generated blocks, unchecked acceptance criteria — derived from the model, comments, and Scenarios, never authored. | Construction punch list: the items to finish before handover. | — |
| **depends-on** | A relationship kind: one type uses or produces another without owning it or holding it in a field — a derivation, or the error it raises. Drawn dashed. | UML's dependency relationship (the dashed `..>` arrow). | — |
| **Explorer** | The side bar's tree of the model — the requirements by story, each view's elements by bounded context, the decisions — derived on the server (`explorer_tree`), decorated A / M / U / I. | VS Code's Explorer view and TreeView API (`TreeItem`: id, label, description, children); source-control file decorations (A / M / U). | TOC, outline, left pane |
| **Generated block** | A section of a spec file between `<!-- generated:<name> -->` and `<!-- /generated:<name> -->` that `foundry studio --generate` rewrites from the model; every line outside it is hand-written and kept. | terraform-docs (`<!-- BEGIN_TF_DOCS -->`), doctoc, markdown-magic (`AUTO-GENERATED-CONTENT`): generated regions inside hand-written markdown. | — |
| **System model** | The repo's design model of the whole system (`knowledge/architecture/design-model.toml`); it has no base, and a feature model may be a delta on it. | Structurizr's workspace model, one model of the landscape that every view draws from. | — |
| **Feature delta** | A feature's design model: its `base` (the system model), the elements it adds, and its **touches** — the base elements it modifies or uses, by element id. | A patch against a base (diff/patch); the added/modified decorations of a source-control view. | — |
| **Focus set** | A feature's own elements plus the ones it touches (modifies or declares it uses). The Focus view shows them, with their impact and context, and hides the rest. | Eclipse Mylyn's task-focused interface (a task's context filters the IDE); Nx `affected`. | — |
| **Focus tier** | Where an element sits relative to a feature: `change` (it adds or modifies it), `impact` (it depends on a change, directly or transitively, but not past an element the feature declares `use`), or `context` (a change depends on it, or the feature declares it uses it). Always "focus tier", never bare "tier" (the glossary's **Session storage tier** is unrelated). | Change impact analysis (Bohner & Arnold): the change set and the estimated impact set; Bazel `rdeps`. | — |
| **Event log** | A feature's append-only `events.jsonl` of review actions, gitignored; agents listen to it. Distinct from the **Run ledger**, which records `foundry run` stages. | Event sourcing's append-only log; activity streams. | — |
| **Listening** | An agent is listening while its heartbeat file is under 60 s old; the UI says so. | Presence in chat protocols (XMPP presence); heartbeat leases (Kubernetes node leases). | — |
| **Decision** (studio) | A `[[decision]]` in a design model: an **open decision** (status `open`) carries its question and options, and the engineer settles it with **Choose**. | ADRs (Nygard): context, options, decision. | — (T5 redefines the glossary's **Open decision**, today the prototype's `roadmap/decisions/<id>.md` file, to this) |


`Comment` (a `target` plus a `body`) follows the W3C Web Annotation Data Model.

## Bounded contexts

| Context | Owns | Boundary |
|---|---|---|
| Design model | stories, requirements, components, entities, decisions — the single source | the only authored state; the tool reads it |
| Review | anchored comments and their resolve state | reads the model; writes `design-comments.json` |
| Rendering | the two Graphviz views + the UI (Explorer, canvas, Inspector, Comments view) | views derive from the model alone; the UI overlays comment badges by element id; writes nothing |
| Analysis | the view graphs and what they answer: ownership cycles, a feature's focus and impact paths, build order | derived from the model on every load, never stored; read by validation, focus, the punch list, and the layout |
| Emit | the generated blocks of `requirements.md` and `design.md`, and the skeleton of a missing spec file | derived from the model on every call |

## Public surface

Structs first — the design model is the spine; views, comments, and the spec bundle derive
from it. All structs are frozen dataclasses, and the authored ones are the schema: each
field declares its TOML key, whether the parent table supplies it, and whether it is a
**name** (story/requirement/decision id, component, entity, field, relationship label:
non-empty, no whitespace). Enums are `Literal` types.

- **`DesignModel`** — `feature` (equals the spec directory name), `title`, `summary`, `stories`
  (list of `Story`), `requirements` (list of `Requirement`), `components` (list of
  `Component`), `entities` (list of `Entity`), `decisions` (list of `Decision`), `base`
  (optional path to the system model, relative to this file), `touches` (list of `Touch`),
  `system` (derived, never authored: the loaded base for a delta, else absent).
- **`Touch`** — an existing system element this feature changes or relies on: `id` (an
  element id; resolves in the base), `change` (`modify` | `use`), `note` (optional),
  `interactions` (new outgoing edges from a touched component; the merge appends them).
- **`Story`** — `id` (`US-<n>`, unique), `title`, `summary` (optional: the story's why,
  generated under its heading).
- **`Requirement`** — `id` (unique), `kind` (`functional` | `non-functional`), `statement`,
  `story` (functional: required, resolves to a `Story`; NFR: absent), `category` (NFR:
  required, one of `performance` | `security` | `reliability` | `operability` |
  `maintainability` | `cost` | `usability`; functional: absent), `title` (NFR: its short
  name, set in bold when generated; optional). A functional `statement`
  is EARS: it opens with `WHEN`, `WHILE`, `IF`, `WHERE`, or `THE`, contains `SHALL`, and
  never `SHALL be able to` (a user capability, not a system response). `touches` (optional
  list of element ids) traces the requirement to the elements it changes; each must be in
  the feature's focus set.
- **`Component`** — an architecture node. `name` (unique), `kind` (`service` | `module` |
  `store` | `external`), `summary`, `interactions` (list of `Interaction`), `context`
  (optional bounded-context name; groups the node in its view).
- **`Interaction`** — `from_component` (the owning component), `to_component` (resolves to
  a `Component`), `label`. The `(from_component, to_component)` pair is unique.
- **`Entity`** — a data-model node. `name` (unique), `summary`, `fields` (list of `Field`),
  `relationships` (list of `Relationship`), `context` (optional bounded-context name).
- **`Field`** — `name` (unique within its entity), `type` (free text, e.g. `list[Story]`),
  `optional` (bool, default false).
- **`Relationship`** — `from_entity` (the owning entity), `to_entity` (resolves to an
  `Entity`), `kind` (`has-one` | `has-many` | `references` | `depends-on`), `label` (unique within its
  entity).
- **`Decision`** — a design decision on the canvas. `id` (unique), `title`, `status`
  (`open` | `accepted` | `superseded`), `affects` (element ids in either view — components,
  entities, fields; each resolves), `adr_ref` (path of an ADR, optional; authored). An open
  decision carries what the engineer needs to settle it (AC-7.8): `question`, `context`,
  `options` (list of `DecisionOption`: `name`, `summary`, `tradeoffs`), and `recommended`
  (the agent's pick); `chosen` records the engineer's. `recommended` and `chosen` each name
  one of its options. It shows on every card it affects; the copies are one element, so
  selecting any selects all.
- **`TargetRef`** — what a comment anchors to. `kind` (`story` | `requirement` |
  `component` | `interaction` | `entity` | `field` | `relationship` | `decision`), `ref`.
  `str(target)` is `<kind>:<ref>` — the element id below; `TargetRef.parse(id)` splits on
  the first `:`.
- **`Comment`** — the root of a thread. `id` (`c<n>`, sequential), `target` (`TargetRef`),
  `body`, `status` (`open` | `resolved`), `thread` (list of `Reply`), `created_at`
  (ISO-8601 UTC).
- **`Reply`** — `author` (`engineer` | `agent`), `body`, `created_at`.
- **`TreeItem`** — one row of a side-bar tree: `id` (an element id, or `group:<path>` for a
  folder), `label`, `kind` (the icon: `story` | `requirement` | `component` | `entity` |
  `field` | `decision` | `group` | `context`), `description` (secondary text: a story's
  title, a field's type, a touch's note; optional), `decoration` (`A` | `M` | `U` | `I`;
  feature models only), `checked` (requirements: whether a Scenario checks it), `children`
  (list of `TreeItem`). Derived, never stored.
- **`Graph`** — one view's topology: `kind` (`architecture` | `data-model`), `nodes` (list
  of `Node`), `edges` (list of `Edge`). Derived; never authored.
- **`Node`** — `id` (the element id), `label`, `kind` (a component kind, or `entity`),
  `context`.
- **`Edge`** — `id` (the element id), `source`, `target` (node ids; the source depends on
  the target), `label`, `kind` (`interaction` | `has-one` | `has-many` | `references` | `depends-on`),
  `source_row` (the field the edge leaves from, if its label names one).
- **`VocabularyFlag`** — `term`, `where` (the element id whose text uses it). NFR-5.
- **`SpecBundle`** — `feature`, `blocks` (list of `GeneratedBlock`). Derived from the
  `DesignModel` on every call; never stored.
- **`GeneratedBlock`** — `file` (`requirements.md` | `design.md` | `tasks.md`), `name`
  (unique per file: `functional-requirements`, `non-functional-requirements`,
  `architecture`, `class-model`), `body` (the markdown between the markers, ending in a
  newline).
- **`StudioEvent`** — one line of `.foundry/studio/<feature>/events.jsonl`, append-only and
  gitignored like the run ledger: `occurred_at` (when the action happened, ISO-8601 UTC),
  `feature`, `event`
  (`comment.posted` | `comment.replied` | `comment.resolved` | `comment.reopened` |
  `decision.chosen` | `model.reloaded` | `problems.changed` | `selected`), `actor` (`engineer` | `agent` |
  `studio`), `target` (an element id), `comment` (its id), `detail` (the body, the error,
  the counts). `design-comments.json` stays the versioned record; the log is what happened.
- **`PunchItem`** — one thing left: `kind` (`decide` | `resolve` | `rename` | `regenerate` | `check`), `target` (an
  element id), `reason` (one line), `location` (`path:line` of its source — the decision
  in `design-model.toml`, the comment in `design-comments.json`, the block's marker in its
  spec file, the criterion in `requirements.md`). A `regenerate` item targets `view:requirements` (the Spec tab).
  Derived, never authored.
- **`ModelError`** — a `design-model.toml` violation, naming the file and the element.
  **`RendererError`** — `dot` missing or too old (naming the install command), or failing
  (with dot's error).
  **`CommentError`** — a rejected review action: unknown target or comment, empty body, bad
  author. **`GenerateError`** — a spec file lacks a block's markers; names the file and the
  block, and nothing is written.

**Element ids** — one per model element; ids are unique across the model (`load_model`
rejects a collision). The drawn element's id, the `TargetRef` string, and the Explorer entry's id are the
same string:

| Element | Id | Clickable in |
|---|---|---|
| story | `story:US-1` | Explorer |
| requirement | `requirement:AC-1.1` | Explorer |
| component | `component:<name>` | architecture |
| interaction | `interaction:<from>-><to>` | architecture |
| decision | `decision:<id>` | architecture (a row on each component card it affects, else a card of its own) + Explorer + Spec view; also a row on each entity card it affects |
| entity | `entity:<name>` | data-model |
| field | `field:<entity>.<name>` | data-model |
| relationship | `relationship:<entity>.<label>` | data-model |

**Interfaces**

- **`load_model(path) -> DesignModel`** — parse and validate one `design-model.toml`;
  a `feature` that differs from the file's directory name is a `ModelError`. With a
  `base`, it loads the system model too and returns the merge: the base's elements plus
  the feature's new ones.
- **`focus_set(model) -> dict[str, str]`** — element id → `new` | `modify` | `use`: every
  element the feature defines (and its fields, rows, edges) is `new`; each touch keeps its
  `change`. Empty for a model without a `base`.
- **`anchor_ids(model) -> set[str]`** — every element id; the comment-anchor universe.
- **`to_dot(model, kind) -> str`** — the layout graph for one view: a fixed-size box per
  card (sized from its text by `GEOMETRY`), a labelled edge per interaction or relationship,
  and one cluster per `context`. A card lists the decisions that affect it as rows (a
  decision affecting several elements appears on each); an entity card lists its fields
  first.
- **`to_graph(model, kind, kinds=None) -> Graph`** — the view's graph; `kinds` keeps only
  those edge kinds. **`strongly_connected(graph) -> list[list[str]]`** — every strongly
  connected group, single nodes included (Tarjan); the caller reads a group of more than one
  node as a cycle. **`build_order(graph) -> list[list[str]]`** — waves, a
  target before its source, a cycle whole in one wave (stdlib `graphlib`).
- **`json_schema() -> dict`** — the JSON Schema of `design-model.toml`, generated from the
  dataclasses; `foundry studio --schema` prints it, and the committed
  `src/foundry/studio/design-model.schema.json` must match.
- **`run_dot(dot, fmt="json0") -> str`** — run the system `dot`; raise `RendererError` when
  it is missing, older than 2.42, or fails.
- **`layout(model, kind) -> dict`** — `{kind, geometry, nodes, edges, groups}`: each node a
  card (`id`, center `x`/`y`, `w`/`h`, `title`, `subtitle`, `style`, `rows`), each edge
  (`id`, `from`, `to`, `label`, `kind`, `from_row`), each group a context with its members.
  The page draws cards, routes edges as curves between card sides (a relationship leaves
  its field's row), and lets the engineer drag cards, pan, and zoom; dragged positions
  persist per browser until reset. `layout(model, kind, scope="focus")` lays out only a
  feature's tiers and hides the rest; `scope="system"` lays out everything and marks the
  tiers. Each card carries its `tier`: `change` (with `change` = `new` | `modify`),
  `impact` (depends on a change, directly or transitively, but not past an element the
  feature declares `use` — re-check it), `context` (a
  change depends on it, or the feature declares `use`).
- **`tiers(model, kind) -> dict[str, str]`** — node id → `change` | `impact` | `context`,
  computed from the focus set over the view's graph: impact walks edges backwards from the
  changes (stopping at a declared `use`, which is unchanged), context walks them forward
  one step.
- **`post_comment(feature_dir, model, target, body) -> Comment`**, **`reply(feature_dir,
  id, author, body) -> Comment`**, **`resolve_comment(feature_dir, id) -> Comment`**,
  **`reopen_comment(feature_dir, id) -> Comment`** — the review loop over
  `<feature_dir>/design-comments.json`; `post_comment` checks the target against
  `anchor_ids(model)`.
- **`decorations(model) -> dict[str, str]`** — element id → `A` (the feature adds it), `M`
  (modifies it), `U` (declares it uses it), or `I` (impact); empty without a base. Fields and
  relationships take `A` from an added owner. The canvas, the Explorer, and the Inspector all
  read this one map (AC-8.6).
- **`explorer_tree(model, scope, evidence) -> list[TreeItem]`** — the Explorer: Requirements
  (stories with their criteria, then Non-functional), Architecture and Data model (each by
  bounded context; entities hold their fields), Decisions. `scope="focus"` keeps the
  focus-tier components and entities and the feature's own decisions; `evidence` (from
  `punch.evidence`) sets `checked`.
- **`changes_tree(model) -> list[TreeItem]`** — the Changes view: Added, Modified, Uses, and
  Impacted (each with its dependency path); empty without a base.
- **`EventLog(feature_dir)`** — `append(event, actor, **fields)`, `read(since=0)` (events
  from a line offset), `beat()` (the listener's heartbeat: touch
  `.foundry/studio/<feature>/agent.heartbeat`), `listening()` (a heartbeat under 60 s old).
  Every review action appends through it — `post_comment`, `reply`, `resolve_comment`, and
  `reopen_comment` take the `actor` — so the UI, the CLI, and a script all log alike.
- **Listening:** `foundry studio <feature> --wait [--since N] [--timeout S]` beats every 15 s and returns
  when the engineer comments or chooses a decision's option after line `N` (a selection
  alone does not wake it, but rides along as context), printing those events and the next
  offset:
  the primitive any agent (a Claude Code session, a Codex run) loops on. `foundry studio
  <feature> --reply <comment> <text>` answers as the agent. `POST /api/events` takes the
  page's settled `selected` events; `GET /api/events?since=N` serves the log; `GET
  /api/version` carries the presence. `POST /api/decisions/<id>/choose {"option": name}`
  (AC-7.9) posts "Chose <name>: <summary>" in the decision's open thread (a new one if none)
  and logs `decision.chosen`; the agent then records `chosen` and `status` in the model, so
  the tool still never writes it.
- **`punch_list(model, model_path, repo_root) -> list[PunchItem]`** — what is left, in
  order: open decisions (they unblock the design), open comments, names to spell out,
  out-of-date generated blocks, then acceptance criteria no Scenario checks, in
  `build_order` of the elements they touch. A criterion is checked
  when a `features/*.feature` Scenario carries its id as a tag (`@AC-7.1`); the checking
  Scenario's `path:line` is its evidence. A tag is a trace, not an execution: the tests a
  task's gate names prove the behavior; the repo runs no Gherkin. Scoped to the focus set
  for a feature delta.
- **Name check** (`names.py`, AC-7.7): every name the feature defines (components,
  entities, fields, relationship labels, decision ids) is split into words; a word is
  flagged when it is a known abbreviation (`ts` → timestamp, `cfg` → config, `ctx` →
  context, …) or three letters or fewer with no vowel — unless the glossary defines it or
  it is on the allowlist of fluent terms (`id`, `url`, `api`, `cli`, … — `names.ALLOWED`); a
  final `y` counts as a vowel (`by`, `try`). Each flag is a
  `rename` punch item, after the comments and before the unchecked criteria, with the
  suggested spelling and the name's `path:line`.
- **CLI:** `foundry studio <feature> --check` prints the punch list grouped by kind, one
  `path:line  kind  target  reason` line per item, and exits 1 while it is not empty;
  `--json` emits the same items for agents and CI.
- **`vocabulary_flags(model, terms) -> list[VocabularyFlag]`** — a backticked, word-like
  term (letters and spaces, not a path or a command) in a statement or summary that the
  glossary lacks; `terms` from `names.glossary_terms`. Advisory: `--generate` prints them.
- **`generate_specs(model) -> SpecBundle`** — the blocks the model owns (US-4).
  `requirements.md`: `functional-requirements` (each story's heading, summary, and
  criteria) and `non-functional-requirements`. `design.md`: `architecture` (a Mermaid
  component diagram; in a feature, its own components plus the base ones it modifies
  (thick border) or uses or reaches (dashed)) and `class-model` (every entity in the same scope and its
  relationships, no fields). Pure; prose wraps at 90 columns.
- **`write_specs(bundle, spec_dir) -> list[Path]`** — rewrites each block between its
  markers and touches nothing else (AC-4.3). A missing file is created from a skeleton:
  the status header, the hand-written headings, and the blocks. An existing file without
  a block's markers raises `GenerateError` before anything is written. Returns the files
  it changed.
- **`drift(bundle, spec_dir) -> list[GeneratedBlock]`** — the blocks whose text on disk
  differs from the model's (AC-4.4). A feature with no markers in any spec file has never
  been generated and cannot drift.
- **Gate:** `foundry gate` runs `src/foundry/gate/generated.py` over every
  `roadmap/specs/*/design-model.toml` and fails on a drifted block or a model that does
  not load (so a criterion that is not EARS fails it too); the punch list lists a drifted
  block as `regenerate`.
- **HTTP:** `GET /` (the page), `/api/version`, `/api/state`, `/api/source?path=`,
  `/api/events?since=`; `POST /api/events`, `/api/comments`,
  `/api/comments/<id>/{resolve,reopen,reply}`, `/api/decisions/<id>/choose` — JSON bodies
  only, on 127.0.0.1, with a localhost `Host`.
- **CLI:** `foundry studio <feature> [--port 8700]` serves the review UI;
  `foundry studio <feature> --generate` rewrites the generated blocks, then prints the
  files it changed and any vocabulary flags.

**Wire formats**

`roadmap/specs/<feature>/design-model.toml` — authored. Each table maps to one struct; an
unknown or missing required key is a `ModelError`. The parent table supplies
`from_component` / `from_entity`; they are never authored. A first line
`#:schema <path to design-model.schema.json>` gives editors validation and completion.

| Table | Struct | Required keys | Optional keys |
|---|---|---|---|
| top level | `DesignModel` | `feature`, `title`, `summary` | `base`; `story`, `requirement`, `component`, `entity`, `decision`, `touch` (arrays) |
| `[[touch]]` | `Touch` | `id`, `change` | `note`, `interaction` (array; component touches only) |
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

Generated blocks in `roadmap/specs/<feature>/*.md` — tool-written between hand-written
text: `<!-- generated:<name> · edit design-model.toml, not this block -->` on one line,
the body, then `<!-- /generated:<name> -->` on its own line. A marker never contains `--`
before its end, so CommonMark renderers keep it an HTML comment.

`roadmap/specs/<feature>/design-comments.json` — tool-written: `{"comments": [Comment, …]}`
sorted by id, 2-space indent, trailing newline, so diffs stay line-stable.

## Invariants

- **Single source**: every `Graph`, its layout, and the `SpecBundle` derive from the `DesignModel`;
  the tool regenerates them and never writes `design-model.toml` (NFR-2).
- Every cross-reference resolves — `Interaction.to_component`, `Relationship.to_entity`,
  `Decision.affects`, `Requirement.story` — names are unique in their scope, and element
  ids are unique across the model; a violation is a `ModelError` naming the file and the
  element.
- Ownership edges (`has-one` / `has-many`) never form a cycle except a type containing
  itself; a loop is a `ModelError` naming it. Other edges may cycle.
- Each view's system-scope layout places, as a card, row, or edge, every id of the kinds the
  element-id table marks clickable in that view — a model element the engineer cannot click
  is a bug. The Focus scope hides the rest on purpose (AC-6.3).
  The Explorer's system tree holds every story, requirement, component, entity, field, and
  decision id; the side bar never builds a tree of its own.
- `post_comment` rejects a target absent from `anchor_ids(model)`. A stored comment whose
  target stops resolving shows as **orphaned** — never dropped.
- A functional `Requirement` is EARS; the review surfaces functional and non-functional
  alike (US-5).
- **Feature deltas** (US-6): every `Touch.id` resolves in the base; a feature never
  redefines an element its base has (it touches it instead); a requirement's `touches`
  stay inside the focus set, and so do its decisions' `affects`. Each is a `ModelError`
  naming the id. The system model is itself a design model with no `base`.
- Every review action appends its event with its actor (Choose appends two: the comment's,
  then `decision.chosen`); the log is append-only and never
  read back into the model or the comments (US-9).
- An agent is **listening** only while its heartbeat is under 60 s old; the UI says so, and
  marks a thread whose last word is the engineer's as **waiting for the agent**.
- The **punch list** is derived on every read (never stored, never authored); empty means
  ready (US-7).
- The data-model view shows **field names** (US-1); the architecture view shows
  interactions and decisions.
- Model, comments, and generated specs are **version-controlled files** (NFR-3) — no
  hidden store.
- A missing or too-old `dot` raises `RendererError` naming the install command, and a
  failing one raises it with dot's error — never a blank view.
- The spec files `--generate` writes pass the deterministic spec checks — EARS criteria,
  the prose linter, the generated-block check (AC-4.2). `SPEC_REVIEW: CLEAN` on the whole
  spec, generated and hand-written, is the Spec acceptance metric, not a tool guarantee.
- Generation rewrites only the text between a block's markers; every other line of a spec
  file is the author's and survives (AC-4.3). A generated block equals what
  `generate_specs` yields for the current model, or the punch list and the gate say it
  does not (AC-4.4).

## UI style

A **design IDE** for a Principal Engineer (requirements.md §Persona and journey). It borrows
the workbench the engineer already lives in, so nothing needs learning:

| Region | Holds | Keys |
|---|---|---|
| Activity bar + side bar | **Explorer** (the model as a tree, A / M / U / I decorations as in source control, ✓ / ○ per criterion), **Changes** (the delta: Added, Modified, Uses, Impacted with its path), **Comments** | ⌘B, ⌘⇧E |
| Editor tabs + breadcrumbs | **Architecture** and **Data model** canvases, the **Spec**, and the model **source** (line numbers, TOML highlighting, the selection's line marked; feature or system file) | F12 go to definition |
| Inspector | the selection: definition (`path:line`, open in the editor), why it is impacted, what the feature changes, depends on / used by, fields, traces, decisions, comments | Enter to comment, ⌘⌥B |
| Bottom panel | **Problems** (the punch list and any model error, each with `path:line`), **Impact** (every impacted element and its path) | F8 / ⇧F8, ⌘J |
| Status bar | branch, model health, problem counts, Focus / System, zoom, selection, live | |
| Command palette | every element and command by fuzzy name | ⌘K / ⌘P |

- Canvases: white cards on a dot grid; drag cards, drag or scroll to pan, pinch or
  ⌘-scroll to zoom, double-click to focus; below 60% an overview shows names only and the
  border carries the tier. Focus (default for a delta) keeps the feature's changes, their
  impact, and their context; System dims the rest.
- Color: neutral chrome, one blue accent (selection, comments, the primary action), and
  source-control decoration colors for change — Added green, Modified amber, Impact orange,
  Uses grey. Tokens on `:root` with a system-dark block and a `?theme=` override.
- Type: system sans 12 / 13 px for chrome, monospace for ids, paths, and source. Motion
  only on user action (120 ms), off under `prefers-reduced-motion`.

## Metrics

| Metric | Target | Measured by |
|---|---|---|
| Anchor coverage | 100% of each view's clickable ids placed in its layout | T2 test, per view |
| Layout latency | < 1 s per view for the dog-food model (NFR-4) | T2 tracer: time `layout` on the sample |
| Comment round-trip | post → persisted → comments pane refreshed < 300 ms (NFR-4) | `test_a_comment_round_trips_in_under_300_ms` (the dog-food model) |
| Spec acceptance | the generated dog-food bundle meets the spec format and earns `SPEC_REVIEW: CLEAN` | T4 test + fresh-context spec-review |

## Architecture

The components this feature adds, and the existing ones it touches or reaches:

<!-- generated:architecture · edit design-model.toml, not this block -->
```mermaid
flowchart LR
  c_engineer(["engineer"])
  c_cli["cli"]
  c_harness(["harness"])
  c_foundry_studio("foundry-studio")
  c_renderer["renderer"]
  c_dot(["dot"])
  c_design_model_toml[("design-model.toml")]
  c_system_model[("system-model")]
  c_event_log[("event-log")]
  c_design_comments_json[("design-comments.json")]
  c_punch_list["punch-list"]
  c_spec_generator["spec-generator"]
  c_spec_files[("spec-files")]
  subgraph g_Repo_state["Repo state"]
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
  c_gate_suite -->|"knowledge checks"| c_knowledge_base
  c_gate_suite -->|"drift"| c_spec_generator
  c_harness -->|"reads + replies"| c_design_comments_json
  c_harness -->|"edits"| c_design_model_toml
  c_harness -->|"folds the delta in at merge"| c_system_model
  c_harness -->|"--check --json"| c_punch_list
  c_harness -->|"--wait (listens)"| c_event_log
  c_foundry_studio -->|"reads"| c_design_model_toml
  c_foundry_studio -->|"DesignModel"| c_renderer
  c_foundry_studio -->|"writes comments"| c_design_comments_json
  c_foundry_studio -->|"appends events"| c_event_log
  c_foundry_studio -->|"--generate"| c_spec_generator
  c_foundry_studio -->|"what's left"| c_punch_list
  c_renderer -->|"dot -Tjson0"| c_dot
  c_design_model_toml -->|"base"| c_system_model
  c_punch_list -->|"open threads"| c_design_comments_json
  c_punch_list -->|"AC tags"| c_scenarios
  c_punch_list -->|"drift"| c_spec_generator
  c_punch_list -->|"glossary words"| c_knowledge_base
  c_spec_generator -->|"writes"| c_spec_files
  c_spec_generator -->|"glossary terms"| c_knowledge_base
  classDef modified stroke-width:3px
  classDef base stroke-dasharray:4 3
  class c_engineer base
  class c_cli modified
  class c_knowledge_base modified
  class c_scenarios base
  class c_gate_suite modified
  class c_harness base
```
Solid: this feature's components. Thick border: existing ones it modifies. Dashed: existing ones it uses or reaches.
<!-- /generated:architecture -->

### Data flow

```mermaid
flowchart LR
  SRC["design-model.toml"] --> M["load_model"]
  M --> AV["to_dot architecture → layout"]
  M --> DV["to_dot data-model (+fields) → layout"]
  M --> TREE["explorer_tree · changes_tree (side bar)"]
  DOT["dot (system binary)"] -.-> AV & DV
  AV & DV & TREE --> UI["foundry studio: Explorer · canvas · Inspector"]
  UI -->|click element id → TargetRef| CM["post_comment / reply / resolve"]
  CM --> STORE["design-comments.json"]
  CM --> LOG["events.jsonl (the event log)"]
  M --> PL["punch_list"]
  GEN -. drift .-> GATE["foundry gate"]
  STORE -. agent edits the model .-> SRC
  M -->|aligned, --generate| GEN["generate_specs → write_specs: the generated blocks in roadmap/specs/#lt;feature#gt;/"]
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
  Touch "1" *-- "*" Interaction : interactions
  Requirement --> Story : story
  Component "1" *-- "*" Interaction : interactions
  Interaction --> Component : to_component
  Entity "1" *-- "*" Field : fields
  Entity "1" *-- "*" Relationship : relationships
  Relationship --> Entity : to_entity
  Decision "1" *-- "*" DecisionOption : options
  Comment "1" *-- "1" TargetRef : target
  Comment "1" *-- "*" Reply : thread
  Comment ..> CommentError : raises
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
the stdlib `http.server` pattern; it reads the glossary itself (`names.glossary_terms`). The unshipped
gut-check game is parked on the local branch `attic/decision-game`. T5 retires the rest of
the prototype: `foundry decide`, the `src/foundry/decision/` package and its tests,
`roadmap/decisions/`, the **Open decision** / **Decision outcome** / **Decision surface**
glossary rows, and the prototype ADR `knowledge/decisions/surface.md`.

## Open questions

```json
{"open_questions": []}
```
