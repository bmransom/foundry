"""The spec-studio structs (design.md §Public surface) — the design model is the spine.

Plain frozen data. `load_model` (load.py) owns validation across structs; a struct owns only
what it can check alone. Every model element has one element id — `<kind>:<ref>` — shared
by its SVG node, its comment anchor (`TargetRef`), and its TOC entry.
"""

from __future__ import annotations

from dataclasses import dataclass

TARGET_KINDS = (
    "story", "requirement", "component", "interaction",
    "entity", "field", "relationship", "decision",
)


class ModelError(ValueError):
    """A `design-model.toml` violation; the message names the file and every element at fault."""


@dataclass(frozen=True)
class Story:
    id: str
    title: str


@dataclass(frozen=True)
class Requirement:
    id: str
    kind: str  # functional | non-functional
    statement: str
    story: str | None = None  # functional only
    category: str | None = None  # non-functional only


@dataclass(frozen=True)
class Interaction:
    from_component: str
    to_component: str
    label: str


@dataclass(frozen=True)
class Component:
    name: str
    kind: str  # service | module | store | external
    summary: str
    interactions: tuple[Interaction, ...] = ()
    context: str | None = None  # bounded context; groups the node in its view


@dataclass(frozen=True)
class Field:
    name: str
    type: str
    optional: bool = False


@dataclass(frozen=True)
class Relationship:
    from_entity: str
    to_entity: str
    kind: str  # has-one | has-many | references
    label: str


@dataclass(frozen=True)
class Entity:
    name: str
    summary: str
    fields: tuple[Field, ...] = ()
    relationships: tuple[Relationship, ...] = ()
    context: str | None = None  # bounded context; groups the node in its view


@dataclass(frozen=True)
class Decision:
    id: str
    title: str
    status: str  # open | accepted | superseded
    affects: tuple[str, ...] = ()
    adr_ref: str | None = None


@dataclass(frozen=True)
class DesignModel:
    feature: str
    title: str
    summary: str
    stories: tuple[Story, ...] = ()
    requirements: tuple[Requirement, ...] = ()
    components: tuple[Component, ...] = ()
    entities: tuple[Entity, ...] = ()
    decisions: tuple[Decision, ...] = ()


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


@dataclass(frozen=True)
class Section:
    title: str
    anchor: str  # an element id, `view:<kind>`, or "" for a grouping heading
    children: tuple[Section, ...] = ()


@dataclass(frozen=True)
class Diagram:
    kind: str  # architecture | data-model
    dot: str
    svg: str
