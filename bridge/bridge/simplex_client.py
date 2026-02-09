"""
SimpleX Chat CLI WebSocket Client.

Connects to simplex-chat running in WebSocket server mode and provides
a clean async interface for sending commands and receiving events.

Protocol:
  Send:    {"corrId": "id123", "cmd": "..."}
  Receive: {"corrId": "id123", "resp": {...}}          (command response)
           {"corrId": "",      "resp": {...}}           (async event)
"""

import asyncio
import json
import logging
import random
import time
from typing import Any, Callable, Coroutine, Optional

import websockets
from websockets.asyncio.client import connect

log = logging.getLogger(__name__)


class SimplexClient:
    """Async client for SimpleX Chat CLI WebSocket API."""

    def __init__(self, ws_url: str, auto_accept: bool = True, display_name: str = "bridge-bot"):
        self.ws_url = ws_url
        self.auto_accept = auto_accept
        self.display_name = display_name
        self._ws: Optional[Any] = None
        self._pending: dict[str, asyncio.Future] = {}
        self._event_handler: Optional[Callable] = None
        self._connected = asyncio.Event()
        self._running = False

    @property
    def is_connected(self) -> bool:
        return self._ws is not None and self._connected.is_set()

    def on_event(self, handler: Callable[[dict], Coroutine]):
        """Register async handler for incoming events (messages, etc.)."""
        self._event_handler = handler

    async def connect(self):
        """Connect to SimpleX CLI and start message processing loop."""
        self._running = True
        while self._running:
            try:
                log.info("Connecting to SimpleX CLI at %s ...", self.ws_url)
                async with connect(self.ws_url, max_size=10 * 1024 * 1024) as ws:
                    self._ws = ws
                    self._connected.set()
                    log.info("Connected to SimpleX CLI")

                    # Process the initial burst of status messages
                    await self._process_messages(ws)

            except websockets.exceptions.ConnectionClosed as e:
                log.warning("SimpleX WebSocket closed: %s", e)
            except (ConnectionRefusedError, OSError) as e:
                log.warning("Cannot connect to SimpleX CLI: %s", e)
            finally:
                self._ws = None
                self._connected.clear()

            if self._running:
                delay = 5
                log.info("Reconnecting in %ds...", delay)
                await asyncio.sleep(delay)

    async def _process_messages(self, ws):
        """Read and dispatch all messages from the WebSocket."""
        async for raw in ws:
            try:
                msg = json.loads(raw)
            except json.JSONDecodeError:
                log.debug("Non-JSON message from SimpleX: %s", raw[:200])
                continue

            corr_id = msg.get("corrId", "")
            resp = msg.get("resp", {})

            # If it matches a pending command, resolve the future
            if corr_id and corr_id in self._pending:
                future = self._pending.pop(corr_id)
                if not future.done():
                    future.set_result(resp)
                continue

            # Otherwise it's an async event — dispatch to handler
            await self._dispatch_event(resp)

    async def _dispatch_event(self, resp: dict):
        """Route async events to the appropriate handler."""
        resp_type = resp.get("type", "")

        # Auto-accept contact requests
        if resp_type == "contactRequest" and self.auto_accept:
            contact_req = resp.get("contactRequest", {})
            req_id = contact_req.get("contactRequestId")
            profile = contact_req.get("localDisplayName", "unknown")
            log.info("Auto-accepting contact request from '%s' (id=%s)", profile, req_id)
            if req_id is not None:
                await self.send_command(f"/accept {profile}")

        # Auto-accept connection requests via address
        if resp_type == "contactConnecting":
            log.info("Contact connecting: %s", resp.get("contact", {}).get("localDisplayName", "?"))

        # New message received
        if resp_type in ("newChatItems",):
            if self._event_handler:
                try:
                    await self._event_handler(resp)
                except Exception:
                    log.exception("Event handler error")

        # Also handle the legacy single-item event
        if resp_type == "newChatItem":
            if self._event_handler:
                try:
                    await self._event_handler(resp)
                except Exception:
                    log.exception("Event handler error")

    async def send_command(self, cmd: str, timeout: float = 30.0) -> dict:
        """Send a CLI command and wait for the response."""
        await self._connected.wait()

        corr_id = f"bridge_{int(time.time())}_{random.randint(1000, 9999)}"
        future: asyncio.Future = asyncio.get_event_loop().create_future()
        self._pending[corr_id] = future

        payload = json.dumps({"corrId": corr_id, "cmd": cmd})
        log.debug("Sending command: %s", cmd[:120])

        try:
            await self._ws.send(payload)
            return await asyncio.wait_for(future, timeout=timeout)
        except asyncio.TimeoutError:
            self._pending.pop(corr_id, None)
            log.warning("Command timed out: %s", cmd[:80])
            return {"type": "error", "message": "timeout"}

    async def send_message(self, contact: str, text: str):
        """Send a text message to a contact."""
        # Truncate if needed
        if len(text) > 4096:
            text = text[:4090] + "\n..."

        return await self.send_command(f"@{contact} {text}")

    async def get_address(self) -> Optional[str]:
        """Get or create the bot's SimpleX address for sharing."""
        resp = await self.send_command("/address")
        if resp.get("type") == "userContactLink":
            return resp.get("contactLink", {}).get("connLinkContact", {}).get("connFullLink", "")
        # If no address exists, create one
        resp = await self.send_command("/address create")
        if resp.get("type") == "userContactLinkCreated":
            return resp.get("connLinkContact", {}).get("connFullLink", "")
        return None

    async def create_profile(self):
        """Create user profile if not already set."""
        resp = await self.send_command(f"/profile {self.display_name}")
        log.info("Profile set: %s", resp.get("type", "unknown"))

    async def stop(self):
        """Gracefully disconnect."""
        self._running = False
        if self._ws:
            await self._ws.close()
