Feature: spec-studio focuses on a feature and says what is left
  A feature's design model is a delta on the system model
  (`knowledge/architecture/design-model.toml`), linked by element id; the studio derives the
  feature's focus and its punch list (spec-studio US-6, US-7). A process contract for the
  studio's loader, layout, and `foundry studio --check`; runners: tests/test_studio_delta.py,
  tests/test_studio_render.py, tests/test_studio_punch.py.

  @AC-6.1
  Scenario: A touch that does not resolve fails the load
    Given a feature model whose touch names "component:nope"
    When the studio loads it
    Then the load fails naming the touch and the system model

  @AC-6.2
  Scenario: A feature may not redefine a system element
    Given a feature model that defines component "core", which the system model already has
    When the studio loads it
    Then the load fails and points to a touch instead

  @AC-6.3 @AC-6.9
  Scenario: The Focus scope keeps the changes, their impact, and their context
    Given a feature that adds "reporter" and modifies "core"
    When the studio lays out the Focus scope
    Then "reporter" and "core" are changes, "cli" and "user" are impact, "store" is context
    And "other" is hidden

  @AC-6.4
  Scenario: The System scope keeps everything and marks the feature
    Given a feature that adds "reporter" and modifies "core"
    When the studio lays out the System scope
    Then every component is placed and "other" carries no tier

  @AC-6.5
  Scenario: A requirement may only touch what the feature focuses on
    Given a requirement that touches "component:cli", outside the feature's focus set
    When the studio loads the model
    Then the load fails naming the requirement and the id

  @AC-6.6
  Scenario: A decision shows on every design card it affects
    Given decision "report-format" affects "component:reporter" and "component:core"
    When the studio lays out the architecture view
    Then both design cards carry the decision as a row

  @AC-6.7 @AC-6.8
  Scenario: A decision's affects must resolve and stay inside the focus
    Given a decision that affects "component:other", outside the feature's focus set
    When the studio loads the model
    Then the load fails naming the decision and the id

  @AC-7.1
  Scenario: The punch list orders decisions, comments, then unchecked criteria
    Given an open decision, an open comment, and two criteria no Scenario checks
    When the studio derives the punch list
    Then it lists the decision, then the comment, then the traced criterion before the untraced one

  @AC-7.2
  Scenario: A tagged Scenario checks its criterion
    Given a Scenario tagged "@AC-1.2"
    When the studio derives the punch list
    Then "AC-1.2" is not on it and its evidence is the Scenario's path and line

  @AC-7.3 @AC-7.5 @AC-7.6 @AC-7.12
  Scenario: foundry studio --check prints the list and exits non-zero until ready
    Given a feature with one open decision and two unchecked criteria
    When I run "foundry studio demo --check"
    Then it prints "demo: 3 left" grouped by kind with path:line locations and exits 1
    When the decision is accepted and every criterion is tagged
    Then it prints "demo: ready" and exits 0

  @AC-7.7
  Scenario: An obscure name the feature defines is on the punch list
    Given a feature that defines a component named "rpt-mgr"
    When the studio derives the punch list
    Then it lists "rpt" as not a word and "mgr" as abbreviating "manager", each at the name's path:line
    And a word the glossary defines is never flagged

  @AC-7.8
  Scenario: An open decision shows what needs deciding
    Given a feature with an open decision that has a question, context, and two options
    When the engineer selects the decision
    Then the Inspector shows the question, the context, each option with its trade-offs, and which one the agent recommends

  @AC-7.9 @AC-7.10
  Scenario: Choosing an option posts it and wakes the agent
    Given an agent listening with foundry studio --wait
    When the engineer chooses an option on an open decision
    Then the choice is posted in the decision's thread
    And a decision.chosen event wakes the agent to record it in the model

  @AC-6.11
  Scenario: Touching the same element twice is rejected
    Given a feature model with two touches of component:core
    When the model loads
    Then it is rejected, naming the touch, since the second would overwrite the first's change
