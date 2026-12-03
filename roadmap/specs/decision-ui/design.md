> **Status:** In progress (2026-12-02) — tracked on the [board](../../ROADMAP.md).

# decision-ui — design (prototype)

A derived, read-only decision surface layered over foundry's artifacts. It reads the repo's
open decisions, presents each as an interactive card (options + consequences), captures the
engineer's choice and rationale, and lands the outcome as a glossary-wired ADR in the
knowledge base. The research verdict drives three stances: **derived read-only** (the UI
renders from source, never edits the model), **decision-as-widget** (not agentation's
annotate-the-DOM loop), and **glossary-as-vocabulary** (decisions use sanctioned terms).

The prototype's one write is the **decision outcome** (an ADR) — the tool's output, not an
edit to the model it renders. That distinction is the spine of the read-only invariant.

## Bounded contexts

Three, each with its own slice of the language:

| Context | Owns | Boundary |
|---|---|---|
| Presentation | the open decisions, their options and consequences, the derived render | reads source; writes nothing |
| Decision capture | the chosen option, rationale, timestamp — the outcome | the only mutation the tool makes |
| Knowledge | the ADR record and the glossary vocabulary it must use | foundry's existing knowledge base + glossary-as-contract |

"Decision" means an *open* choice in Presentation and the *recorded* outcome in Knowledge;
the outcome is the ADR, never edited after it lands.

## Public surface

Structs first.

- **`OpenDecision`** — an architectural choice awaiting the engineer. Fields: `id`
  (slug-safe), `title`, `context` (the problem, markdown), `drivers` (list of decision
  drivers), `options` (list of `Option`), `card_ref` (free-text board reference, optional),
  `status` (`open`). Invariant: at least two `options`.
- **`Option`** — one considered choice. Fields: `name`, `summary`, `consequences` (list of
  `Consequence`). Invariant: `name` unique within its `OpenDecision`.
- **`Consequence`** — a stated outcome of choosing an option. Fields: `text`, `kind`
  (`benefit` | `cost` | `risk`).
