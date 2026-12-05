"""`foundry studio <feature>` — the local review UI (design.md §Interfaces, features/studio.feature).

A stdlib `ThreadingHTTPServer` on localhost. `GET /` serves the page (`page.html`); the page
polls `GET /api/version` and refetches `GET /api/state` when the model or comments change, so
an agent's edit to `design-model.toml` shows up live. Views re-render only when the model
file changes. POSTs mutate only `design-comments.json`; the model is never written.

Local-only by construction: bound to 127.0.0.1, POSTs must be `application/json` (a
cross-site form cannot send that without a CORS preflight this server never answers), and
the Host header must name localhost (DNS rebinding).
"""

from __future__ import annotations

import json
import re
import threading
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from foundry.studio.load import anchor_ids, load_model
from foundry.studio.model import ModelError
from foundry.studio.render import DIAGRAM_PALETTE, RendererError, VIEW_KINDS, render_svg, to_dot
from foundry.studio.review import (
    CommentError, comments_path, load_comments, orphaned_ids, post_comment, reopen_comment, reply,
    resolve_comment,
)
from foundry.studio.toc import toc

MODEL_FILE = "design-model.toml"
_PAGE = Path(__file__).with_name("page.html")
_ACTION = re.compile(r"^/api/comments/(c\d+)/(resolve|reopen|reply)$")
_LOCAL_HOSTS = ("127.0.0.1", "localhost", "[::1]")


def page() -> str:
    """page.html with the diagram palette mapped to its CSS tokens (`--d-<name>`), so the
    Graphviz SVG follows the page theme; DIAGRAM_PALETTE stays the one source."""
    rules = "\n".join(
        f'.canvas svg [fill="{hex_}"] {{ fill: var(--d-{name}); }}\n'
        f'.canvas svg [stroke="{hex_}"] {{ stroke: var(--d-{name}); }}'
        for name, hex_ in DIAGRAM_PALETTE.items())
    return _PAGE.read_text(encoding="utf-8").replace("/*DIAGRAM_PALETTE*/", rules, 1)


def feature_dir(repo_root: Path | str, feature: str) -> Path:
    return Path(repo_root) / "roadmap" / "specs" / feature


class Studio:
    """The review state for one feature, re-derived from its files on every read."""

    def __init__(self, repo_root: Path | str, feature: str):
        self.feature = feature
        self.dir = feature_dir(repo_root, feature)
        self.model_path = self.dir / MODEL_FILE
        self.lock = threading.Lock()
        self._views_key: str | None = None
        self._views: tuple | None = None

    def _stamp(self, path: Path) -> str:
        try:
            st = path.stat()
            return f"{st.st_mtime_ns}-{st.st_size}"
        except FileNotFoundError:
            return "0"

    def version(self) -> str:
        return f"{self._stamp(self.model_path)}:{self._stamp(comments_path(self.dir))}"

    def model_and_views(self):
        """(model, {kind: svg}); cached per model-file stamp. Raises ModelError / RendererError."""
        key = self._stamp(self.model_path)
        with self.lock:
            if self._views_key != key:
                model = load_model(self.model_path)
                views = {kind: render_svg(to_dot(model, kind)) for kind in VIEW_KINDS}
                self._views_key, self._views = key, (model, views)
            return self._views

    def state(self) -> dict:
        out = {
            "feature": self.feature, "version": self.version(), "error": None,
            "title": self.feature, "summary": "", "views": {}, "toc": [], "anchors": [],
            "stories": [], "requirements": [], "decisions": [], "comments": [],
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
            return out
        orphaned = orphaned_ids(comments, model)
        out.update(
            title=model.title, summary=model.summary, views=views,
            toc=[asdict(s) for s in toc(model)], anchors=sorted(anchor_ids(model)),
            stories=[asdict(s) for s in model.stories],
            requirements=[asdict(r) for r in model.requirements],
            decisions=[asdict(d) for d in model.decisions],
            comments=[_comment_json(c, c.id in orphaned) for c in comments],
        )
        return out


def _comment_json(c, orphaned: bool) -> dict:
    return {
        "id": c.id, "target": str(c.target), "body": c.body, "status": c.status,
        "created_at": c.created_at, "orphaned": orphaned,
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
                return self._json(200, {"version": studio.version()})
            if path == "/api/state":
                return self._json(200, studio.state())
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
