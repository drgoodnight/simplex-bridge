"""
Message Handler.

Parses incoming SimpleX events, extracts message content (text, voice, files),
performs voice transcription if enabled, and routes to the configured backend.
"""

import asyncio
import logging
import os
from typing import Optional

import aiohttp

from bridge.config import Config
from bridge.simplex_client import SimplexClient
from bridge.backends import Backend

log = logging.getLogger(__name__)


class MessageHandler:
    """Processes incoming SimpleX messages and routes them to backends."""

    def __init__(self, config: Config, simplex: SimplexClient, backend: Backend):
        self.config = config
        self.simplex = simplex
        self.backend = backend
        self._whisper_session: Optional[aiohttp.ClientSession] = None

    async def startup(self):
        if self.config.whisper_enabled:
            self._whisper_session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=120)
            )

    async def shutdown(self):
        if self._whisper_session:
            await self._whisper_session.close()

    async def handle_event(self, event: dict):
        """
        Main event handler — called by SimplexClient for each incoming event.

        SimpleX CLI sends events in various formats depending on version.
        We handle both newChatItems (batch) and newChatItem (single).
        """
        event_type = event.get("type", "")

        if event_type == "newChatItems":
            items = event.get("chatItems", [])
            for item_wrapper in items:
                await self._process_chat_item(item_wrapper)

        elif event_type == "newChatItem":
            await self._process_chat_item(event)

    async def _process_chat_item(self, item_data: dict):
        """Process a single chat item from SimpleX."""
        chat_item = item_data.get("chatItem", item_data)
        chat_info = chat_item.get("chatInfo", item_data.get("chatInfo", {}))

        # Extract contact info
        contact = self._extract_contact(chat_info, chat_item)
        if not contact:
            log.debug("Ignoring message without contact info")
            return

        # Check allowlist
        if self.config.allowed_contacts and contact not in self.config.allowed_contacts:
            log.info("Ignoring message from non-allowed contact: %s", contact)
            return

        # Extract message content
        content = chat_item.get("chatItem", chat_item)
        msg_content = content.get("content", content.get("msgContent", {}))
        if isinstance(msg_content, dict):
            msg_content = msg_content.get("msgContent", msg_content)

        text = self._extract_text(msg_content)
        voice_file = self._extract_voice_file(msg_content, content)
        file_info = self._extract_file(content)

        # Skip if no actionable content
        if not text and not voice_file:
            log.debug("No text or voice content from %s", contact)
            return

        # Handle voice messages
        if voice_file and self.config.whisper_enabled:
            transcription = await self._transcribe(voice_file)
            if transcription:
                prefix = self.config.voice_prefix
                text = f"{prefix} {transcription}"
            elif not text:
                text = "[Voice message received but transcription failed]"

        if not text:
            return

        log.info("Message from %s: %s", contact, text[:100])

        # Build metadata for the backend
        metadata = {"contact": contact, "source": "simplex"}
        if file_info:
            metadata["file"] = file_info
        if voice_file:
            metadata["voice_file"] = voice_file

        # Route to backend with retry
        response = await self._send_with_retry(text, contact, metadata)

        if response:
            # Send response back to SimpleX contact
            await self.simplex.send_message(contact, response)

    def _extract_contact(self, chat_info: dict, chat_item: dict) -> Optional[str]:
        """Extract the contact display name from various event structures."""
        # Try direct contact info
        contact_info = chat_info.get("contact", chat_info.get("chatInfo", {}))
        if isinstance(contact_info, dict):
            name = contact_info.get("localDisplayName")
            if name:
                return name

        # Try nested structures
        for key in ("chatInfo", "directChat"):
            sub = chat_info.get(key, {})
            if isinstance(sub, dict):
                contact_data = sub.get("contact", {})
                if isinstance(contact_data, dict):
                    name = contact_data.get("localDisplayName")
                    if name:
                        return name

        # Try chatItem level
        meta = chat_item.get("meta", {})
        if isinstance(meta, dict):
            return meta.get("contact", meta.get("localDisplayName"))

        return None

    def _extract_text(self, msg_content: dict) -> Optional[str]:
        """Extract text content from message."""
        if isinstance(msg_content, str):
            return msg_content

        if isinstance(msg_content, dict):
            # Standard text message
            text = msg_content.get("text")
            if text:
                return text

            # Message content type check
            content_type = msg_content.get("type", "")
            if content_type in ("text", "msgText"):
                return msg_content.get("text", "")

        return None

    def _extract_voice_file(self, msg_content: dict, chat_item: dict) -> Optional[str]:
        """Extract voice message file path."""
        if not isinstance(msg_content, dict):
            return None

        content_type = msg_content.get("type", "")
        if content_type != "voice":
            # Also check for file messages with voice flag
            file_info = chat_item.get("file", msg_content.get("file", {}))
            if isinstance(file_info, dict) and not file_info.get("voice"):
                return None

        # Get the file path
        file_info = chat_item.get("file", msg_content.get("file", {}))
        if isinstance(file_info, dict):
            file_path = file_info.get("filePath")
            if file_path:
                # Map to the shared volume path
                if not file_path.startswith("/"):
                    file_path = f"/simplex-files/{file_path}"
                if os.path.isfile(file_path):
                    return file_path
                # Try alternate location
                alt_path = f"/simplex-files/{os.path.basename(file_path)}"
                if os.path.isfile(alt_path):
                    return alt_path

        return None

    def _extract_file(self, chat_item: dict) -> Optional[dict]:
        """Extract general file info (non-voice)."""
        file_info = chat_item.get("file", {})
        if isinstance(file_info, dict) and file_info.get("filePath"):
            return {
                "path": file_info.get("filePath"),
                "name": file_info.get("fileName", ""),
                "size": file_info.get("fileSize", 0),
            }
        return None

    async def _transcribe(self, audio_path: str) -> Optional[str]:
        """Send audio to Whisper service for transcription."""
        if not self._whisper_session:
            log.warning("Whisper session not initialized")
            return None

        try:
            payload = {"file_path": audio_path}
            async with self._whisper_session.post(
                self.config.whisper_api_url, json=payload
            ) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    text = data.get("text", "").strip()
                    if text:
                        log.info("Transcribed voice (%s): %s", data.get("language", "?"), text[:80])
                        return text
                else:
                    body = await resp.text()
                    log.error("Whisper returned %d: %s", resp.status, body[:200])

        except Exception:
            log.exception("Whisper transcription failed")

        return None

    async def _send_with_retry(self, message: str, contact: str, metadata: dict) -> Optional[str]:
        """Send to backend with configurable retry."""
        last_error = None
        for attempt in range(1, self.config.backend_retries + 1):
            try:
                return await self.backend.send(message, contact, metadata)
            except Exception as e:
                last_error = e
                log.warning(
                    "Backend attempt %d/%d failed: %s",
                    attempt, self.config.backend_retries, e,
                )
                if attempt < self.config.backend_retries:
                    await asyncio.sleep(self.config.backend_retry_delay_s)

        log.error("All backend attempts failed: %s", last_error)
        return "⚠️ Backend temporarily unavailable. Please try again."
