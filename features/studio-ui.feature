Feature: The studio's page behaves like a design IDE
  The behaviors only a browser shows. `tests/test_studio_browser.py` drives the page with
  Playwright against a throwaway copy of a model; CI installs Chromium.

  @AC-8.1
  Scenario: The workbench lays out every region
    When the engineer opens the studio
    Then the activity bar, side bar, tabs, breadcrumbs, Inspector, bottom panel, and status bar are visible

  @AC-8.2
  Scenario: The palette finds an element by fuzzy name
    When the engineer presses Cmd+K and types "rendr"
    Then the palette's first hit is "renderer", and Enter selects it

  @AC-8.3
  Scenario: Selecting an element fills the Inspector
    When the engineer selects the renderer design card
    Then the Inspector shows its definition, what it depends on, what uses it, its decisions, and its comments

  @AC-8.7
  Scenario: The definition links to the same line in the editor
    When the engineer selects the renderer design card
    Then the Inspector links to vscode://file/ at the renderer's definition line

  @AC-8.6
  Scenario: The Explorer decorates each element with its change
    Given the spec-studio delta on the system model
    Then foundry-studio is decorated A and cli M in the Explorer

  @AC-1.3
  Scenario: Dragging a design card moves it with its edges
    When the engineer drags the renderer design card 120 px right and 80 px down
    Then the design card moves by that much and its edge to dot is redrawn

  @AC-1.5
  Scenario: A dragged design card stays where it was left
    Given the engineer dragged the renderer design card
    When the engineer reopens the studio in the same browser
    Then the design card is where it was left

  @AC-1.4
  Scenario: Double-clicking a design card zooms to fit it
    Given the whole board fits the canvas
    When the engineer double-clicks the renderer design card
    Then the zoom changes and the design card sits inside the canvas

  @AC-6.10
  Scenario: Selecting one copy of a decision highlights every copy
    Given decision "report-format" shows on the reporter and core design cards
    When the engineer clicks the copy on one design card
    Then every copy is highlighted

  @AC-7.4 @AC-7.11 @AC-7.13
  Scenario: N moves the canvas to the next problem
    When the engineer presses N
    Then the first problem is current and its element is selected
    And its row shows the source path:line

  @AC-3.1
  Scenario: The comments view lists every comment with its status
    Given one open comment and one resolved comment
    When the engineer opens the Comments view and shows all
    Then both threads are listed, each marked open or resolved

  @AC-9.5
  Scenario: A thread awaiting the agent is marked until the agent replies
    Given the engineer's comment has no reply
    Then its thread is marked as waiting for the agent
    And the mark clears once the agent replies
    And a thread the agent opened is not marked

  @AC-1.7
  Scenario: Double-clicking a bounded-context group zooms to fit it
    Given the whole board fits the canvas
    When the engineer double-clicks a bounded-context group's label
    Then the zoom changes to fit the group

  @AC-3.3
  Scenario: Cmd+B hides the side bar
    When the engineer presses Cmd+B
    Then the side bar hides, and Cmd+B brings it back

  @AC-6.4
  Scenario: The scope toggle switches between Focus and System
    Given the spec-studio delta on the system model
    When the engineer switches to the System scope
    Then the ledger, which the feature does not reach, is drawn
    And switching back to the Focus scope hides it

  @AC-2.1
  Scenario: Selecting an element offers a comment composer anchored to it
    When the engineer selects the renderer design card and presses Enter
    Then the composer is focused, and the posted comment targets component:renderer

  @AC-1.8
  Scenario: Reset returns a dragged design card to its laid-out place
    Given the engineer dragged the renderer design card
    When the engineer resets the layout
    Then the design card is back where the layout put it

  @AC-8.8
  Scenario: The Changes view lists what the feature changes and puts at risk
    Given a feature delta that adds, modifies, uses, and impacts elements
    When the engineer opens the Changes view
    Then it lists the Added, Modified, Uses, and Impact groups, in that order, each with its elements
