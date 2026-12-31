"""Lightweight local web GUI for Bounty Radar (zero external dependencies).

Usage:
    python serve_gui.py              # serves on http://127.0.0.1:8765
    python serve_gui.py --port 8080
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import bounty_radar

GUI_DIR = Path(__file__).resolve().parent / "gui"


def fetch_bounties(days: int, max_comments: int, source_filters: list[str], extra_excludes: list[str]) -> dict:
    selected = bounty_radar.select_sources(source_filters or None)
    token = os.environ.get("GITHUB_TOKEN")
    since = (dt.datetime.now(dt.timezone.utc).date() - dt.timedelta(days=days)).isoformat()
    blocklist = bounty_radar.BLOCKLIST | {o.lower() for o in extra_excludes if o.strip()}

    items: list[dict] = []
    source_counts: dict[str, int] = {}
    errors: list[dict] = []

    for name, (src, strict) in selected.items():
        query = bounty_radar.build_query(src, strict, since, max_comments, blocklist)
        try:
            raw = bounty_radar.search(query, token)
        except Exception as exc:
            errors.append({"source": name, "error": str(exc)})
            source_counts[name] = 0
            continue

        filtered = bounty_radar.filter_items(raw, blocklist)
        source_counts[name] = len(filtered)
        for it in filtered:
            rec = bounty_radar.format_issue_record(name, it)
            rec["strict"] = strict
            items.append(rec)

    items.sort(key=lambda r: (r["created_at"], -r["comments"]), reverse=True)
    return {
        "since": since,
        "days": days,
        "max_comments": max_comments,
        "total": len(items),
        "sources": list(bounty_radar.SOURCES.keys()),
        "source_counts": source_counts,
        "errors": errors,
        "items": items,
    }


class Handler(BaseHTTPRequestHandler):
    def _send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path in ("/", "/index.html"):
            index_file = GUI_DIR / "index.html"
            if not index_file.is_file():
                self.send_error(404, "gui/index.html not found")
                return
            body = index_file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if parsed.path == "/api/bounties":
            qs = urllib.parse.parse_qs(parsed.query)
            try:
                days = max(1, min(365, int(qs.get("days", ["30"])[0])))
                max_comments = max(0, min(500, int(qs.get("max_comments", ["15"])[0])))
            except ValueError:
                self._send_json({"error": "days and max_comments must be integers"}, status=400)
                return
            sources = [s for s in qs.get("source", []) if s.strip()]
            excludes = [e for e in qs.get("exclude", []) if e.strip()]
            self._send_json(fetch_bounties(days, max_comments, sources, excludes))
            return

        self.send_error(404, "Not found")

    def log_message(self, format: str, *args) -> None:
        pass


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"Bounty Radar GUI running at http://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
