---
id: two-way-sync
title: Read-only forever, or a guarded two-way edit?
status: open
card_ref: decision-ui
---

## Context
The prototype renders the design derived read-only and writes only the decision outcome.
The final tool could let the engineer edit a decision's options in the UI and write back to
source. The 2026-12-02 research flags two-way sync's merge and drift hazards.

## Drivers
- keeping the UI faithful to the local system
- how much editing power the engineer wants in the UI

## Options

### Derived read-only
The UI only renders source and writes new ADRs; edits happen in the repo.
- benefit: cannot drift — the view is generated from source
- benefit: matches foundry's docs-sync model
- cost: editing a decision means leaving the UI for the editor

### Guarded two-way
Edit options/decisions in the UI, write back to the markdown source with a diff preview.
- benefit: edit without leaving the tool
- cost: round-trip serialization to maintain
- risk: merge conflicts and silent drift the research warns about
