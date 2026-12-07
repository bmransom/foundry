"""No inline comment swallows code. Twice an edit appended a comment in front of live code —
`+ [... for f in SPEC_FILES]` in server.py, `count: …,` in page.html — and each dropped a
behavior silently (code review T6). A comment that ends in a comma or holds a comprehension
is code that stopped running."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

STUDIO = Path(__file__).resolve().parents[1] / "src" / "foundry" / "studio"
SWALLOWED_JS = re.compile(r"(?<![:\w])//(?P<comment>[^\n]*),\s*$")  # `//` not in a URL, ending in a comma
SWALLOWED_PY = re.compile(r"#(?P<comment>[^\n]*\[[^\]\n]* for [^\]\n]* in [^\]\n]*\][^\n]*)$")  # a comprehension


def swallowed(path: Path) -> list[str]:
    rx = SWALLOWED_JS if path.suffix == ".html" else SWALLOWED_PY
    return [f"{path.name}:{n}: {line.strip()[:100]}" for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
            if rx.search(line)]


@pytest.mark.parametrize("path", sorted(STUDIO.glob("*.py")) + [STUDIO / "page.html"], ids=lambda p: p.name)
def test_no_inline_comment_swallows_code(path):
    assert swallowed(path) == []


@pytest.mark.parametrize("line,rx", [
    ('        files = sorted(x.rglob("*.feature"))  # as punch.scenario_tags reads them + [self.dir / f for f in SPEC_FILES]', SWALLOWED_PY),
    ('    icon: element ? iconKind(it.id) : null,  // a folder below the top level count: element ? counts[it.id] : null,', SWALLOWED_JS),
])
def test_the_check_catches_both_regressions_it_was_written_for(line, rx):
    assert rx.search(line)
