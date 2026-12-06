"""The studio's event log (spec-studio US-9): what happened in a review, and who did it.

One JSON object per review action, one per line, in
`.foundry/studio/<feature>/events.jsonl`, append-only and gitignored like the run ledger. Every review action appends through `EventLog`, so the UI,
the CLI, and a script log alike. An agent listens with `wait_for` (`foundry studio <feature>
--wait`), which beats a heartbeat the UI reads as presence. Stdlib only.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
import os
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

LISTENING_S = 60  # a heartbeat younger than this means an agent is listening
BEAT_EVERY_S = 15
ACTORS = ("engineer", "agent", "studio")
WAKES = ("comment.posted", "comment.replied", "comment.reopened", "decision.chosen")  # what an agent must act on
_LOCK = threading.Lock()


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass(frozen=True)
class StudioEvent:
    """One line of events.jsonl; `None` fields are left out of the line."""
    occurred_at: str  # when the action happened, ISO-8601 UTC
    feature: str
    event: str
    actor: str
    target: str | None = None  # an element id
    comment: str | None = None  # a comment id
    detail: dict | None = None  # the body, the error, the counts

    def line(self) -> dict:
        return {k: v for k, v in asdict(self).items() if v is not None}


class EventLog:
    """The log for one feature, found from its spec directory (`roadmap/specs/<feature>`)."""

    def __init__(self, feature_dir: Path | str):
        feature_dir = Path(feature_dir).resolve()
        self.feature = feature_dir.name
        self.directory = feature_dir.parents[2] / ".foundry" / "studio" / self.feature
        self.path = self.directory / "events.jsonl"
        self.heartbeat = self.directory / "agent.heartbeat"

    def append(self, event: str, actor: str, **fields) -> dict:
        return self.append_all([(event, actor, fields)])[0]

    def append_all(self, events: list[tuple[str, str, dict]]) -> list[dict]:
        """Append (event, actor, fields) records in one write, so a reader sees all or none."""
        now = _now()
        records = []
        for event, actor, fields in events:
            if actor not in ACTORS:
                raise ValueError(f"actor '{actor}' not one of {', '.join(ACTORS)}")
            records.append(StudioEvent(now, self.feature, event, actor, **fields).line())
        text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
        with _LOCK:
            self.directory.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(text)
        return records

    def read(self, since: int = 0) -> tuple[list[dict], int]:
        """Events from line `since` on, and the next offset."""
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return [], 0
        if since > len(lines):  # the gitignored log was reset under a listener: start over
            since = 0
        return [json.loads(x) for x in lines[since:] if x.strip()], len(lines)

    def size(self) -> int:
        return self.read()[1]

    def beat(self) -> None:
        self.directory.mkdir(parents=True, exist_ok=True)
        self.heartbeat.touch()

    def last_beat(self) -> float | None:
        try:
            return self.heartbeat.stat().st_mtime
        except FileNotFoundError:
            return None

    def listening(self) -> bool:
        last = self.last_beat()
        return last is not None and time.time() - last < LISTENING_S

    def presence(self) -> dict:
        last = self.last_beat()
        seen = datetime.fromtimestamp(last, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if last else None
        return {"listening": self.listening(), "last_seen": seen}


def wakes(e: dict) -> bool:
    return e.get("actor") == "engineer" and e.get("event") in WAKES


def wait_for(feature_dir: Path | str, since: int | None = None, timeout: float = 0, poll: float = 0.5,
             beat_every: float = BEAT_EVERY_S) -> tuple[list[dict], int]:
    """Block until the engineer comments (posts, replies, or reopens) after line `since`
    (default: now), beating the heartbeat meanwhile; return every event after `since` — the
    selections that led up to it ride along as context — and the next offset. `timeout` 0
    waits forever; on timeout, return what arrived (possibly nothing)."""
    log = EventLog(feature_dir)
    since = log.size() if since is None else since
    start = last_beat = time.monotonic()
    log.beat()
    while True:
        events, nxt = log.read(since)
        if any(wakes(e) for e in events):
            return events, nxt
        now = time.monotonic()
        if timeout and now - start >= timeout:
            return events, nxt if events else since
        if now - last_beat >= beat_every:
            log.beat()
            last_beat = now
        time.sleep(poll)
