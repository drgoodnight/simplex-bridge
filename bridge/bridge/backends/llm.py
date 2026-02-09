"""
Direct LLM Backend.

Sends messages directly to Anthropic or OpenAI APIs without an orchestration layer.
Maintains a simple per-contact conversation history in memory.
"""

import logging
from collections import defaultdict

from bridge.config import Config
from bridge.backends import Backend

log = logging.getLogger(__name__)

# Max history entries per contact (to manage token usage)
MAX_HISTORY = 20


class LLMBackend(Backend):
    def __init__(self, config: Config):
        self.provider = config.llm_provider.lower()
        self.api_key = config.llm_api_key
        self.model = config.llm_model
        self.system_prompt = config.llm_system_prompt
        self.max_tokens = config.llm_max_tokens
        self._histories: dict[str, list[dict]] = defaultdict(list)
        self._client = None

    async def startup(self):
        if self.provider == "anthropic":
            import anthropic
            self._client = anthropic.AsyncAnthropic(api_key=self.api_key)
        elif self.provider == "openai":
            import openai
            self._client = openai.AsyncOpenAI(api_key=self.api_key)
        else:
            raise ValueError(f"Unknown LLM provider: {self.provider}")

        log.info("LLM backend initialized: %s / %s", self.provider, self.model)

    async def shutdown(self):
        if hasattr(self._client, "close"):
            await self._client.close()

    async def send(self, message: str, contact: str, metadata: dict | None = None) -> str:
        if not self._client:
            await self.startup()

        # Handle /reset command
        if message.strip().lower() in ("/reset", "/new", "/clear"):
            self._histories[contact] = []
            return "🔄 Conversation reset."

        # Add user message to history
        history = self._histories[contact]
        history.append({"role": "user", "content": message})

        # Trim history
        if len(history) > MAX_HISTORY * 2:
            history[:] = history[-MAX_HISTORY * 2:]

        try:
            if self.provider == "anthropic":
                response = await self._call_anthropic(history)
            else:
                response = await self._call_openai(history)

            # Add assistant response to history
            history.append({"role": "assistant", "content": response})
            return response

        except Exception as e:
            log.exception("LLM API call failed")
            return f"⚠️ LLM error: {e}"

    async def _call_anthropic(self, history: list[dict]) -> str:
        resp = await self._client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=self.system_prompt,
            messages=history,
        )
        return resp.content[0].text

    async def _call_openai(self, history: list[dict]) -> str:
        messages = [{"role": "system", "content": self.system_prompt}] + history
        resp = await self._client.chat.completions.create(
            model=self.model,
            max_tokens=self.max_tokens,
            messages=messages,
        )
        return resp.choices[0].message.content
