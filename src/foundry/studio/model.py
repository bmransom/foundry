"""The spec-studio structs (design.md §Public surface) — the design model is the spine.

Plain frozen dataclasses, and the one schema: each authored struct's fields carry the TOML
key they read (`toml(key=...)`), whether the parent table supplies them (`owner=True`), and
whether they are names (`name=True`: non-empty, no whitespace). `schema.py` reads these to
load `design-model.toml` and to emit its JSON Schema; `load.py` adds the rules that span
structs. Every model element has one element id — `<kind>:<ref>` — shared by its drawn
element, its comment anchor (`TargetRef`), and its Explorer entry.
"""

from __future__ import annotations

import dataclasses
from dataclasses import dataclass
from datetime import date
from typing import Literal

TARGET_KINDS = (
    "story", "requirement", "component", "interaction",
    "entity", "field", "relationship", "decision",
)

RequirementKind = Literal["functional", "non-functional"]
NfrCategory = Literal["performance", "security", "reliability", "operability", "maintainability", "cost", "usability"]
ComponentKind = Literal["service", "module", "store", "external"]
RelationshipKind = Literal["has-one", "has-many", "references", "depends-on"]
DecisionStatus = Literal["open", "accepted", "superseded"]
TouchChange = Literal["modify", "use", "remove"]


class ModelError(ValueError):
    """A `design-model.toml` violation; the message names the file and every element at fault."""


def toml(default=dataclasses.MISSING, *, key: str | None = None, owner: bool = False, name: bool = False,
         pattern: str | None = None, hint: str | None = None, doc: str | None = None, derived: bool = False):
    """A dataclass field with its schema: TOML `key` (default: the field name), `owner`
    (supplied by the parent table, never authored), `name` (non-empty, no whitespace),
    `pattern` (a regex the value matches; `hint` names it in errors), `doc` (for editors),
    `derived` (filled by the loader, never authored)."""
    meta = {"key": key, "owner": owner, "name": name, "pattern": pattern, "hint": hint, "doc": doc,
            "derived": derived}
    return dataclasses.field(default=default, metadata=meta)


@dataclass(frozen=True)
class Story:
    """A user story; its acceptance criteria are the functional requirements naming it."""
    id: str = toml(name=True, pattern=r"^US-\d+$", hint="US-<n>")
    title: str = toml()
    summary: str | None = toml(None, doc="the story's why, in a sentence or two; generated under its heading")


@dataclass(frozen=True)
class Requirement:
    """A functional requirement (EARS, under a story) or a non-functional one (with a category)."""
    id: str = toml(name=True)
    kind: RequirementKind = toml()
    statement: str = toml(doc="EARS for a functional requirement: WHEN/WHILE/IF/WHERE/THE … SHALL …")
    story: str | None = toml(None, doc="functional only: the story id")
    category: NfrCategory | None = toml(None, doc="non-functional only")
    title: str | None = toml(None, doc="non-functional: its short name, set in bold when generated")
    touches: tuple[str, ...] = toml((), doc="element ids this criterion changes; in a feature, inside its focus set")


@dataclass(frozen=True)
class Interaction:
    """A directed architecture edge from its parent component."""
    from_component: str = toml(owner=True)
    to_component: str = toml(key="to", doc="the component this one calls or writes")
    label: str = toml()


@dataclass(frozen=True)
class Component:
    """An architecture node."""
    name: str = toml(name=True)
    kind: ComponentKind = toml()
    summary: str = toml()
    interactions: tuple[Interaction, ...] = toml((), key="interaction")
    context: str | None = toml(None, doc="bounded context; groups the node in its view")


@dataclass(frozen=True)
class Field:
    """One entity field, shown as a row of its entity's design card."""
    name: str = toml(name=True)
    type: str = toml(doc="free text, e.g. list[Story]")
    optional: bool = toml(False)


@dataclass(frozen=True)
class Relationship:
    """A directed data-model edge from its parent entity."""
    from_entity: str = toml(owner=True)
    to_entity: str = toml(key="to", doc="the entity this one owns or references")
    kind: RelationshipKind = toml()
    label: str = toml(name=True, doc="unique within the entity; a field name starts the edge at that row")


