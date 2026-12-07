"""OpenAI-compatible async client wrapper with retry/backoff and streaming."""
from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import httpx
from openai import AsyncOpenAI
from openai import RateLimitError, APIError, APITimeoutError
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from .config import Settings


def make_client(settings: Settings) -> AsyncOpenAI:
    """Create an AsyncOpenAI client.

    Works with any OpenAI-compatible endpoint via OPENAI_BASE_URL
    (OpenAI, Azure OpenAI, Groq, Together, Ollama, LM Studio, vLLM...).
    """
    if not settings.api_key:
        raise RuntimeError(
            "OPENAI_API_KEY is not set. Copy .env.example to .env and fill it in."
        )
    return AsyncOpenAI(
        api_key=settings.api_key,
        base_url=settings.base_url,
        timeout=settings.request_timeout,
        max_retries=0,  # we handle retries ourselves with tenacity
    )


# Retry only on transient errors: rate limits, timeouts, temporary failures
_RETRYABLE_EXCEPTIONS = (RateLimitError, APITimeoutError, httpx.ConnectError, httpx.ReadTimeout)


def _is_retryable(exc: BaseException) -> bool:
    return isinstance(exc, _RETRYABLE_EXCEPTIONS) or (
        isinstance(exc, APIError)
        and getattr(exc, "status_code", None) in {429, 500, 502, 503, 504}
    )


class LLM:
    """LLM wrapper with retry/backoff and optional streaming.

    Tries the primary model first, then falls back through fallback_models
    if all retries are exhausted.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client = make_client(settings)

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type(_RETRYABLE_EXCEPTIONS),
        reraise=True,
    )
    async def _chat_create(
        self, model: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> Any:
        return await self.client.chat.completions.create(
            model=model,
            messages=messages,
            tools=tools,
            tool_choice="auto",
            temperature=self.settings.temperature,
            stream=False,
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=30),
        retry=retry_if_exception_type(_RETRYABLE_EXCEPTIONS),
        reraise=True,
    )
    async def _chat_create_stream(
        self, model: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> Any:
        return await self.client.chat.completions.create(
            model=model,
            messages=messages,
            tools=tools,
            tool_choice="auto",
            temperature=self.settings.temperature,
            stream=True,
        )

    async def chat_completion(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]], stream: bool = False
    ) -> Any:
        """Create a chat completion with fallback models.

        Tries primary model, then each fallback model in order.
        """
        models = [self.settings.model] + list(self.settings.fallback_models)
        last_error: Exception | None = None

        for model in models:
            try:
                if stream:
                    return await self._chat_create_stream(model, messages, tools)
                return await self._chat_create(model, messages, tools)
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                # If it's not a retryable error after tenacity exhausted retries,
                # try the next fallback model
                continue

        if last_error:
            raise last_error
        raise RuntimeError("No models available to complete the request")


__all__ = ["LLM", "make_client", "_is_retryable"]