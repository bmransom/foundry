"""The left-pane table of contents (design.md §Interfaces `toc`): requirements by story, then
the non-functional requirements, the two views, and the decisions — every entry anchored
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
        Section("Requirements", "view:requirements", stories + (
            (Section("Non-functional", "", nfrs),) if nfrs else ())),
        Section("Architecture", "view:architecture"),
        Section("Data model", "view:data-model"),
        Section("Decisions", "", tuple(
            Section(f"{d.title} [{d.status}]", f"decision:{d.id}") for d in m.decisions)),
    ]
