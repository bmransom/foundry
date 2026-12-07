"""The fold (design.md §Folding, spec-studio US-10): a merged feature becomes part of the
system model by an entry in the fold log, never by copying its elements.

The system model is the snapshot plus every fold's step, in order — an event-sourced
projection. Each `Fold` records two checksums: the feature's structure and the system's
structure before it (its parent, as a Git commit records its parent). A derivation trusts a
fold whose checksums match, as Flyway trusts an applied migration, so deriving never re-runs a
folded feature's cross-struct checks; the full checks run when a feature folds and whenever it
loads itself.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import os
import re
import tomllib
from datetime import date, datetime, timezone
from pathlib import Path

from foundry.studio.load import load_model, overlay, parse_model
from foundry.studio.model import DesignModel, Fold, ModelError

FOLD_LOG = "folds.toml"
MODEL_FILE = "design-model.toml"
HEADER = (
    "# The fold log (spec-studio US-10): each feature folded into the system model, in order.\n"
    "# The system model is the snapshot beside this file plus every fold. Written by\n"
    "# `foundry studio <feature> --fold`; never edit an entry by hand.\n"
)
_KEYS = ("feature", "folded_on", "checksum", "parent")
_CHECKSUM = re.compile(r"^sha256:[0-9a-f]{64}$")
_CACHE: dict[tuple, DesignModel] = {}


def _today() -> date:
    return datetime.now(timezone.utc).date()


def _is_name(value: object) -> bool:
    """A plain directory name: no separator, no whitespace, not `.` or `..`."""
    return isinstance(value, str) and bool(re.fullmatch(r"[^/\\\s\"]+", value)) and value not in (".", "..")


# ── the structure and its checksum ────────────────────────────────────────────

def canonical(value: object) -> bytes:
    """Canonical JSON (RFC 8785 for the strings, booleans, and nulls a structure holds):
    sorted keys, no whitespace, UTF-8, non-ASCII unescaped."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _sorted(items: list) -> list:
    return sorted(items, key=canonical)


def _edges(interactions) -> list[dict]:
    return _sorted([{"to": i.to_component, "label": i.label} for i in interactions])


def _component(c) -> dict:
    return {"name": c.name, "kind": c.kind, "context": c.context, "interactions": _edges(c.interactions)}


def _entity(e) -> dict:
    return {"name": e.name, "context": e.context, "fields": sorted(f.name for f in e.fields),
            "relationships": _sorted([{"to": r.to_entity, "kind": r.kind, "label": r.label} for r in e.relationships])}


def _decision(d) -> dict:
    return {"id": d.id, "affects": sorted(d.affects)}


def structure(m: DesignModel) -> dict:
    """What a fold's checksum covers: the elements and edges, never prose or table order.
    The feature form (a parsed model with a `base`) covers its own tables; the system form
    covers all of a model without one."""
    if m.system is not None:
        raise ValueError("structure takes a parsed model, not an overlaid one")
    out = {
        "components": _sorted([_component(c) for c in m.components]),
        "entities": _sorted([_entity(e) for e in m.entities]),
        "decisions": _sorted([_decision(d) for d in m.decisions]),
    }
    if m.base:
        out["stories"] = sorted(s.id for s in m.stories)
        out["requirements"] = sorted(r.id for r in m.requirements)
        out["touches"] = _sorted([{"id": t.id, "change": t.change, "interactions": _edges(t.interactions)}
                                  for t in m.touches])
    return out


def checksum(value: dict) -> str:
    return "sha256:" + hashlib.sha256(canonical(value)).hexdigest()


class _Memo:
    """Each element's canonical text, kept while its object lives. Overlays and fold steps keep
    the elements they do not change, so a derivation serializes each element once, not once per
    fold (the parent check is otherwise quadratic in the number of folds)."""

    def __init__(self) -> None:
        self._seen: dict[int, tuple[object, str]] = {}

    def text(self, obj, shape) -> str:
        hit = self._seen.get(id(obj))
        if hit is None or hit[0] is not obj:  # holding obj keeps its id from being reused
            hit = self._seen[id(obj)] = (obj, canonical(shape(obj)).decode("utf-8"))
        return hit[1]


def _system_checksum(m: DesignModel, memo: _Memo) -> str:
    """`checksum(structure(m))` for a system model, assembled from memoized element text:
    canonical JSON sorts keys, and UTF-8 keeps code-point order, so sorting the texts sorts
    the objects."""
    part = lambda items, shape: "[" + ",".join(sorted(memo.text(x, shape) for x in items)) + "]"
    text = (f'{{"components":{part(m.components, _component)},"decisions":{part(m.decisions, _decision)},'
            f'"entities":{part(m.entities, _entity)}}}')
    return "sha256:" + hashlib.sha256(text.encode("utf-8")).hexdigest()


# ── the fold log ──────────────────────────────────────────────────────────────

def log_path(snapshot: Path | str) -> Path:
    return Path(snapshot).parent / FOLD_LOG


