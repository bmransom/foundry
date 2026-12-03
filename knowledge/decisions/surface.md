---
title: "Prototype surface for foundry decide"
type: decision
description: "Decision: Prototype surface for foundry decide — chose Local web view."
lifecycle: current
---

# Prototype surface for foundry decide

**Status:** accepted (2026-12-02T18:00:00Z) · card: decision-ui

## Context

The prototype needs a surface to present decision cards and collect a choice. The 2026-12-02
research weighed a local web view, a generated HTML artifact, and a TUI.

## Considered options

- **Local web view** — A one-command local server rendering decision cards with real pick/submit widgets.
  - benefit: truest test of the card interaction
  - cost: a bit more to build than a TUI
- **Generated HTML artifact** — A self-contained HTML file opened in the browser; choices export back to the CLI.
  - benefit: no server
  - risk: clunkier round-trip
- **TUI** — A terminal UI in the CLI.
  - benefit: fastest to build
  - cost: weakest at conveying options and consequences

## Outcome

Chose **Local web view**.

The point of the prototype is to judge whether decision-as-card is clean; a real web view with pick/submit is the truest test, and it is still one command.

## Consequences

- benefit: truest test of the card interaction
- cost: a bit more to build than a TUI
