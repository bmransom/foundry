"""`foundry studio <feature>` — the local review UI (design.md §Interfaces, features/studio.feature).

A stdlib `ThreadingHTTPServer` on localhost. `GET /` serves the page (`page.html`), which
draws each view from its layout and lets the engineer drag, pan, and zoom; the page
polls `GET /api/version` and refetches `GET /api/state` when the model or comments change, so
an agent's edit to `design-model.toml` shows up live. Views re-render only when the model
file changes. POSTs mutate only `design-comments.json`; the model is never written.

Local-only by construction: bound to 127.0.0.1, POSTs must be `application/json` (a
cross-site form cannot send that without a CORS preflight this server never answers), and
the Host header must name localhost (DNS rebinding).
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import threading
from urllib.parse import parse_qs, urlsplit, unquote
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from foundry.studio.load import anchor_ids, load_model
from foundry.studio.model import ModelError
from foundry.studio.generate import FILES as SPEC_FILES
from foundry.studio.events import EventLog
from foundry.studio.focus import impact_paths
from foundry.studio.fold import fold_inputs, log_path
from foundry.studio.locate import definitions
from foundry.studio.punch import GROUPS, evidence, punch_list
from foundry.studio.render import RendererError, VIEW_KINDS, layout
from foundry.studio.review import (
    CommentError, comments_path, load_comments, orphaned_ids, post_comment, reopen_comment, reply,
    resolve_comment,
)
from foundry.studio.tree import changes_tree, decorations, explorer_tree

MODEL_FILE = "design-model.toml"
_PAGE = Path(__file__).with_name("page.html")
_ACTION = re.compile(r"^/api/comments/(c\d+)/(resolve|reopen|reply)$")
_CHOOSE = re.compile(r"^/api/decisions/([^/]+)/choose$")
_LOCAL_HOSTS = ("127.0.0.1", "localhost", "[::1]")


def page() -> str:
    return _PAGE.read_text(encoding="utf-8")


def feature_dir(repo_root: Path | str, feature: str) -> Path:
    return Path(repo_root) / "roadmap" / "specs" / feature


class Studio:
    """The review state for one feature, re-derived from its files on every read."""

    def __init__(self, repo_root: Path | str, feature: str):
        self.repo_root = Path(repo_root)
        self.feature = feature
        self.dir = feature_dir(repo_root, feature)
        self.model_path = self.dir / MODEL_FILE
        self.lock = threading.Lock()
        self._views_key: str | None = None
        self._views: tuple | None = None
        self.log = EventLog(self.dir) if self.dir.is_dir() else None
        self._logged_model: str | None = None
        self._logged_counts: tuple | None = None

    def _stamp(self, path: Path) -> str:
        try:
            st = path.stat()
            return f"{st.st_mtime_ns}-{st.st_size}"
        except FileNotFoundError:
            return "0"

    def _model_stamp(self) -> str:
        """The stamps of everything the overlaid model derives from: the model, its snapshot,
        the fold log, and the folded models before it (§Folding)."""
        snapshot, folded, _ = fold_inputs(self.model_path)
        parts = [self._stamp(self.model_path)]
        if snapshot is not None:
            parts += [self._stamp(snapshot), self._stamp(log_path(snapshot)), *map(self._stamp, folded)]
        return ":".join(parts)

    def _rel(self, path: Path) -> str:
        return Path(os.path.relpath(path, self.repo_root)).as_posix()

    def branch(self) -> str | None:
        """The checked-out branch (a card is worked on `card/<id>`), for the status bar."""
        try:
            proc = subprocess.run(["git", "-C", str(self.repo_root), "rev-parse", "--abbrev-ref", "HEAD"],
                                  capture_output=True, text=True, timeout=2)
        except (OSError, subprocess.TimeoutExpired):
            return None
        return proc.stdout.strip() or None if proc.returncode == 0 else None

    def source(self, rel: str) -> str | None:
        """The text of the feature's model, its snapshot, or a folded model before it —
        nothing else is served."""
        snapshot, folded, _ = fold_inputs(self.model_path)
        allowed = {self._rel(p): p for p in (self.model_path, *([snapshot] if snapshot else []), *folded)}
        path = allowed.get(rel)
        return path.read_text(encoding="utf-8") if path is not None and path.is_file() else None

    def _features_stamp(self) -> str:
        """The Scenarios (read as punch.scenario_tags reads them), the feature's spec files, and
        the glossary: each decides part of the punch list or the Explorer."""
        files = sorted((self.repo_root / "features").rglob("*.feature")) + [self.dir / f for f in SPEC_FILES]
        files.append(self.repo_root / "knowledge" / "glossary.md")
        return str(hash(tuple((f.name, self._stamp(f)) for f in files)))

    def version(self) -> str:
        """Changes when the model or a fold input, the comments, a Scenario, or a spec file changes."""
        return "|".join((self._model_stamp(), self._stamp(comments_path(self.dir)), self._features_stamp()))

    def model_and_views(self):
        """(model, {"system": {kind: layout}, "focus": {kind: layout}}); cached per stamp of the
        model and its fold inputs. Raises ModelError / RendererError."""
        key = self._model_stamp()
        with self.lock:
            if self._views_key != key:
                model = load_model(self.model_path)
                views = {"system": {kind: layout(model, kind) for kind in VIEW_KINDS},
                         "focus": {kind: layout(model, kind, scope="focus") for kind in VIEW_KINDS}
                         if model.system is not None else {}}
                self._views_key, self._views = key, (model, views)
            return self._views

    def state(self) -> dict:
        out = {
            "feature": self.feature, "version": self.version(), "error": None,
            "title": self.feature, "summary": "", "views": {}, "anchors": [],
            "explorer": {"system": [], "focus": []}, "changes": [], "decorations": {},
            "stories": [], "requirements": [], "decisions": [], "comments": [],
            "focus_views": {}, "has_focus": False, "punch": [], "evidence": {}, "touches": [],
            "definitions": {}, "impact_paths": {},
            "files": {"model": self._rel(self.model_path), "base": None, "folded": []},
            "branch": self.branch(), "repo_root": str(self.repo_root.resolve()),
        }
        try:
            comments = load_comments(self.dir)
        except CommentError as e:
            out["error"] = str(e)
            return out
        try:
            model, views = self.model_and_views()
        except (ModelError, RendererError) as e:
            out["error"] = str(e)
            out["comments"] = [_comment_json(c, False) for c in comments]
            self._log_model(str(e))
            return out
        orphaned = orphaned_ids(comments, model)
        self._log_model(None)
        snapshot, folded, own = fold_inputs(self.model_path)
        if own is not None:
            out["fold"] = {"folded_on": own.folded_on.isoformat(), "checksum": own.checksum}
        out.update(
            title=model.title, summary=model.summary, views=views["system"], views_key=self._views_key,
            focus_views=views["focus"], has_focus=model.system is not None,
            punch=[asdict(i) for i in punch_list(model, self.model_path, self.repo_root)],
            evidence=(ev := evidence(model, self.repo_root)),
            explorer={scope: [asdict(i) for i in explorer_tree(model, scope, ev)] for scope in ("system", "focus")},
            changes=[asdict(i) for i in changes_tree(model)], decorations=decorations(model),
            definitions=definitions(model, self.model_path, self.repo_root),
            impact_paths={kind: impact_paths(model, kind) for kind in VIEW_KINDS},
            files={"model": self._rel(self.model_path), "base": self._rel(snapshot) if snapshot else None,
                   "folded": [self._rel(p) for p in folded]},
            anchors=sorted(anchor_ids(model)),
            stories=[asdict(s) for s in model.stories],
            requirements=[asdict(r) for r in model.requirements],
            decisions=[asdict(d) for d in model.decisions],
            touches=[asdict(x) for x in model.touches],
            comments=[_comment_json(c, c.id in orphaned) for c in comments],
        )
        counts = {k: sum(1 for i in out["punch"] if i["kind"] == k) for k, _ in GROUPS}
        if self.log and counts != self._logged_counts:
            self._logged_counts = counts
            self.log.append("problems.changed", "studio", detail={"total": sum(counts.values()), **counts})
        return out

    def _log_model(self, error: str | None) -> None:
        """One `model.reloaded` event per change of the model or a fold input (US-9)."""
        key = self._model_stamp()
        if self.log and key != self._logged_model:
            self._logged_model = key
            self.log.append("model.reloaded", "studio", detail={"ok": error is None, **({"error": error} if error else {})})

    def presence(self) -> dict:
        return self.log.presence() if self.log else {"listening": False, "last_seen": None}


def _comment_json(c, orphaned: bool) -> dict:
    return {
        "id": c.id, "target": str(c.target), "body": c.body, "status": c.status,
        "created_at": c.created_at, "author": c.author, "orphaned": orphaned,
        "thread": [asdict(r) for r in c.thread],
    }


def make_server(repo_root: Path | str, feature: str, host: str = "127.0.0.1", port: int = 8700) -> ThreadingHTTPServer:
    studio = Studio(repo_root, feature)

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: int, body: str | bytes, ctype: str) -> None:
            data = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Frame-Options", "DENY")  # no other site may frame Resolve or Choose
            self.send_header("Content-Security-Policy", "frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)

        def _json(self, status: int, payload) -> None:
            self._send(status, json.dumps(payload), "application/json; charset=utf-8")

        def _local(self) -> bool:
            host_header = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            return host_header in _LOCAL_HOSTS

        def do_GET(self):
            if not self._local():
                return self._json(403, {"error": "studio serves localhost only"})
            path = self.path.split("?", 1)[0]
            if path == "/":
                return self._send(200, page(), "text/html; charset=utf-8")
            if path == "/api/version":
                return self._json(200, {"version": studio.version(), "agent": studio.presence()})
            if path == "/api/events":
                if not studio.log:
                    return self._json(200, {"events": [], "next": 0})
                raw = parse_qs(urlsplit(self.path).query).get("since", ["0"])[0] or "0"
                if not raw.isdigit():
                    return self._json(400, {"error": f"since must be a line offset, not '{raw}'"})
                since = int(raw)
                events, nxt = studio.log.read(max(since, 0))
                return self._json(200, {"events": events[-500:], "next": nxt})
            if path == "/api/state":
                return self._json(200, studio.state())
            if path == "/api/source":
                rel = parse_qs(urlsplit(self.path).query).get("path", [""])[0]
                text = studio.source(rel)
                if text is None:
                    return self._json(404, {"error": f"not a model file of this feature: {rel}"})
                return self._json(200, {"path": rel, "text": text})
            self._json(404, {"error": f"no route {path}"})

        def do_POST(self):
            if not self._local():
                return self._json(403, {"error": "studio serves localhost only"})
            if not (self.headers.get("Content-Type") or "").startswith("application/json"):
                return self._json(415, {"error": "POST requires Content-Type: application/json"})
            try:
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(payload, dict):
                    raise ValueError("expected a JSON object")
            except ValueError as e:
                return self._json(400, {"error": f"bad JSON body: {e}"})
            path = self.path.split("?", 1)[0]
            try:
                with studio.lock:
                    if path == "/api/events":  # the page reports only settled selections
                        if payload.get("event") != "selected":
                            return self._json(400, {"error": "the page may log only 'selected' events"})
                        target = str(payload.get("target", ""))
                        if target not in anchor_ids(load_model(studio.model_path)):
                            return self._json(400, {"error": f"'{target}' is not an element of this model"})
                        return self._json(201, studio.log.append("selected", "engineer", target=target))
                    chose = _CHOOSE.match(path)
                    if chose:  # the engineer picks an option; the agent records it in the model
                        model = load_model(studio.model_path)
                        decision_id = unquote(chose.group(1))  # the page encodes the id
                        decision = next((d for d in model.decisions if d.id == decision_id), None)
                        option = decision and next((o for o in decision.options if o.name == payload.get("option")), None)
                        if not option:
                            return self._json(400, {"error": f"no option '{payload.get('option')}' on decision '{decision_id}'"})
                        target, body = f"decision:{decision.id}", f"Chose {option.name}: {option.summary}"
                        thread = next((c for c in load_comments(studio.dir) if str(c.target) == target and c.status == "open"), None)
                        chosen = ("decision.chosen", {"option": option.name})  # logged with the comment, in one write
                        c = (reply(studio.dir, thread.id, "engineer", body, then=chosen) if thread
                             else post_comment(studio.dir, model, target, body, then=chosen))
                        return self._json(201, _comment_json(c, False))
                    if path == "/api/comments":
                        model = load_model(studio.model_path)
                        c = post_comment(studio.dir, model, str(payload.get("target", "")), str(payload.get("body", "")))
                        return self._json(201, _comment_json(c, False))
                    m = _ACTION.match(path)
                    if not m:
                        return self._json(404, {"error": f"no route {path}"})
                    cid, action = m.groups()
                    if action == "resolve":
                        c = resolve_comment(studio.dir, cid)
                    elif action == "reopen":
                        c = reopen_comment(studio.dir, cid)
                    else:
                        c = reply(studio.dir, cid, "engineer", str(payload.get("body", "")))
                    return self._json(200, _comment_json(c, False))
            except (CommentError, ModelError) as e:
                return self._json(400, {"error": str(e)})

        def log_message(self, *args):  # quiet; the terminal shows the URL only
            pass

    return ThreadingHTTPServer((host, port), Handler)


def serve(repo_root: Path | str, feature: str, host: str = "127.0.0.1", port: int = 8700) -> int:
    model_path = feature_dir(repo_root, feature) / MODEL_FILE
    if not model_path.is_file():
        print(f"foundry studio: no design model at {model_path}")
        return 1
    httpd = make_server(repo_root, feature, host, port)
    print(f"foundry studio: http://{host}:{httpd.server_address[1]}  ({feature}; Ctrl-C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nfoundry studio: stopped")
    finally:
        httpd.server_close()
    return 0
