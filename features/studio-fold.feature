Feature: Fold a merged feature into the system model
  The fold log records each merged feature and the checksums it was folded with; the system
  model is the snapshot plus every fold, in order (design.md §Folding).

  @AC-10.1
  Scenario: Folding records the feature, the day, and both checksums
    Given a feature delta that loads against the system model
    When the engineer runs foundry studio <feature> --fold
    Then folds.toml beside the snapshot gains an entry with the feature, the UTC day, the
      checksum of the feature's structure, and the checksum of the system it was checked against
    And the command prints folded <feature> on <day>: <checksum>

  @AC-10.2
  Scenario: A later feature builds on what a fold added
    Given a folded feature that added a component
    When a later feature touches that component
    Then the later feature loads, and redefining the component instead is rejected
    And the folds apply in the order the log lists them

  @AC-10.3
  Scenario: A folded feature still loads against the system before its fold
    Given a folded feature
    When the engineer opens it in the studio
    Then its own elements are still new, and its generated blocks do not drift

  @AC-10.4
  Scenario: A structural edit after the fold is caught
    Given a folded feature
    When an element it added is renamed, or the snapshot's structure changes
    Then loading fails, naming the fold and its day, or the snapshot
    And a prose edit to either still loads

  @AC-10.5
  Scenario: A fold the tool cannot record changes nothing
    Given a feature with no base, a feature that does not load, or a folded feature that is not the last fold
    When the engineer runs foundry studio <feature> --fold
    Then the tool exits 2 with the reason, and folds.toml is unchanged

  @AC-10.6
  Scenario: The status bar shows the fold date
    Given a folded feature open in the studio
    Then the status bar shows the day it was folded

  @AC-10.7
  Scenario: Refolding the last fold re-records it
    Given the last fold's feature, edited structurally or rebased onto a newer fold
    When the engineer runs foundry studio <feature> --fold again
    Then its entry is re-recorded against the system model before it, with the refold's day

  @AC-10.11
  Scenario: A Done roadmap card's feature must be folded
    Given a Done roadmap card whose Spec names a feature delta
    When its feature is missing from the fold log
    Then foundry gate fails, naming the card
