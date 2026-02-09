"""
Configuration loader.

All settings come from environment variables (populated by .env via Docker).
"""

import os
from dataclasses import dataclass, field
from typing import Optional


def _bool(val: str) -> bool:
    return val.strip().lower() in ("true", "1", "yes")


def _list(val: str) -> list[str]:
    if not val or val.strip() == "*":
        return []  # empty = allow all
    return [x.strip() for x in val.split(",") if x.strip()]


@dataclass
class Config:
    # SimpleX CLI connection
    simplex_ws_url: str = "ws://simplex:5225"
    simplex_display_name: str = "bridge-bot"
    simplex_auto_accept: bool = True

    # Backend
    backend_type: str = "openclaw"  # openclaw, n8n, llm, http

    # OpenClaw
    openclaw_ws_url: str = "ws://localhost:18789"
    openclaw_auth_token: str = ""

    # n8n
    n8n_webhook_url: str = ""
    n8n_webhook_secret: str = ""
    n8n_timeout: int = 120

    # LLM direct
    llm_provider: str = "anthropic"
    llm_api_key: str = ""
    llm_model: str = "claude-sonnet-4-5-20250929"
    llm_system_prompt: str = "You are a helpful AI assistant communicating via SimpleX Chat."
    llm_max_tokens: int = 4096

    # HTTP
    http_endpoint_url: str = ""
    http_endpoint_method: str = "POST"
    http_endpoint_auth_header: str = ""
    http_endpoint_auth_value: str = ""
    http_timeout: int = 60

    # Whisper
    whisper_enabled: bool = True
    whisper_api_url: str = "http://whisper:9000/transcribe"
    voice_prefix: str = "[🎤 Voice]"

    # Contacts
    allowed_contacts: list[str] = field(default_factory=list)

    # Messages
    max_message_length: int = 4096
    typing_indicator_ms: int = 0
    backend_retries: int = 2
    backend_retry_delay_s: int = 3

    # Logging
    log_level: str = "INFO"

    # Health
    health_port: int = 8080


def load_config() -> Config:
    """Load configuration from environment variables."""
    return Config(
        simplex_ws_url=os.environ.get("SIMPLEX_WS_URL", "ws://simplex:5225"),
        simplex_display_name=os.environ.get("SIMPLEX_DISPLAY_NAME", "bridge-bot"),
        simplex_auto_accept=_bool(os.environ.get("SIMPLEX_AUTO_ACCEPT", "true")),

        backend_type=os.environ.get("BACKEND_TYPE", "openclaw"),

        openclaw_ws_url=os.environ.get("OPENCLAW_WS_URL", "ws://localhost:18789"),
        openclaw_auth_token=os.environ.get("OPENCLAW_AUTH_TOKEN", ""),

        n8n_webhook_url=os.environ.get("N8N_WEBHOOK_URL", ""),
        n8n_webhook_secret=os.environ.get("N8N_WEBHOOK_SECRET", ""),
        n8n_timeout=int(os.environ.get("N8N_TIMEOUT", "120")),

        llm_provider=os.environ.get("LLM_PROVIDER", "anthropic"),
        llm_api_key=os.environ.get("LLM_API_KEY", ""),
        llm_model=os.environ.get("LLM_MODEL", "claude-sonnet-4-5-20250929"),
        llm_system_prompt=os.environ.get(
            "LLM_SYSTEM_PROMPT",
            "You are a helpful AI assistant communicating via SimpleX Chat.",
        ),
        llm_max_tokens=int(os.environ.get("LLM_MAX_TOKENS", "4096")),

        http_endpoint_url=os.environ.get("HTTP_ENDPOINT_URL", ""),
        http_endpoint_method=os.environ.get("HTTP_ENDPOINT_METHOD", "POST"),
        http_endpoint_auth_header=os.environ.get("HTTP_ENDPOINT_AUTH_HEADER", ""),
        http_endpoint_auth_value=os.environ.get("HTTP_ENDPOINT_AUTH_VALUE", ""),
        http_timeout=int(os.environ.get("HTTP_TIMEOUT", "60")),

        whisper_enabled=_bool(os.environ.get("WHISPER_ENABLED", "true")),
        whisper_api_url=os.environ.get("WHISPER_API_URL", "http://whisper:9000/transcribe"),
        voice_prefix=os.environ.get("VOICE_PREFIX", "[🎤 Voice]"),

        allowed_contacts=_list(os.environ.get("ALLOWED_CONTACTS", "*")),

        max_message_length=int(os.environ.get("MAX_MESSAGE_LENGTH", "4096")),
        typing_indicator_ms=int(os.environ.get("TYPING_INDICATOR_MS", "0")),
        backend_retries=int(os.environ.get("BACKEND_RETRIES", "2")),
        backend_retry_delay_s=int(os.environ.get("BACKEND_RETRY_DELAY_S", "3")),

        log_level=os.environ.get("LOG_LEVEL", "INFO"),
        health_port=int(os.environ.get("HEALTH_PORT", "8080")),
    )
