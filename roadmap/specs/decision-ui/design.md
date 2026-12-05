> **Status:** In progress (2026-12-04) — tracked on the [board](../../ROADMAP.md).

# decision-ui — design

A design-review tool built on one **design model** that is the single source for everything
the UI shows and everything it emits: it renders two Graphviz views (architecture; data
model with fields), carries the functional + non-functional requirements and decisions,
collects anchored comments, and — once aligned — compiles to the foundry spec files. Derived
read-only (the tool regenerates views and specs from the model; it never hand-edits them),
state persisted as version-controlled files, glossary vocabulary enforced.

## Bounded contexts

| Context | Owns | Boundary |
|---|---|---|
| Design model | entities, components, decisions, requirements — the single source | the only authored state |
| Review | anchored comments and their resolve state | reads the model; writes comments |
| Rendering | the two Graphviz views + the UI (TOC pane, canvas, comments pane) | derived from the model + comments; writes nothing |
| Emit | the generated spec bundle (requirements/design/tasks) | derived from an aligned model |

## Public surface

Structs first — the design model is the spine; views, comments, and the spec bundle are
derived from it.

- **`DesignModel`** — the single source. Fields: `entities` (list of `Entity`), `components`
  (list of `Component`), `decisions` (list of `Decision`), `requirements` (list of
  `Requirement`), `glossary_ref`. Invariant: every name used resolves to a glossary term or
  is flagged.
- **`Entity`** — a data-model node. Fields: `name`, `fields` (list of `Field`),
  `relationships` (list of `Relationship`). Renders into the data-model view.
- **`Field`** — `name`, `type`, `optional` (bool). Field names appear in the diagram (US-1).
- **`Relationship`** — `from_entity`, `to_entity`, `kind` (`has-one` | `has-many` |
  `references`), `label`.
- **`Component`** — an architecture node. Fields: `name`, `kind` (`service` | `module` |
  `store` | `external`), `interactions` (list of `Interaction`).
- **`Interaction`** — `from_component`, `to_component`, `label`, `direction`.
- **`Decision`** — an architecture decision on the canvas. Fields: `id`, `title`,
  `status` (`open` | `accepted` | `superseded`), `adr_ref` (the persisted ADR, optional).
- **`Requirement`** — `id`, `kind` (`functional` | `non-functional`), `statement`,
  `category` (NFR only: performance/security/…). Invariant: a functional requirement is EARS.
- **`Comment`** — an anchored annotation. Fields: `id`, `target` (`TargetRef`), `body`,
  `status` (`open` | `resolved`), `thread` (list of replies), `created_at`.
- **`TargetRef`** — what a comment anchors to: `kind` (`entity` | `field` | `component` |
  `edge` | `decision` | `requirement`), `ref` (the id/name). Invariant: resolves to a real
  model element.
- **`Diagram`** — a rendered view. Fields: `kind` (`architecture` | `data-model`), `dot`
  (the Graphviz source), `svg`. Derived; never authored.
- **`SpecBundle`** — the emitted spec. Fields: `requirements_md`, `design_md`, `tasks_md`,
  generated from an aligned `DesignModel`.

Then the interfaces over them:

- **`load_model(repo_root) -> DesignModel`** — read the design model from its source files.
- **`to_dot(model, kind) -> str`** / **`render_svg(dot) -> str`** — build and render each
  Graphviz view (well-styled).
- **`post_comment(target, body) -> Comment`** / **`resolve_comment(id) -> Comment`** — the
  review loop; comments persist to the repo.
- **`toc(model) -> list[Section]`** — the left-pane navigation.
- **`generate_specs(model) -> SpecBundle`** — compile the aligned model to the spec markdown
  (US-4); writes `roadmap/specs/<feature>/`.
- **CLI:** `foundry design` (working name) — serve the review UI against the cwd repo.

## Invariants

- **Single source**: every `Diagram` and the `SpecBundle` derive from the `DesignModel`; the
  tool regenerates them, never hand-edits — the UI cannot desync from the model (NFR-2).
- A `Comment.target` always resolves to a real model element; a dangling anchor is a load error.
- A functional `Requirement` is EARS; the review surfaces functional and non-functional
  alike (US-5).
- Model, comments, and generated specs are **version-controlled files** (NFR-3) — no hidden store.
- The data-model view shows **field names** (US-1); the architecture view shows interactions.
- A generated `SpecBundle` passes the repo's spec-stage gate (Public surface + Invariants +
  glossary vocabulary) (AC-4.2).

## Architecture

```mermaid
flowchart LR
  SRC["design model (source files)"] --> M["load_model"]
  M --> AV["to_dot architecture → SVG"]
  M --> DV["to_dot data-model (+fields) → SVG"]
  M --> TOC["toc (left pane)"]
  AV & DV --> UI["review UI: TOC · canvas · comments"]
  UI -->|select + comment| CM["post_comment / resolve_comment"]
  CM --> STORE["comments (version-controlled)"]
  STORE -. agent iterates .-> SRC
  M -->|aligned| GEN["generate_specs → roadmap/specs/<feature>/"]
```

## Class model

```mermaid
classDiagram
  DesignModel "1" --> "*" Entity
  DesignModel "1" --> "*" Component
  DesignModel "1" --> "*" Decision
  DesignModel "1" --> "*" Requirement
  Entity "1" --> "*" Field
  Entity "1" --> "*" Relationship
  Component "1" --> "*" Interaction
  Comment --> TargetRef
  DesignModel ..> Diagram : renders
  DesignModel ..> SpecBundle : generates
  Decision ..> "0..1" AdrRecord : accepted →
```

## Reuse from the prototype
`src/foundry/decision/` already has: `persist_adr` (a `Decision` accepted → an ADR),
`check_vocabulary` (NFR-5), the derived read-only server pattern, and `knowledge.py` index
regen. The data model + the two Graphviz views + comments + `generate_specs` are new. The
card/game surfaces (`game.py`, `render_surface`) are superseded — delete or keep as a
throwaway reference.

## Open questions

```json
{"open_questions": [
  {"topic": "surface", "question": "Where does the DesignModel source live — a structured file (YAML/JSON) under roadmap/specs/<feature>/, or is it derived from an existing design.md? The tool needs one authored source."},
  {"topic": "surface", "question": "Graphviz delivery: shell out to a pinned `dot` binary, a bundled wasm build, or a JS renderer (d3-graphviz)? Affects the no-external-service NFR."},
  {"topic": "surface", "question": "Comment anchoring on an SVG diagram — click a node/edge (needs stable element ids in the DOT→SVG), region-select, or anchor to model ids in a side list? Fidelity vs build cost."},
  {"topic": "invariant", "question": "generate_specs direction: one-shot compile (model → spec, read-only forever) or regenerate-in-place that preserves hand edits? One-shot is safer (matches derived stance)."},
  {"topic": "feasibility", "question": "Does the aligned model carry enough to generate a spec that passes the spec gate unaided, or does it seed a draft an agent completes?"},
  {"topic": "surface", "question": "Rename the card — 'decision-ui' now undersells it (it's a design-review + spec-authoring tool). Candidate: design-studio / spec-studio / design-review."}
]}
```
