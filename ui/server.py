"""A local web UI for watching people talk.

    .venv/bin/python ui/server.py            # real people (model calls)
    .venv/bin/python ui/server.py --fake     # canned lines, no model calls

Then open http://localhost:8000.

Routes:
    /                       the first format's page
    /<format>               that format's page (ui/web/<format>/index.html)
    /static/...             files under ui/web (shared theme, widgets, format scripts)
    /faces/<id>.png         optional portraits
    /api/people             everyone who could take part
    /api/formats            the formats there are
    /api/<format>/stream    a run of that format, as server-sent events
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
WEB = HERE / "web"
STATIC_TYPES = {".html", ".js", ".css", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}
sys.path.insert(0, str(ROOT / "src"))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

from yap import load_people  # noqa: E402

from formats import FACE_TYPES, FACES, FORMATS, PEOPLE, card  # noqa: E402

FAKE = False


def _inside(base: Path, rel: str) -> Path | None:
    """`base/rel` if it's a file under `base`, else None."""
    file = (base / rel).resolve()
    return file if file.is_relative_to(base) and file.is_file() else None


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        url = urlparse(self.path)
        path = url.path.rstrip("/") or "/"
        parts = path.strip("/").split("/")
        query = {k: v[0] for k, v in parse_qs(url.query).items()}

        if path == "/":
            self._redirect(f"/{next(iter(FORMATS))}")
        elif len(parts) == 1 and parts[0] in FORMATS:
            self._file(WEB / parts[0] / "index.html")
        elif parts[0] == "static" and len(parts) > 1:
            file = _inside(WEB, "/".join(parts[1:]))
            self._file(file) if file and file.suffix in STATIC_TYPES else self._not_found()
        elif parts[0] == "faces" and len(parts) == 2:
            file = _inside(FACES, parts[1]) if FACES.is_dir() else None
            self._file(file) if file and file.suffix in FACE_TYPES else self._not_found()
        elif path == "/api/people":
            self._json([card(p) for p in load_people(PEOPLE).values()])
        elif path == "/api/formats":
            self._json([{"name": f.name, "title": f.title} for f in FORMATS.values()])
        elif len(parts) == 3 and parts[0] == "api" and parts[1] in FORMATS and parts[2] == "stream":
            self._stream(parts[1], query)
        else:
            self._not_found()

    def _stream(self, name: str, query: dict[str, str]) -> None:
        try:
            session = FORMATS[name].open(query, fake=FAKE)
        except ValueError as error:
            return self._send(HTTPStatus.BAD_REQUEST, "text/plain", str(error).encode())

        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        try:
            for event in session.events():
                self._push(event)
            self._push({"type": "done"})
        except (BrokenPipeError, ConnectionResetError):
            pass  # the page went away
        except Exception as error:  # noqa: BLE001
            print(f"{name} failed: {error!r}", file=sys.stderr)
            try:
                self._push({"type": "ended", "reason": "error"})
            except OSError:
                pass
        finally:
            session.close()

    def _push(self, data: dict[str, Any]) -> None:
        self.wfile.write(f"data: {json.dumps(data)}\n\n".encode())
        self.wfile.flush()

    def _file(self, file: Path) -> None:
        kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        if kind.startswith("text/") or kind == "application/javascript":
            kind += "; charset=utf-8"
        self._send(HTTPStatus.OK, kind, file.read_bytes())

    def _json(self, data: Any) -> None:
        self._send(HTTPStatus.OK, "application/json", json.dumps(data).encode())

    def _redirect(self, to: str) -> None:
        self.send_response(HTTPStatus.FOUND)
        self.send_header("Location", to)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _not_found(self) -> None:
        self._send(HTTPStatus.NOT_FOUND, "text/plain", b"not found")

    def _send(self, status: HTTPStatus, kind: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: Any) -> None:
        pass


def main() -> None:
    global FAKE
    parser = argparse.ArgumentParser()
    parser.add_argument("--fake", action="store_true", help="canned lines, no model calls")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    FAKE = args.fake
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"yap UI on http://localhost:{args.port}" + (" (fake people)" if FAKE else ""))
    server.serve_forever()


if __name__ == "__main__":
    main()
