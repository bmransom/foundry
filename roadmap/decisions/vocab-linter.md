---
id: vocab-linter
title: Hard vocabulary linter, or a soft flag?
status: open
card_ref: decision-ui
---

## Context
Decisions should use the glossary's canonical terms. The prototype soft-flags a term absent
from the glossary. The final tool could make it a hard gate on foundry's prose-lint. Research
found no existing tool does glossary-vocabulary linting natively.

## Drivers
- keeping decisions in the ubiquitous language
- not blocking the engineer mid-decision

## Options

### Soft flag
Warn on an unregistered term; the engineer coins-and-registers or rewords.
- benefit: never blocks a decision
- cost: an undefined term can still slip through

### Hard linter
A gate check: an ADR using an unregistered term fails `foundry gate`.
- benefit: the glossary contract is enforced, novel capability
- risk: friction if the glossary lags the design