def fold_log(snapshot: Path | str) -> list[Fold]:
    """The folds beside a snapshot, in order; none when the log is absent."""
    path = log_path(snapshot)
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return []
    except tomllib.TOMLDecodeError as e:
        raise ModelError(f"{path}: invalid TOML: {e}") from e
    problems = [f"unknown key '{k}'" for k in data if k != "fold"]
    entries = data.get("fold", [])
    if not isinstance(entries, list):
        problems.append("'fold' must be an array of tables ([[fold]])")
        entries = []
    out: list[Fold] = []
    seen: set[str] = set()
    for n, t in enumerate(entries, 1):
        where = f"fold {n}"
        if not isinstance(t, dict):
            problems.append(f"{where}: not a table ([[fold]])")
            continue
        problems += [f"{where}: unknown key '{k}'" for k in t if k not in _KEYS]
        problems += [f"{where}: missing '{k}'" for k in _KEYS if k not in t]
        if any(k not in t for k in _KEYS):
            continue
        feature, day, own, parent = (t[k] for k in _KEYS)
        if not _is_name(feature):
            problems.append(f"{where}: feature {feature!r} is not a plain directory name")
        elif feature in seen:
            problems.append(f"{where}: '{feature}' is folded twice")
        seen.add(feature if isinstance(feature, str) else "")
        if not isinstance(day, date) or isinstance(day, datetime):
            problems.append(f"{where}: folded_on must be a TOML local date (YYYY-MM-DD), not {day!r}")
        for key, value in (("checksum", own), ("parent", parent)):
            if not (isinstance(value, str) and _CHECKSUM.match(value)):
                problems.append(f"{where}: {key} must be sha256:<64 hex digits>, not {value!r}")
        out.append(Fold(feature, day, own, parent))
    if problems:
        raise ModelError(f"{path}: " + "; ".join(problems))
    return out


def _string(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)  # a valid TOML basic string for these values


def write_fold_log(snapshot: Path | str, entries: list[Fold]) -> Path:
    """Rewrite the log whole: its header comment (kept, or the default), then one `[[fold]]`
    table per entry, a blank line between tables, and a trailing newline."""
    path = log_path(snapshot)
    header = HEADER
    if path.is_file():
        lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
        kept = []
        for line in lines:
            if not line.startswith("#"):
                break
            kept.append(line)
        header = "".join(kept) or HEADER
    tables = [f"[[fold]]\nfeature = {_string(f.feature)}\nfolded_on = {f.folded_on.isoformat()}\n"
              f"checksum = {_string(f.checksum)}\nparent = {_string(f.parent)}\n" for f in entries]
    text = header + "\n" + "\n".join(tables)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)
    return path


def fold_inputs(model_path: Path | str) -> tuple[Path | None, list[Path], Fold | None]:
    """A feature file's fold inputs: its snapshot (None without a base), the folded models its
    system model derives from (every fold, or those before its own), and its own fold. Reads
    only the `base` key and the log, so the server can stamp the inputs on every poll."""
    model_path = Path(model_path)
    try:
        base = tomllib.loads(model_path.read_text(encoding="utf-8")).get("base")
    except (OSError, tomllib.TOMLDecodeError):
        return None, [], None
    if not isinstance(base, str) or not base:
        return None, [], None
    snapshot = Path(os.path.normpath(model_path.parent / base))
    try:
        log = fold_log(snapshot)
    except ModelError:
        return snapshot, [], None  # loading the model reports it
    names = [f.feature for f in log]
    own = log[names.index(model_path.parent.name)] if model_path.parent.name in names else None
    folds = log[:names.index(own.feature)] if own else log
    return snapshot, [model_path.parent.parent / f.feature / MODEL_FILE for f in folds], own


# ── deriving the system model ─────────────────────────────────────────────────

def fold_step(overlaid: DesignModel) -> DesignModel:
    """One fold's step: the overlaid model's components, entities, and decisions become the
    next system model, less what the feature removes — each removed element with every edge
    to or from it, and its id and its fields' ids in decisions' affects; the feature's stories,
    requirements, and touches drop."""
    system = overlaid.system
    if system is None:
        raise ValueError("fold_step takes an overlaid model (a feature loaded against its system)")
    removed = {t.id for t in overlaid.touches if t.change == "remove"}
    comps = {i.partition(":")[2] for i in removed if i.startswith("component:")}
    ents = {i.partition(":")[2] for i in removed if i.startswith("entity:")}
    gone = removed | {f"field:{e.name}.{f.name}" for e in overlaid.entities if e.name in ents for f in e.fields}

    def keep(obj, attr: str, ok):  # the same object when nothing it holds is removed (_Memo relies on it)
        held = getattr(obj, attr)
        kept = tuple(x for x in held if ok(x))
        return obj if len(kept) == len(held) else dataclasses.replace(obj, **{attr: kept})

    components = tuple(keep(c, "interactions", lambda i: i.to_component not in comps)
                       for c in overlaid.components if c.name not in comps)
    entities = tuple(keep(e, "relationships", lambda r: r.to_entity not in ents)
                     for e in overlaid.entities if e.name not in ents)
    decisions = tuple(keep(d, "affects", lambda a: a not in gone) for d in overlaid.decisions)
    return dataclasses.replace(system, components=components, entities=entities, decisions=decisions)


