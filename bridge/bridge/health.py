"""
Health Check Server.

Lightweight HTTP server for Docker healthchecks and monitoring.
"""

import asyncio
import json
import logging
from http.server import HTTPServer, BaseHTTPRequestHandler
from threading import Thread

log = logging.getLogger(__name__)


class _HealthState:
    """Shared mutable state for health reporting."""
    simplex_connected: bool = False
    backend_type: str = "unknown"
    backend_ok: bool = False
    whisper_enabled: bool = False
    messages_processed: int = 0
    last_error: str = ""


state = _HealthState()


class _HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            is_healthy = state.simplex_connected
            status = 200 if is_healthy else 503
            body = json.dumps({
                "status": "ok" if is_healthy else "degraded",
                "simplex_connected": state.simplex_connected,
                "backend_type": state.backend_type,
                "backend_ok": state.backend_ok,
                "whisper_enabled": state.whisper_enabled,
                "messages_processed": state.messages_processed,
                "last_error": state.last_error,
            })
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body.encode())
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, *args):
        pass  # Suppress default request logging


def start_health_server(port: int):
    """Start health check server in a background thread."""
    server = HTTPServer(("0.0.0.0", port), _HealthHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    log.info("Health server listening on port %d", port)
    return server
