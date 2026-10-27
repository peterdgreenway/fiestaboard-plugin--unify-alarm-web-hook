#!/usr/bin/env python3
"""Minimal Unify/UniFi webhook receiver → writes JSON state for the FiestaBoard plugin.

Usage:
  python3 webhook_receiver.py [--port 42715] [--path app_data/unify-alarm.json]

Point UniFi Protect / Network alarm webhook to:
  http://<fiestaboard-host>:42715/unify-alarm

Clear example:
  curl -X POST http://localhost:42715/unify-alarm -H 'Content-Type: application/json' \\
    -d '{"alarm": false, "name": "System", "message": "cleared"}'
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=42715)
    ap.add_argument("--path", default="app_data/unify-alarm.json")
    args = ap.parse_args()
    out = Path(args.path)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *a) -> None:
            print("[%s] %s" % (self.log_date_time_string(), fmt % a))

        def _write_state(self, payload: dict) -> None:
            out.parent.mkdir(parents=True, exist_ok=True)
            if "timestamp" not in payload:
                payload = {
                    **payload,
                    "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                }
            out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

        def do_POST(self) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(length) if length else b"{}"
            try:
                payload = json.loads(body.decode("utf-8") or "{}")
                if not isinstance(payload, dict):
                    payload = {"alarm": True, "message": str(payload)}
            except json.JSONDecodeError:
                payload = {"alarm": True, "message": body.decode("utf-8", errors="replace")[:80]}
            self._write_state(payload)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"ok":true}')

        def do_GET(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            if out.is_file():
                self.wfile.write(out.read_bytes())
            else:
                self.wfile.write(b'{"alarm":false,"name":"UniFi","message":"no state yet"}')

    print(f"Listening on :{args.port}  →  {out}")
    HTTPServer(("0.0.0.0", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
