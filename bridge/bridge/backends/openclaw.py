"""
OpenClaw (Moltbot) Backend.

Forwards messages to an OpenClaw gateway via HTTP API.
OpenClaw exposes a REST-like API on its gateway port (default 18789).
"""

import logging
import aiohttp

from bridge.config import Config
from bridge.backends import Backend

log = logging.getLogger(__name__)


class OpenClawBackend(Backend):
    def __init__(self, config: Config):
        self.ws_url = config.openclaw_ws_url
        self.auth_token = config.openclaw_auth_token
        self.timeout = aiohttp.ClientTimeout(total=300)
        self._session: aiohttp.ClientSession | None = None

        # Derive HTTP URL from WS URL for the REST endpoint
        self.http_url = self.ws_url.replace("ws://", "http://").replace("wss://", "https://")
        if not self.http_url.endswith("/"):
            self.http_url += "/"

    async def startup(self):
        self._session = aiohttp.ClientSession(timeout=self.timeout)
        log.info("OpenClaw backend initialized → %s", self.http_url)

    async def shutdown(self):
        if self._session:
            await self._session.close()

    async def send(self, message: str, contact: str, metadata: dict | None = None) -> str:
        if not self._session:
            await self.startup()

        # OpenClaw gateway accepts messages via its API
        # The exact endpoint depends on your OpenClaw version/config.
        # Common patterns:
        #   POST /api/message  (newer versions)
        #   POST /agent        (direct agent invocation)
        url = f"{self.http_url}api/message"

        headers = {"Content-Type": "application/json"}
        if self.auth_token:
            headers["Authorization"] = f"Bearer {self.auth_token}"

        payload = {
            "message": message,
            "source": "simplex",
            "contact": contact,
            "metadata": metadata or {},
        }

        try:
            async with self._session.post(url, json=payload, headers=headers) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    return data.get("response", data.get("message", str(data)))
                else:
                    body = await resp.text()
                    log.error("OpenClaw returned %d: %s", resp.status, body[:500])
                    return f"⚠️ Backend error ({resp.status})"

        except aiohttp.ClientError as e:
            log.error("OpenClaw connection failed: %s", e)
            return "⚠️ Cannot reach OpenClaw. Is the gateway running?"
