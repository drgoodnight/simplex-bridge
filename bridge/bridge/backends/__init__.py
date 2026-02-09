"""
Backend registry and base class.

Each backend implements a simple interface:
  async def send(message: str, contact: str, metadata: dict) -> str
"""

from abc import ABC, abstractmethod
from typing import Optional

from bridge.config import Config


class Backend(ABC):
    """Base class for all message backends."""

    @abstractmethod
    async def send(self, message: str, contact: str, metadata: dict | None = None) -> str:
        """
        Send a message to the backend and return the response text.

        Args:
            message:  The user's message (text or transcribed voice)
            contact:  SimpleX display name of the sender
            metadata: Optional dict with extra info (file paths, etc.)

        Returns:
            Response text to send back to the user via SimpleX.
        """
        ...

    async def startup(self):
        """Called once when the bridge starts."""
        pass

    async def shutdown(self):
        """Called once when the bridge stops."""
        pass


def create_backend(config: Config) -> Backend:
    """Factory: create the appropriate backend from config."""
    backend_type = config.backend_type.lower()

    if backend_type == "openclaw":
        from bridge.backends.openclaw import OpenClawBackend
        return OpenClawBackend(config)

    elif backend_type == "n8n":
        from bridge.backends.n8n import N8nBackend
        return N8nBackend(config)

    elif backend_type == "llm":
        from bridge.backends.llm import LLMBackend
        return LLMBackend(config)

    elif backend_type == "http":
        from bridge.backends.http import HTTPBackend
        return HTTPBackend(config)

    else:
        raise ValueError(f"Unknown backend type: {backend_type}")
