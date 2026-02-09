"""
Custom HTTP Backend.

Forwards messages to any HTTP endpoint that accepts JSON and returns a response.
Flexible enough to integrate with any REST API.
"""

import logging
import aiohttp

from bridge.config import Config
from bridge.backends import Backend

log = logging.getLogger(__name__)


class HTTPBackend(Backend):
    def __init__(self, config: Config):
        self.url = config.http_endpoint_url
        self.method = config.http_endpoint_method.upper()
        self.auth_header = config.http_endpoint_auth_header
        self.auth_value = config.http_endpoint_auth_value
        self.timeout = aiohttp.ClientTimeout(total=config.http_timeout)
        self._session: aiohttp.ClientSession | None = None

    async def startup(self):
        self._session = aiohttp.ClientSession(timeout=self.timeout)
        log.info("HTTP backend initialized → %s %s", self.method, self.url)

    async def shutdown(self):
        if self._session:
            await self._session.close()

    async def send(self, message: str, contact: str, metadata: dict | None = None) -> str:
        if not self._session:
            await self.startup()

        headers = {"Content-Type": "application/json"}
        if self.auth_header and self.auth_value:
            headers[self.auth_header] = self.auth_value

        payload = {
            "message": message,
            "contact": contact,
            "source": "simplex",
            "metadata": metadata or {},
        }

        try:
            async with self._session.request(
                self.method, self.url, json=payload, headers=headers
            ) as resp:
                if resp.status == 200:
                    content_type = resp.headers.get("Content-Type", "")
                    if "json" in content_type:
                        data = await resp.json()
                        if isinstance(data, dict):
                            return data.get("response", data.get("message", data.get("output", str(data))))
                        return str(data)
                    else:
                        return await resp.text()
                else:
                    body = await resp.text()
                    log.error("HTTP backend returned %d: %s", resp.status, body[:500])
                    return f"⚠️ Backend error ({resp.status})"

        except aiohttp.ClientError as e:
            log.error("HTTP backend failed: %s", e)
            return "⚠️ Cannot reach backend endpoint."
