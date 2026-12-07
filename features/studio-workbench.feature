Feature: spec-studio works like a design IDE
  The studio is a workbench for a Principal Engineer designing a feature: every element has a
  definition one keystroke away, and every impacted element says why (spec-studio US-8).
  A process contract for the studio's locator and state; runners: tests/test_studio_locate.py
  and tests/test_studio_server.py.

  @AC-8.4
  Scenario: Go to definition resolves an element to the line that declares it
    Given a feature model that is a delta on a system model
    When the studio locates "component:reporter" and "component:core"
    Then "reporter" resolves to its line in the feature model and "core" to its line in the system model
    And the studio serves the source of those two files and no other file

  @AC-8.5
  Scenario: An impacted element carries its dependency path to the change
    Given a feature that modifies "core", which "cli" calls and "user" runs
    When the studio computes impact
    Then "user" carries the path user, cli, core