@dataclass(frozen=True)
class Entity:
    """A data-model node."""
    name: str = toml(name=True)
    summary: str = toml()
    fields: tuple[Field, ...] = toml(())
    relationships: tuple[Relationship, ...] = toml((), key="relationship")
    context: str | None = toml(None, doc="bounded context; groups the node in its view")


@dataclass(frozen=True)
class DecisionOption:
    """One way to settle a decision."""
    name: str = toml(name=True, doc="a short slug, e.g. follow-up-card")
    summary: str = toml(doc="what choosing it means, in a sentence")
    tradeoffs: str | None = toml(None, doc="what it costs or risks")


@dataclass(frozen=True)
class Decision:
    """A design decision, shown on every design card it affects; an open one carries its question
    and options so the engineer can choose in the studio."""
    id: str = toml(name=True)
    title: str = toml()
    status: DecisionStatus = toml()
    affects: tuple[str, ...] = toml((), doc="element ids of the design cards it affects: components, entities, fields")
    adr_ref: str | None = toml(None, doc="path of an ADR")
    question: str | None = toml(None, doc="what needs deciding, as a question")
    context: str | None = toml(None, doc="why it needs deciding now")
    options: tuple[DecisionOption, ...] = toml((), key="option")
    recommended: str | None = toml(None, doc="the agent's recommended option (its name)")
    chosen: str | None = toml(None, doc="the option the engineer chose (its name)")


@dataclass(frozen=True)
class Touch:
    """An existing system element a feature modifies, relies on, or removes, named by element id."""
    id: str = toml(name=True, doc="an element id in the base system model, e.g. component:cli")
    change: TouchChange = toml()
    note: str | None = toml(None, doc="what changes, in a sentence")
    interactions: tuple[Interaction, ...] = toml((), key="interaction",
                                                doc="new edges from the touched component (components only)")


@dataclass(frozen=True)
class DesignModel:
    """A feature's design model: the single source its views and spec derive from."""
    feature: str = toml(doc="the spec directory name")
    title: str = toml()
    summary: str = toml()
    stories: tuple[Story, ...] = toml((), key="story")
    requirements: tuple[Requirement, ...] = toml((), key="requirement")
    components: tuple[Component, ...] = toml((), key="component")
    entities: tuple[Entity, ...] = toml((), key="entity")
    decisions: tuple[Decision, ...] = toml((), key="decision")
    base: str | None = toml(None, doc="path of the system model this feature is a delta on, relative to this file")
    touches: tuple[Touch, ...] = toml((), key="touch")
    system: DesignModel | None = toml(None, derived=True)  # the loaded base, for a delta


@dataclass(frozen=True)
class Fold:
    """One entry of the fold log (`folds.toml` beside the snapshot): a merged feature the
    system model now includes, trusted by its checksums (design.md §Folding)."""
    feature: str  # its roadmap/specs/ directory name, unique in the log
    folded_on: date  # the UTC day of the fold
    checksum: str  # the checksum of the feature's structure
    parent: str  # the checksum of the system model's structure before the fold


@dataclass(frozen=True)
class TargetRef:
    kind: str
    ref: str

    def __str__(self) -> str:
        return f"{self.kind}:{self.ref}"

    @classmethod
    def parse(cls, element_id: str) -> TargetRef:
        kind, sep, ref = element_id.partition(":")
        if not sep or not ref:
            raise ModelError(f"'{element_id}' is not an element id (<kind>:<ref>)")
        if kind not in TARGET_KINDS:
            raise ModelError(f"'{element_id}': unknown element kind '{kind}'")
        return cls(kind, ref)


@dataclass(frozen=True)
class Reply:
    author: str  # engineer | agent
    body: str
    created_at: str


@dataclass(frozen=True)
class Comment:
    id: str
    target: TargetRef
    body: str
    status: str  # open | resolved
    created_at: str
    thread: tuple[Reply, ...] = ()
    author: str = "engineer"  # who opened the thread (W3C Web Annotation's creator)
