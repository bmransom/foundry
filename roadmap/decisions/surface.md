---
id: surface
title: Prototype surface for foundry decide
status: decided
card_ref: decision-ui
---

## Context
The prototype needs a surface to present decision cards and collect a choice. The 2026-12-02
research weighed a local web view, a generated HTML artifact, and a TUI.

## Drivers
- truest test of whether decision-as-card feels clean
- lowest friction to build and run

## Options

### Local web view
A one-command local server rendering decision cards with real pick/submit widgets.
- benefit: truest test of the card interaction
- cost: a bit more to build than a TUI

### Generated HTML artifact
A self-contained HTML file opened in the browser; choices export back to the CLI.
- benefit: no server
- risk: clunkier round-trip

### TUI
A terminal UI in the CLI.
- benefit: fastest to build
- cost: weakest at conveying options and consequences
