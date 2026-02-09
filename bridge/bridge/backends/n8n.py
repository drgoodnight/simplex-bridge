"""
n8n Webhook Backend.

Sends messages to an n8n webhook trigger node and returns the response.
The n8n workflow should end with a "Respond to Webhook" node.
"""

import logging
import aiohttp

from bridge.config import Config
from bridge.backends import Backend

log = logging.getLogger(__name__)


class N8nBackend(Backend):
    def __init__(self, config: Config):
        self.webhook_url = config.n8n_webhook_url
        self.secret = config.n8n_webhook_secret
        self.timeout = aiohttp.ClientTimeout(total=config.n8n_timeout)
        self._session: aiohttp.ClientSession | None = None

    async def startup(self):
        self._session = aiohttp.ClientSession(timeout=self.timeout)
        log.info("n8n backend initialized → %s", self.webhook_url)

    async def shutdown(self):
        if self._session:
            await self._session.close()

    async def send(self, message: str, contact: str, metadata: dict | None = None) -> str:
        if not self._session:
            await self.startup()

        headers = {"Content-Type": "application/json"}
        if self.secret:
            headers["X-Webhook-Secret"] = self.secret

        payload = {
            "message": message,
            "contact": contact,
            "source": "simplex",
            "metadata": metadata or {},
        }

        try:
            async with self._session.post(
                self.webhook_url, json=payload, headers=headers
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    # n8n "Respond to Webhook" typically sends {"response": "..."}
                    # but flexible to handle plain text or different structures
                    if isinstance(data, dict):
                        return data.get("response", data.get("message", data.get("output", str(data))))
                    return str(data)
                else:
                    body = await resp.text()
                    log.error("n8n returned %d: %s", resp.status, body[:500])
                    return f"⚠️ Workflow error ({resp.status})"

        except asyncio.TimeoutError:
            log.error("n8n webhook timed out after %ds", self.timeout.total)
            return "⚠️ Workflow timed out. The task may still complete in n8n."

        except aiohttp.ClientError as e:
            log.error("n8n connection failed: %s", e)
            return "⚠️ Cannot reach n8n. Is the webhook active?"


import asyncio  # noqa: E402 — needed for TimeoutError reference
