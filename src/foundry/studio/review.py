"""The review loop (design.md §Interfaces): comment threads anchored to element ids, persisted
in `<feature_dir>/design-comments.json` — a version-controlled file, written line-stable
(sorted by id, 2-space indent, trailing newline) so diffs stay reviewable.

The engineer posts and resolves from the UI; the agent reads the file and replies. Every
action appends one event, with its actor, to the feature's event log (events.py). A comment
whose target stops resolving after a model change is orphaned — reported, never dropped.
"""

from __future__ import annotations

import dataclasses
import fcntl
import json
import os
import tempfile
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from foundry.studio.events import ACTORS, EventLog
from foundry.studio.load import anchor_ids
from foundry.studio.model import Comment, DesignModel, ModelError, Reply, TargetRef

COMMENTS_FILE = "design-comments.json"
AUTHORS = ("engineer", "agent")


class CommentError(ValueError):
    """A rejected review action: unknown target or comment, empty body, bad author."""


def comments_path(feature_dir: Path | str) -> Path:
    return Path(feature_dir) / COMMENTS_FILE


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _number(comment_id: str) -> int:
    return int(comment_id[1:]) if comment_id[1:].isdigit() else 0


def _from_json(raw: dict) -> Comment:
    return Comment(
        id=raw["id"],
        target=TargetRef.parse(raw["target"]),
        body=raw["body"],
        status=raw["status"],
        created_at=raw["created_at"],
        thread=tuple(Reply(r["author"], r["body"], r["created_at"]) for r in raw.get("thread", [])),
        author=raw.get("author", "engineer"),  # files written before threads recorded their opener
    )


def _to_json(c: Comment) -> dict:
    return {
        "id": c.id,
        "target": str(c.target),
        "body": c.body,
        "status": c.status,
        "created_at": c.created_at,
        "author": c.author,
        "thread": [{"author": r.author, "body": r.body, "created_at": r.created_at} for r in c.thread],
    }


def load_comments(feature_dir: Path | str) -> list[Comment]:
    path = comments_path(feature_dir)
    if not path.exists():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return sorted((_from_json(c) for c in raw["comments"]), key=lambda c: _number(c.id))
    except (json.JSONDecodeError, KeyError, TypeError, ModelError) as e:
        raise CommentError(f"{path}: malformed comments file: {e}") from e


@contextmanager
def _locked(feature_dir: Path | str):
    """Serialize every read-modify-write of design-comments.json across processes (the
    server and `foundry studio --reply`): an advisory flock on a file beside the event log."""
    lock = EventLog(feature_dir).directory / "comments.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    with open(lock, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def _save(feature_dir: Path | str, comments: list[Comment]) -> None:
    path = comments_path(feature_dir)
    ordered = sorted(comments, key=lambda c: _number(c.id))
    text = json.dumps({"comments": [_to_json(c) for c in ordered]}, indent=2, ensure_ascii=False) + "\n"
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".design-comments.", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    umask = os.umask(0)
    os.umask(umask)
    os.chmod(tmp, 0o666 & ~umask)  # mkstemp makes it owner-only; a repo file is not
    os.replace(tmp, path)


def _body(body: str) -> str:
    if not body or not body.strip():
        raise CommentError("comment body is empty")
    return body.strip()


def post_comment(feature_dir: Path | str, model: DesignModel, target: TargetRef | str, body: str,
                 actor: str = "engineer", then: tuple[str, dict] | None = None) -> Comment:
    """Open a thread on one model element; the target must be in `anchor_ids(model)`. `then`
    (event, detail) is a follow-up event logged in the same write (Choose's `decision.chosen`)."""
    target_id = str(target)
    if actor not in AUTHORS:  # a thread is opened by the engineer or the agent, never the studio
        raise CommentError(f"actor '{actor}' cannot open a thread; one of {', '.join(AUTHORS)}")
    if target_id not in anchor_ids(model):
        raise CommentError(f"'{target_id}' is not an element of the {model.feature} design model")
    text = _body(body)
    with _locked(feature_dir):
        comments = load_comments(feature_dir)
        next_id = f"c{max((_number(c.id) for c in comments), default=0) + 1}"
        comment = Comment(next_id, TargetRef.parse(target_id), text, "open", _now(), author=actor)
        _save(feature_dir, comments + [comment])
    _log(feature_dir, "comment.posted", actor, target_id, next_id, {"body": text}, then)
    return comment


def _log(feature_dir, event: str, actor: str, target: str, comment: str, detail, then) -> None:
    events = [(event, actor, {"target": target, "comment": comment, "detail": detail})]
    if then:
        events.append((then[0], actor, {"target": target, "comment": comment, "detail": then[1]}))
    EventLog(feature_dir).append_all(events)


def _check_actor(actor: str) -> None:
    """Reject an unknown actor before anything is written: an action that cannot log its event
    must not persist either."""
    if actor not in ACTORS:
        raise CommentError(f"actor '{actor}' not one of {', '.join(ACTORS)}")


def _update(feature_dir: Path | str, comment_id: str, change, event: str, actor: str, detail=None, then=None) -> Comment:
    _check_actor(actor)
    with _locked(feature_dir):
        comments = load_comments(feature_dir)
        for i, c in enumerate(comments):
            if c.id == comment_id:
                comments[i] = change(c)
                _save(feature_dir, comments)
                break
        else:
            raise CommentError(f"no comment '{comment_id}'")
    _log(feature_dir, event, actor, str(c.target), c.id, detail, then)
    return comments[i]


def reply(feature_dir: Path | str, comment_id: str, author: str, body: str, then: tuple[str, dict] | None = None) -> Comment:
    if author not in AUTHORS:
        raise CommentError(f"author '{author}' not one of {', '.join(AUTHORS)}")
    r = Reply(author, _body(body), _now())
    return _update(feature_dir, comment_id, lambda c: dataclasses.replace(c, thread=c.thread + (r,)),
                   "comment.replied", author, {"body": r.body}, then)


def _with_status(status: str):
    return lambda c: dataclasses.replace(c, status=status)


def resolve_comment(feature_dir: Path | str, comment_id: str, actor: str = "engineer") -> Comment:
    return _update(feature_dir, comment_id, _with_status("resolved"), "comment.resolved", actor)


def reopen_comment(feature_dir: Path | str, comment_id: str, actor: str = "engineer") -> Comment:
    return _update(feature_dir, comment_id, _with_status("open"), "comment.reopened", actor)


def orphaned_ids(comments: list[Comment], model: DesignModel) -> set[str]:
    """Ids of comments whose target no longer names a model element."""
    anchors = anchor_ids(model)
    return {c.id for c in comments if str(c.target) not in anchors}
