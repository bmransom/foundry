"""The name check (spec-studio AC-7.7): a name should say what it means.

Every name is split into words — at case changes, digits, and punctuation — and each word
is judged: a known abbreviation gets its spelling (`ts` → timestamp); a word of three
letters or fewer with no vowel (a final `y` counts: by, try) is "not a word". A word the glossary defines, or one on the
short allowlist of terms every engineer reads fluently, is never flagged.
"""

from __future__ import annotations

import re
from pathlib import Path

ABBREVIATIONS = {
    "ts": "timestamp", "cfg": "config", "conf": "config", "ctx": "context", "msg": "message",
    "mgr": "manager", "svc": "service", "idx": "index", "cnt": "count", "num": "number",
    "tmp": "temporary", "req": "request", "resp": "response", "res": "result",
    "impl": "implementation", "val": "value", "var": "variable", "attr": "attribute",
    "elem": "element", "evt": "event", "obj": "object", "pkg": "package", "ptr": "pointer",
    "buf": "buffer", "btn": "button", "usr": "user", "pwd": "password", "db": "database",
    "src": "source", "dst": "destination", "fn": "function", "cb": "callback",
    "fmt": "format", "cmd": "command", "dir": "directory", "doc": "document", "env": "environment",
}
ALLOWED = frozenset({
    "id", "ids", "url", "uri", "api", "cli", "ui", "io", "ok", "json", "toml", "html", "svg",
    "css", "sql", "http", "md", "dot", "adr",
})
_WORDS = re.compile(r"[A-Z]+(?=[A-Z][a-z])|[A-Z]?[a-z]+|[A-Z]+|\d+")
_TERM_ROW = re.compile(r"^\|\s*\*\*(.+?)\*\*")


def words(name: str) -> list[str]:
    return [w.lower() for w in _WORDS.findall(name)]


def obscure_words(name: str, allowed: set[str] | frozenset[str] = frozenset()) -> list[tuple[str, str | None]]:
    """(word, suggested spelling or None) for each word in `name` a reader must decode."""
    out = []
    for w in words(name):
        if w in ALLOWED or w in allowed or w.isdigit():
            continue
        if w in ABBREVIATIONS:
            out.append((w, ABBREVIATIONS[w]))
        elif len(w) <= 3 and not any(c in "aeiou" for c in w) and not w.endswith("y"):  # by, my, try
            out.append((w, None))
    return out


def glossary_words(repo_root: Path | str) -> set[str]:
    """Every word of every `| **Term** |` row in knowledge/glossary.md."""
    try:
        text = (Path(repo_root) / "knowledge" / "glossary.md").read_text(encoding="utf-8")
    except OSError:
        return set()
    out: set[str] = set()
    for line in text.splitlines():
        m = _TERM_ROW.match(line)
        if m:
            out.update(words(m.group(1)))
    return out


def glossary_terms(repo_root: Path | str) -> set[str]:
    """Every `| **Term** |` row's term in knowledge/glossary.md, lowercased."""
    try:
        text = (Path(repo_root) / "knowledge" / "glossary.md").read_text(encoding="utf-8")
    except OSError:
        return set()
    return {m.group(1).strip().lower() for line in text.splitlines() if (m := _TERM_ROW.match(line))}


def reason(word: str, spelling: str | None) -> str:
    return f"'{word}' abbreviates '{spelling}'; spell it out" if spelling else f"'{word}' is not a word; spell it out"
