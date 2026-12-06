Feature: foundry studio reviews a design model
  `foundry studio <feature>` loads `roadmap/specs/<feature>/design-model.toml`, serves the
  review UI on localhost — both views (laid out by Graphviz), the Explorer, the requirements — and persists
  comments anchored to element ids in `design-comments.json` (spec-studio US-1..US-3, US-5).
  This is a process contract for the `foundry studio` entrypoint; `tests/test_studio_server.py`
  runs it over real HTTP.

  @AC-1.1 @AC-1.6 @AC-3.2
  Scenario: The review state carries both views with every clickable element
    Given a repository with the spec-studio design model
    When I serve "foundry studio spec-studio" and fetch the review state
    Then the architecture layout places every component, interaction, and decision id
    And the data-model layout places every entity, field, and relationship id
    And the Explorer holds every story, requirement, and decision

  @AC-2.2 @AC-2.3
  Scenario: A comment on an element persists, then resolves
    Given a repository with the spec-studio design model
    When I post a comment "why a store?" on "component:design-comments.json"
    Then "design-comments.json" holds comment "c1" on that target with status "open"
    When I resolve comment "c1"
    Then "design-comments.json" holds comment "c1" with status "resolved"

  @AC-2.4
  Scenario: A comment on an unknown element is rejected
    Given a repository with the spec-studio design model
    When I post a comment on "entity:Nope"
    Then the request fails with status 400
    And "design-comments.json" holds no comment

  @AC-1.9
  Scenario: A broken model shows its error instead of a blank view
    Given a repository whose design model names an unknown component in an interaction
    When I fetch the review state
    Then the state carries an error naming the file and the dangling component
    And no view is served

  @AC-2.5
  Scenario: A comment whose element disappears is orphaned, not dropped
    Given a stored comment on "entity:Reply"
    When the model no longer declares entity "Reply"
    Then the review state lists that comment flagged orphaned

  @AC-1.2
  Scenario: The views are regenerated from the model
    Given a served model
    When a component is added to design-model.toml
    Then the served architecture view carries it, with nothing drawn by hand

  @AC-5.1 @AC-5.2
  Scenario: Both requirement kinds are served and commentable
    When I fetch the review state
    Then it carries functional and non-functional requirements
    And a comment on either kind is accepted

  @AC-1.10
  Scenario: A missing or too-old Graphviz names how to install it
    Given Graphviz dot is not on the PATH, or is older than 2.42
    When the studio lays out a view
    Then the error names the version it found, if any, and the command that installs Graphviz
