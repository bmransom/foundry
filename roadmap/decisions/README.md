# Open decisions

Pending architectural decisions, one markdown file per decision, read by
`foundry decide`. Format (MADR-shaped):

```markdown
---
id: <slug>
title: <one line>
status: open
card_ref: <board card id, optional>
---

## Context
Why this decision is needed (markdown).

## Drivers
- a decision driver
- another

## Options

### <option name>
One-line summary of the option.
- benefit: a good consequence
- cost: a price paid
- risk: something that might go wrong
```

A made decision lands as a `decision`-typed ADR in `knowledge/`; this file is then
retired or marked superseded. At least two options per decision.
