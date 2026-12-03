"""The playable surface (Wave 3): a derived, read-only local web view of open decisions.

`render_surface` turns loaded decisions into an HTML page of decision cards (options +
consequences, a radio per option, a rationale box). `apply_choice` is the POST core —
capture → vocabulary-check → persist the ADR → regenerate the knowledge index — tested
headless. `serve` runs a stdlib http.server for real play. No external dependency.
"""

from __future__ import annotations

import html
import subprocess
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from foundry.decision import capture as cap
from foundry.decision.model import AdrRecord, VocabularyFlag
from foundry.decision.source import load_open_decisions

_CSS = """
body{font:16px/1.5 system-ui,sans-serif;max-width:760px;margin:2rem auto;padding:0 1rem}
.card{border:1px solid #ccc;border-radius:10px;padding:1rem 1.25rem;margin:1.5rem 0}
.ctx{color:#444}.opt{margin:.6rem 0}.cons{margin:.1rem 0 .1rem 1.6rem;font-size:.9em}
.benefit{color:#176}.cost{color:#a60}.risk{color:#a22}
textarea{width:100%;min-height:3rem}button{padding:.5rem 1rem;font-size:1rem}
.empty{color:#666}.done{color:#176}
@media(prefers-color-scheme:dark){body{background:#111;color:#ddd}.card{border-color:#444}.ctx{color:#bbb}}
"""


def render_surface(decisions, notice: str = "") -> str:
    """The derived read-only view — never mutates; pure function of the decisions."""
    head = f"<style>{_CSS}</style><h1>Open decisions</h1>"
    if notice:
        head += f'<p class="done">{html.escape(notice)}</p>'
    if not decisions:
        return head + '<p class="empty">No open decisions in roadmap/decisions/.</p>'
    cards = []
    for d in decisions:
        opts = []
        for o in d.options:
            cons = "".join(
                f'<div class="cons {c.kind}">{c.kind}: {html.escape(c.text)}</div>'
                for c in o.consequences
            )
            opts.append(
                f'<div class="opt"><label><input type="radio" name="chosen_option" '
                f'value="{html.escape(o.name)}" required> <b>{html.escape(o.name)}</b> — '
                f'{html.escape(o.summary)}</label>{cons}</div>'
            )
        drivers = ", ".join(html.escape(x) for x in d.drivers)
        cards.append(
            f'<div class="card"><h2>{html.escape(d.title)}</h2>'
            f'<p class="ctx">{html.escape(d.context)}</p>'
            + (f"<p><i>drivers: {drivers}</i></p>" if drivers else "")
            + f'<form method="POST" action="/decide">'
            f'<input type="hidden" name="decision_id" value="{html.escape(d.id)}">'
            + "".join(opts)
            + '<p><textarea name="rationale" placeholder="Why this option? (required)" required>'
            "</textarea></p>"
            '<button type="submit">Record decision</button></form></div>'
        )
    return head + "".join(cards)


def _regen_index(repo_root: Path) -> None:
    script = repo_root / "scripts" / "knowledge.py"
    if script.is_file():
        subprocess.run([sys.executable, str(script), "index"], cwd=str(repo_root),
                       capture_output=True)


def apply_choice(repo_root, decision_id, chosen_option, rationale, now=None) -> tuple[AdrRecord, list[VocabularyFlag]]:
    """Capture → vocab-check → persist the ADR → regen the index. The POST core."""
    now = now or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    decision = next((d for d in load_open_decisions(repo_root) if d.id == decision_id), None)
    if decision is None:
        raise cap.DecisionError(f"no open decision '{decision_id}'")
    outcome = cap.capture(decision, chosen_option, rationale, now)
    flags = cap.check_vocabulary(outcome, decision, repo_root)
    adr = cap.persist_adr(outcome, decision, repo_root)
    _regen_index(Path(repo_root))
    return adr, flags


def serve(repo_root, host: str = "127.0.0.1", port: int = 8700) -> None:
    repo_root = Path(repo_root)

    class Handler(BaseHTTPRequestHandler):
        def _send(self, body: str, status: int = 200):
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body.encode("utf-8"))

        def do_GET(self):
            self._send(render_surface(load_open_decisions(repo_root)))

        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            form = parse_qs(self.rfile.read(length).decode("utf-8"))
            try:
                adr, flags = apply_choice(
                    repo_root, form.get("decision_id", [""])[0],
                    form.get("chosen_option", [""])[0], form.get("rationale", [""])[0],
                )
            except cap.DecisionError as e:
                self._send(render_surface(load_open_decisions(repo_root), notice=f"Not recorded: {e}"), 400)
                return
            msg = f"Recorded → {adr.path}"
            if flags:
                msg += "  ⚠ vocabulary: " + ", ".join(f"'{f.term}'" for f in flags)
            self._send(render_surface(load_open_decisions(repo_root), notice=msg))

        def log_message(self, *a):  # quiet
            pass

    httpd = HTTPServer((host, port), Handler)
    print(f"foundry decide: http://{host}:{port}  (Ctrl-C to stop)")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nfoundry decide: stopped")
