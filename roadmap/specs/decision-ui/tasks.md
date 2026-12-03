> **Status:** In progress (2026-12-02) — tracked on the [board](../../ROADMAP.md).

# decision-ui — tasks (prototype)

Waves are ordered; tasks within a wave are independent. Each task is TDD (its test lands
red first) and names the gate that proves it. The goal is a **playable prototype**, not the
production tool — build the thinnest slice that exercises open-decision → recorded ADR.

## Wave 0 — settle the one blocker

- **T0** Resolve open-question #1 (where open decisions are authored) — pick the source the
  prototype reads: a `roadmap/decisions/` folder of pending-ADR markdown is the default.
  Write 2-3 sample open decisions for the foundry repo to play against. *Gate: a human
  decision recorded in the spec; sample files parse.*

## Wave 1 — the decision model + loader

- **T1** The structs (`OpenDecision`, `Option`, `Consequence`, `DecisionOutcome`,
  `VocabularyFlag`, `AdrRecord`) and `load_open_decisions` — read the Wave-0 source into
  typed decisions; a <2-option decision is a load error. *Gate: `uv run pytest` — loads the
  samples, rejects a malformed/one-option decision.*

## Wave 2 — capture + persist (the logic, headless)

- **T2** `capture` + `check_vocabulary` + `persist_adr`: build a validated `DecisionOutcome`
  (reject unselected option / empty rationale), soft-flag non-glossary terms, write the
  MADR-shaped `decision`-typed OKF ADR append-only. *Gate: `uv run pytest` — outcome
  round-trips; the ADR passes `scripts/knowledge.py check`; a non-glossary term flags.*

## Wave 3 — the playable surface

- **T3** `foundry decide`: load → `render_surface` → a local web view of decision cards
  (context, options, consequences) → pick + rationale posts back → capture/persist. Derived
  read-only; one command; no external service. A feature-file Scenario drives the loop
  through the real CLI entrypoint. *Gate: `uv run foundry gate`; the Scenario is green.*

## Wave 4 — close

- **T4** Knowledge: glossary terms (Open decision, Option, Consequence, Decision outcome,
  ADR record) with provenance; `log.md`; board row. Dog-food: record this prototype's own
  "web view vs TUI vs artifact" choice as the first ADR through the tool. *Gate: `uv run
  foundry gate`.*
- **T5** Fresh-context `code-review`; apply findings. Then **play with it** and capture
  feedback against the open questions before any final-design work. *Gate: `CODE_REVIEW:
  PASS`; the engineer's playtest notes recorded.*
