"""Loopback-only HTTP demo. Not a production web server."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from urllib.parse import urlsplit
import sys

from .database import QueryExecutionError, QueryRejected
from .providers import ProviderError
from .service import InputError

STATIC = Path(__file__).resolve().parent / "static"
ASSETS = {"/": ("index.html", "text/html; charset=utf-8"),
          "/index.html": ("index.html", "text/html; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript; charset=utf-8"),
          "/reports.js": ("reports.js", "text/javascript; charset=utf-8"),
          "/app.css": ("app.css", "text/css; charset=utf-8")}
MAX_BODY = 8192
REPORTS = {
    "/api/reports/holdout/before": "evaluation-ollama.json",
    "/api/reports/holdout/after": "holdout-after.json",
    "/api/reports/challenge/before": "challenge-before.json",
    "/api/reports/challenge/after": "challenge-after.json",
}


def make_server(application, port=8000):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            # Do not log question contents or model responses.
            sys.stderr.write(f"QueryLens: {fmt % args}\n")

        def send(self, status, body, content_type="application/json; charset=utf-8"):
            payload = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False, allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; script-src 'self'; "
                             "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(payload)

        def error(self, status, code, message):
            self.send(status, {"error": {"code": code, "message": message}})

        def trusted_request(self):
            # Restrict Host and Origin to prevent other browser origins from using the local model.
            expected_port = self.server.server_port
            allowed_hosts = {f"127.0.0.1:{expected_port}", f"localhost:{expected_port}"}
            if expected_port == 80:
                allowed_hosts.update({"127.0.0.1", "localhost"})
            host = self.headers.get("Host", "")
            origin = self.headers.get("Origin")
            return host in allowed_hosts and (origin is None or origin == f"http://{host}")

        def do_GET(self):
            if not self.trusted_request():
                self.error(403, "origin_rejected", "Open QueryLens using its local address.")
                return
            path = urlsplit(self.path).path
            if path == "/api/health":
                self.send(200, application.health())
            elif path == "/api/model":
                try:
                    self.send(200, application.providers["ollama"].status())
                except ProviderError as exc:
                    self.error(503, "model_unavailable", str(exc))
            elif path == "/api/catalog":
                try:
                    self.send(200, application.catalog())
                except (QueryExecutionError, QueryRejected):
                    self.error(500, "database_unavailable", "The demo database could not be read.")
            elif path in REPORTS:
                # Only expose the four published runs, never arbitrary local output paths.
                try:
                    self.send(200, (STATIC.parent.parent / "artifacts" / REPORTS[path]).read_bytes())
                except FileNotFoundError:
                    self.error(404, "not_found", "The saved run is missing from this copy of QueryLens.")
            elif path in ASSETS:
                name, content_type = ASSETS[path]
                try:
                    self.send(200, (STATIC / name).read_bytes(), content_type)
                except FileNotFoundError:
                    self.error(404, "not_found", "This demo asset could not be found.")
            else:
                self.error(404, "not_found", "This endpoint does not exist.")

        def do_POST(self):
            if not self.trusted_request():
                self.error(403, "origin_rejected", "Requests must come from the local QueryLens page.")
                return
            if urlsplit(self.path).path != "/api/query":
                self.error(404, "not_found", "This endpoint does not exist.")
                return
            if self.headers.get_content_type() != "application/json":
                self.error(415, "content_type", "Send a JSON request body.")
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self.error(400, "invalid_request", "Invalid content length.")
                return
            if not 0 < length <= MAX_BODY:
                self.error(413, "body_size", "The request body must be between 1 and 8,192 bytes.")
                return
            try:
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict) or set(payload) - {"question", "mode"}:
                    raise InputError("The JSON body must contain question and optionally mode.")
                self.send(200, application.ask(payload.get("question"), payload.get("mode")))
            except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):
                self.error(400, "invalid_json", "The request body is not valid JSON.")
            except InputError as exc:
                self.error(400, "invalid_question", str(exc))
            except ProviderError as exc:
                self.error(503, "model_unavailable", str(exc))
            except QueryRejected as exc:
                self.error(422, "query_rejected", str(exc))
            except QueryExecutionError as exc:
                self.error(422, "query_failed", str(exc))

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)
