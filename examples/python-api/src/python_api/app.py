"""HTTP application: GET /health, /db and /peers/<alias>."""

import json
import logging
import re
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.request import urlopen

from python_api import db

SERVICE = "python-api"
PORT = 3000
ALIAS = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")

logger = logging.getLogger(SERVICE)


def peer_health(alias: str) -> tuple[int, dict[str, Any]]:
    """Call /health of another project on the shared network, by its alias."""
    if not ALIAS.match(alias):
        return HTTPStatus.BAD_REQUEST, {
            "error": "alias must be lower case letters, digits and dashes"
        }
    try:
        with urlopen(f"http://{alias}:{PORT}/health", timeout=3) as response:
            body = json.load(response)
            return HTTPStatus.OK, {
                "peer": alias,
                "status": response.status,
                "body": body,
            }
    except (OSError, ValueError):
        return HTTPStatus.BAD_GATEWAY, {"error": f"peer '{alias}' is not reachable"}


def route(path: str) -> tuple[int, dict[str, Any]]:
    """Return the HTTP status and the JSON body for a GET request path."""
    if path == "/health":
        return HTTPStatus.OK, {"status": "ok", "service": SERVICE}
    if path == "/db":
        try:
            return HTTPStatus.OK, db.info()
        except db.DatabaseError as error:
            logger.error("%s", error)
            return HTTPStatus.SERVICE_UNAVAILABLE, {"error": str(error)}
    if path.startswith("/peers/"):
        return peer_health(path.removeprefix("/peers/"))
    return HTTPStatus.NOT_FOUND, {"error": "not found"}


class Handler(BaseHTTPRequestHandler):
    """Answer GET requests with the JSON produced by route()."""

    def do_GET(self) -> None:
        """Handle one GET request."""
        status, body = route(self.path)
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, format: str, *args: Any) -> None:
        """Send the access log to the logging module instead of stderr."""
        logger.info(format, *args)


def main() -> None:
    """Serve on all interfaces, port 3000."""
    logging.basicConfig(level=logging.INFO)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
