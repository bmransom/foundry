Feature: Generate the spec from the design model
  The model is the single source for the blocks it owns; everything else in a spec file is
  hand-written and kept.

  @AC-4.1 @AC-4.5
  Scenario: Generating writes the spec files from the model
    Given a feature with a design model and no spec files
    When the engineer runs foundry studio <feature> --generate
    Then requirements.md, design.md, and tasks.md exist, each with the status header
    And requirements.md lists every story with its criteria, and every non-functional requirement
    And design.md carries the component and class diagrams the model implies

  @AC-4.2
  Scenario: Generating reports banned filler in the text it generated
    Given a criterion whose statement holds a phrase the prose linter bans
    When the engineer runs foundry studio <feature> --generate
    Then it names the file, the block, and the phrase, and exits 1

  @AC-4.3
  Scenario: Regenerating keeps the hand-written sections
    Given a generated spec with a hand-written Invariants section
    When a criterion's statement changes in the model and the engineer regenerates
    Then the requirements block shows the new statement
    And every line outside the generated blocks is unchanged

  @AC-4.4 @AC-4.6
  Scenario: A generated block that drifts from the model is reported
    Given a generated spec
    When the model changes and nobody regenerates
    Then the punch list lists the block as out of date, at its marker's path:line
    And foundry gate fails, naming the block

  @AC-4.7
  Scenario: The schema command prints the model's JSON Schema
    When the engineer runs foundry studio --schema
    Then it prints the JSON Schema of design-model.toml, the same one editors validate against