def _label(f: Fold) -> str:
    return f"fold '{f.feature}' ({f.folded_on.isoformat()})"


def check_fold(entry: Fold, feature: DesignModel, system: DesignModel, snapshot: Path | str,
               first: bool, system_checksum: str | None = None) -> list[str]:
    """The fold's checksums against the parsed feature and the system before it (whose
    checksum a caller may pass): empty when both match, else one message per mismatch,
    naming the fold (or the snapshot)."""
    out = []
    if (system_checksum or checksum(structure(system))) != entry.parent:
        out.append(f"the snapshot {snapshot} changed since {_label(entry)}: its structure no longer matches the "
                   "fold's parent checksum; the snapshot is frozen once the log has a fold"
                   if first else
                   f"{_label(entry)}: the system model before it no longer matches its parent checksum; "
                   "refold it if it is the last fold")
    if checksum(structure(feature)) != entry.checksum:
        out.append(f"{_label(entry)}: the feature's structure no longer matches its checksum; refold it if it "
                   "is the last fold, else undo the structural edit")
    return out


def _stamp(path: Path) -> str:
    try:
        st = path.stat()
        return f"{st.st_mtime_ns}-{st.st_size}"
    except FileNotFoundError:
        return "0"


def clear_cache() -> None:
    _CACHE.clear()


def _snapshot(snapshot: Path) -> DesignModel:
    head = parse_model(snapshot)
    if head.base:
        raise ModelError(f"{snapshot}: a base model may not have its own base ('{head.base}')")
    snap = load_model(snapshot)
    if snap.stories or snap.requirements:
        raise ModelError(f"{snapshot}: a snapshot has no stories or requirements; they belong to a feature")
    return snap


def system_model(snapshot: Path | str, specs_dir: Path | str, before: str | None = None) -> DesignModel:
    """The system model: the snapshot plus every fold's step, in order, up to the fold of
    `before` (§Folding, Deriving). Cached by the stamps of its inputs."""
    snapshot, specs_dir = Path(snapshot), Path(specs_dir)
    log = fold_log(snapshot)
    names = [f.feature for f in log]
    if before is not None and before not in names:
        raise ModelError(f"'{before}' is not in the fold log {log_path(snapshot)}")
    folds = log[:names.index(before)] if before is not None else log
    paths = [specs_dir / f.feature / MODEL_FILE for f in folds]
    key = (os.path.abspath(snapshot), os.path.abspath(specs_dir), before, _stamp(snapshot),
           _stamp(log_path(snapshot)), tuple(_stamp(p) for p in paths))
    if key in _CACHE:
        return _CACHE[key]
    system = _snapshot(snapshot)
    home, memo = os.path.abspath(snapshot), _Memo()
    for n, (entry, path) in enumerate(zip(folds, paths)):
        if not path.is_file():
            raise ModelError(f"{_label(entry)}: {path} not found; a folded feature's spec directory is permanent")
        try:
            feature = parse_model(path)
        except ModelError as e:
            raise ModelError(f"{_label(entry)}: {e}") from e
        if not feature.base:
            raise ModelError(f"{_label(entry)}: {path} has no base; a folded model keeps its base")
        if os.path.abspath(os.path.normpath(path.parent / feature.base)) != home:
            raise ModelError(f"{_label(entry)}: {path}'s base names another snapshot ('{feature.base}')")
        problems = check_fold(entry, feature, system, snapshot, first=n == 0,
                              system_checksum=_system_checksum(system, memo))
        if problems:
            raise ModelError("; ".join(problems))
        system = fold_step(overlay(system, feature))
    if len(_CACHE) > 32:
        _CACHE.clear()
    _CACHE[key] = system
    return system


# ── recording ─────────────────────────────────────────────────────────────────

def fold(repo_root: Path | str, feature: str) -> Fold:
    """Fold a feature, or refold the last fold (§Folding, Recording and Refolding). Raises
    ModelError, changing nothing, when the feature has no base, does not load, or is folded
    but not the last fold."""
    if not _is_name(feature):
        raise ModelError(f"feature {feature!r} is not a plain directory name (roadmap/specs/<feature>)")
    specs = Path(repo_root) / "roadmap" / "specs"
    path = specs / feature / MODEL_FILE
    if not path.is_file():
        raise ModelError(f"{path}: no design model")
    parsed = parse_model(path)
    if not parsed.base:
        raise ModelError(f"{path}: '{feature}' has no base; only a feature delta folds into the system model")
    snapshot = Path(os.path.normpath(path.parent / parsed.base))
    log = fold_log(snapshot)
    names = [f.feature for f in log]
    refold = feature in names
    if refold and names[-1] != feature:
        raise ModelError(f"'{feature}' is folded but not the last fold ('{names[-1]}' is); --fold refolds only "
                         "the last fold")
    system = system_model(snapshot, specs, before=feature if refold else None)
    load_model(path, system=system)
    entry = Fold(feature, _today(), checksum(structure(parsed)), checksum(structure(system)))
    write_fold_log(snapshot, (log[:-1] if refold else log) + [entry])
    return entry
