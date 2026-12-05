"""The left-pane table of contents (design.md §Interfaces `toc`): the two views, the
requirements by story then the non-functional ones, and the decisions — every entry anchored
to an element id or a view id."""

from __future__ import annotations

from foundry.studio.model import DesignModel, Section


def toc(m: DesignModel) -> list[Section]:
    stories = tuple(
        Section(f"{s.id} {s.title}", f"story:{s.id}", tuple(
            Section(r.id, f"requirement:{r.id}") for r in m.requirements if r.story == s.id))
        for s in m.stories
    )
    nfrs = tuple(
        Section(f"{r.id} ({r.category})", f"requirement:{r.id}")
        for r in m.requirements if r.kind == "non-functional"
    )
    return [
        Section("Architecture", "view:architecture"),
        Section("Data model", "view:data-model"),
        Section("Requirements", "view:requirements", stories + (
            (Section("Non-functional", "", nfrs),) if nfrs else ())),
        Section("Decisions", "", tuple(
            Section(d.title, f"decision:{d.id}") for d in m.decisions)),
    ]
