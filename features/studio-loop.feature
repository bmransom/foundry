Feature: spec-studio keeps the engineer and the agent in one loop
  Every review action lands, with its actor, in the feature's event log
  (`.foundry/studio/<feature>/events.jsonl`); an agent listens with
  `foundry studio <feature> --wait` and answers with `--reply`, and the studio shows whether
  anyone is listening (spec-studio US-9). A process contract for the log, the CLI, and the
  server; runners: tests/test_studio_events.py and tests/test_studio_server.py.

  @AC-9.1
  Scenario: Each review action appends one event with its actor
    Given a feature with a design model
    When the engineer posts a comment, the agent replies, and the engineer resolves it
    Then the event log holds comment.posted by the engineer, comment.replied by the agent, and comment.resolved by the engineer

  @AC-9.2 @AC-9.6
  Scenario: The studio logs reloads and punch-list changes
    Given the studio serving a feature
    When it first loads the model
    Then the event log holds model.reloaded and problems.changed by the studio

  @AC-9.3
  Scenario: A settled selection is logged; anything else from the page is refused
    Given the studio serving a feature
    When the page reports "selected" on "entity:User"
    Then the event log holds it, by the engineer
    And a selection of an unknown element, or any other event, is refused

  @AC-9.4
  Scenario: The agent listens, and the studio shows it
    Given no agent heartbeat
    Then the studio reports no agent listening
    When an agent waits with "foundry studio demo --wait"
    Then the heartbeat is fresh and the studio reports an agent listening
    And the wait returns when the engineer comments, not when the agent replies

  @AC-9.7
  Scenario: Every engineer comment action wakes a listening agent
    Given an agent waiting with foundry studio --wait
    When the engineer posts, replies to, or reopens a comment
    Then the wait returns at once with that event

  @AC-9.8
  Scenario: The Activity panel shows the event log
    Given the engineer posted a comment on component:core
    When the engineer opens the Activity panel
    Then it lists the comment.posted event with its actor and its target
