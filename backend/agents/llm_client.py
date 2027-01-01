"""OpenAI-compatible generation with explicit failures and bounded retries."""
import asyncio
import logging
from typing import Optional

from ..config import settings

logger = logging.getLogger(__name__)


class ReplyUnavailable(Exception):
    """Stable, public failure information. Never include provider response data."""

    def __init__(self, code="model_unavailable"):
        self.code = code
        super().__init__(code)


class LLMClient:
    def __init__(self):
        self._client = None
        self._config = settings.get_llm_config()

    def _get_client(self):
        if self._client is None:
            if self._config.get("api_key") in (None, "", "mock"):
                raise ReplyUnavailable()
            from openai import AsyncOpenAI

            self._client = AsyncOpenAI(
                api_key=self._config["api_key"], base_url=self._config["base_url"],
                max_retries=0, timeout=8.0,
            )
        return self._client

    async def chat(self, messages: list[dict], system: Optional[str] = None,
                   max_tokens: int = None, temperature: float = None) -> str:
        payload = [{"role": "system", "content": system}] if system else []
        payload.extend(messages)
        for attempt in range(2):
            try:
                request = self._get_client().chat.completions.create(
                    model=self._config["model"], messages=payload,
                    max_tokens=max_tokens or settings.MAX_TOKENS,
                    temperature=settings.TEMPERATURE if temperature is None else temperature,
                )
                result = await asyncio.wait_for(request, timeout=8)
                content = result.choices[0].message.content
                if not isinstance(content, str) or not content.strip():
                    raise ReplyUnavailable()
                return content.strip()
            except ReplyUnavailable:
                raise
            except Exception as exc:
                status = getattr(exc, "status_code", None)
                transient = status in (408, 429, 500, 502, 503, 504) or isinstance(
                    exc, (ConnectionError, asyncio.TimeoutError)
                ) or type(exc).__name__ in {"APIConnectionError", "APITimeoutError"}
                logger.warning("Model request failed (attempt %d)", attempt + 1)
                if attempt or not transient:
                    raise ReplyUnavailable() from None
                await asyncio.sleep(0.25)

    async def complete(self, prompt: str, max_tokens: int = 300) -> str:
        return await self.chat([{"role": "user", "content": prompt}], max_tokens=max_tokens)


_llm_client: Optional[LLMClient] = None


def get_llm_client() -> LLMClient:

    global _llm_client

    if _llm_client is None:

        _llm_client = LLMClient()

    return _llm_client