- **`DecisionOutcome`** — the engineer's recorded choice. Fields: `decision_id`,
  `chosen_option` (a `name` from the decision's options), `rationale` (markdown, non-empty),
  `decided_at` (timestamp). Invariant: `chosen_option` resolves to an `Option.name` on the
  referenced decision.
- **`VocabularyFlag`** — a soft warning. Fields: `term`, `where` (field + decision id),
  `suggestion` (`register` | `reword`). Not an error; advisory to the engineer.
- **`AdrRecord`** — the persisted ADR (MADR shape) derived from an `OpenDecision` +
  `DecisionOutcome`. Fields: OKF frontmatter (`title`, `type: decision`, `description`,
  `lifecycle: current`), and body sections (context, considered options, outcome,
  consequences). Invariant: append-only once written (supersede, never rewrite).

Then the interfaces over them:

- **`load_open_decisions(repo_root) -> list[OpenDecision]`** — read the repo's open
  decisions from their source location.
- **`render_surface(decisions) -> view`** — produce the derived read-only view (the local
  web UI payload); an empty decision list renders an explicit "no open decisions" state (AC-1.2).
- **`capture(decision_id, chosen_option, rationale, now) -> DecisionOutcome`** — validate
  and build the outcome; raises on an unselected option or empty rationale. Defer is the
  absence of a `capture` call: the decision's `status` stays `open` (AC-2.3).
- **`check_vocabulary(outcome, decision, glossary) -> list[VocabularyFlag]`** — soft-flag
  domain terms absent from the glossary.
- **`persist_adr(outcome, decision, repo_root) -> AdrRecord`** — write the ADR as a
  `decision`-typed OKF record under `knowledge/`; append-only.
- **CLI:** `foundry decide` (prototype) — launches the local surface against the cwd repo.

## Invariants

- The render is **derived read-only**: `render_surface` and `load_open_decisions` never
  write; the sole mutation is `persist_adr` writing a *new* ADR.
- An `AdrRecord` is **append-only** — superseded by a new record, never rewritten (foundry's
  dated-record rule).
- A `DecisionOutcome` cannot be built without a `chosen_option` that resolves to one of the
  decision's `Option.name`s and a non-empty `rationale`.
- Every `OpenDecision` presented has ≥2 options; a decision with fewer is a load error, not
  a one-option card.
- Vocabulary enforcement is **advisory in the prototype** — a `VocabularyFlag` warns, never
  blocks (the hard linter is deferred).
- The ADR lands in the repo's `knowledge/` and parses under `scripts/knowledge.py check`.

## Metrics

- **Loop completion**: the engineer can go open-decision → recorded ADR for a real decision
  in one sitting, no manual file editing. The prototype's pass/fail signal.
- **Round-trip fidelity**: a persisted ADR re-read shows the chosen option + rationale
  intact, and `knowledge.py check` stays clean.
- **Interaction feel** (subjective, the point of a prototype): the engineer's own read on
  whether decision-as-card is clean — captured as feedback, not a number.

## Architecture

```mermaid
flowchart LR
  SRC["repo source:\nopen decisions + glossary"] --> L["load_open_decisions"]
  L --> R["render_surface\n(derived, read-only)"]
  R --> UI["local web surface\n(decision cards)"]
  UI -->|pick + rationale| C["capture → DecisionOutcome"]
  C --> V["check_vocabulary\n(soft flags vs glossary)"]
  V --> P["persist_adr"]
  P --> KB["knowledge/ ADR\n(decision-typed OKF)"]
```

## Class model

```mermaid
classDiagram
  OpenDecision "1" --> "2..*" Option
  Option "1" --> "*" Consequence
  OpenDecision "1" --> "0..1" DecisionOutcome : resolved by
  OpenDecision ..> AdrRecord : sourced from
  DecisionOutcome --> AdrRecord : persisted as
  DecisionOutcome ..> VocabularyFlag : may raise
  class OpenDecision
  class Option
  class Consequence
  class DecisionOutcome
  class AdrRecord
  class VocabularyFlag
```

## Skill dispositions (spec stage)

- `naming-standards` — new glossary terms (**Open decision**, **Option**, **Consequence**,
  **Decision outcome**, **ADR record**) coined with provenance; the tool eats its own
  dog food (its decisions are glossary-wired ADRs). Prior art: MADR, DDD ubiquitous language.
- `modular-structure` — the three bounded contexts are the module seam; Presentation depends
  on Knowledge only through `persist_adr`, not the reverse.
- `design-patterns` — load → render → capture → persist is a pipeline; the derived render is
  a read model over the repo source.
- `performance` — N/A (a local, human-paced tool).

## Advisory design questions (for review)

- **Simplest sufficient**: is a local web view the thinnest playable surface, or would a TUI
  / a generated HTML artifact prove the interaction with less to build?
- **Grounded**: the derived/read-only + decision-as-widget stances cite the 2026-12-02
  research; the agentation-style loop was assessed and rejected there.

## Open questions

```json
{"open_questions": [
  {"topic": "surface", "question": "Where are open decisions authored — a new roadmap/decisions/ folder of pending ADRs, open_questions in a design.md, or a dedicated decisions.md? The prototype needs one source to read."},
  {"topic": "surface", "question": "Final interaction surface: plain local web view (prototype) vs an AG-UI/CopilotKit human-in-the-loop widget vs a generated artifact — decided after playing with the prototype."},
  {"topic": "invariant", "question": "Read-only forever, or a guarded two-way (edit a decision's options in the UI, write back to source)? Research flags two-way's merge/drift hazards."},
  {"topic": "surface", "question": "The concrete ADR↔board-card↔domain-model link: the prototype carries a free-text card_ref; the final design needs a resolvable link so decisions are navigable."},
  {"topic": "feasibility", "question": "Is a hard vocabulary linter (design docs/ADRs may use only glossary terms) worth building on foundry's prose-lint, or does the soft flag suffice? No existing tool does this natively (research open question)."},
  {"topic": "evidence", "question": "MADR depth for a solo dev: full drivers/pros-cons, or a trimmed context/options/outcome? The prototype runs trimmed; playing with it is the evidence."}
]}
```
