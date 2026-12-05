"""The review loop (design.md §Interfaces): comment threads anchored to element ids, persisted
in `<feature_dir>/design-comments.json` — a version-controlled file, written line-stable
(sorted by id, 2-space indent, trailing newline) so diffs stay reviewable.

The engineer posts and resolves from the UI; the agent reads the file and replies. Every
action appends one event, with its actor, to the feature's event log (events.py). A comment
whose target stops resolving after a model change is orphaned — reported, never dropped.
"""

from __future__ import annotations

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from foundry.studio.events import EventLog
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
    )


def _to_json(c: Comment) -> dict:
    return {
        "id": c.id,
        "target": str(c.target),
        "body": c.body,
        "status": c.status,
        "created_at": c.created_at,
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
                 actor: str = "engineer") -> Comment:
    """Open a thread on one model element; the target must be in `anchor_ids(model)`."""
    target_id = str(target)
    if target_id not in anchor_ids(model):
        raise CommentError(f"'{target_id}' is not an element of the {model.feature} design model")
    text = _body(body)
    comments = load_comments(feature_dir)
    next_id = f"c{max((_number(c.id) for c in comments), default=0) + 1}"
    comment = Comment(next_id, TargetRef.parse(target_id), text, "open", _now())
    _save(feature_dir, comments + [comment])
    EventLog(feature_dir).append("comment.posted", actor, target=target_id, comment=next_id, detail={"body": text})
    return comment


def _update(feature_dir: Path | str, comment_id: str, change, event: str, actor: str, detail=None) -> Comment:
    comments = load_comments(feature_dir)
    for i, c in enumerate(comments):
        if c.id == comment_id:
            comments[i] = change(c)
            _save(feature_dir, comments)
            EventLog(feature_dir).append(event, actor, target=str(c.target), comment=c.id, detail=detail)
            return comments[i]
    raise CommentError(f"no comment '{comment_id}'")


def reply(feature_dir: Path | str, comment_id: str, author: str, body: str) -> Comment:
    if author not in AUTHORS:
        raise CommentError(f"author '{author}' not one of {', '.join(AUTHORS)}")
    r = Reply(author, _body(body), _now())
    return _update(feature_dir, comment_id, lambda c: Comment(
        c.id, c.target, c.body, c.status, c.created_at, c.thread + (r,)), "comment.replied", author, {"body": r.body})


def _with_status(status: str):
    return lambda c: Comment(c.id, c.target, c.body, status, c.created_at, c.thread)


def resolve_comment(feature_dir: Path | str, comment_id: str, actor: str = "engineer") -> Comment:
    return _update(feature_dir, comment_id, _with_status("resolved"), "comment.resolved", actor)


def reopen_comment(feature_dir: Path | str, comment_id: str, actor: str = "engineer") -> Comment:
    return _update(feature_dir, comment_id, _with_status("open"), "comment.reopened", actor)


def orphaned_ids(comments: list[Comment], model: DesignModel) -> set[str]:
    """Ids of comments whose target no longer names a model element."""
    anchors = anchor_ids(model)
    return {c.id for c in comments if str(c.target) not in anchors}
