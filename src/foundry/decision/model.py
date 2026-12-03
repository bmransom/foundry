"""The decision-ui structs (design.md Public surface, structs-first).

Plain data: an OpenDecision carries Options, each with Consequences; a DecisionOutcome is
the engineer's recorded choice; an AdrRecord is the persisted ADR. Invariants that must
always hold live on the types that own them (validated at construction), not in callers.
"""

from __future__ import annotations

from dataclasses import dataclass, field


class DecisionError(ValueError):
    """A malformed decision source or an invalid outcome."""


@dataclass(frozen=True)
class Consequence:
    text: str
    kind: str  # "benefit" | "cost" | "risk"

    _KINDS = ("benefit", "cost", "risk")

    def __post_init__(self):
        if self.kind not in self._KINDS:
            raise DecisionError(f"consequence kind '{self.kind}' not in {self._KINDS}")


@dataclass(frozen=True)
class Option:
    name: str
    summary: str
    consequences: tuple[Consequence, ...] = ()


@dataclass(frozen=True)
class OpenDecision:
    id: str
    title: str
    context: str
    options: tuple[Option, ...]
    drivers: tuple[str, ...] = ()
    card_ref: str | None = None
    status: str = "open"

    def __post_init__(self):
        if len(self.options) < 2:
            raise DecisionError(
                f"decision '{self.id}' has {len(self.options)} option(s); needs at least 2"
            )
        names = [o.name for o in self.options]
        if len(names) != len(set(names)):
            raise DecisionError(f"decision '{self.id}' has duplicate option names")

    def option(self, name: str) -> Option | None:
        return next((o for o in self.options if o.name == name), None)


@dataclass(frozen=True)
class DecisionOutcome:
    decision_id: str
    chosen_option: str
    rationale: str
    decided_at: str


@dataclass(frozen=True)
class VocabularyFlag:
    term: str
    where: str
    suggestion: str  # "register" | "reword"


@dataclass
class AdrRecord:
    path: str
    frontmatter: dict = field(default_factory=dict)
    body: str = ""
