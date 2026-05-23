from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from collections.abc import Iterable

from openai import AsyncOpenAI

from config import Settings

logger = logging.getLogger(__name__)


class OpenAIServiceError(RuntimeError):
    pass


class OpenAIService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._client = AsyncOpenAI(
            api_key=settings.openai_api_key,
            base_url=settings.openai_base_url,
            timeout=settings.openai_timeout_seconds,
            max_retries=0,
        )
        self._previous_response_ids: dict[str, str] = {}
        self._conversation_locks: defaultdict[str, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def generate_reply(self, conversation_key: str, user_input: str) -> str:
        lock = self._conversation_locks[conversation_key]
        async with lock:
            previous_response_id = self._previous_response_ids.get(conversation_key)

            for attempt in range(1, self._settings.openai_max_retries + 2):
                try:
                    request_payload = {
                        "model": self._settings.openai_model,
                        "instructions": self._settings.system_prompt,
                        "input": user_input,
                        "max_output_tokens": self._settings.openai_max_output_tokens,
                        "reasoning": {"effort": self._settings.openai_reasoning_effort},
                        "stream": False,
                    }
                    if previous_response_id:
                        request_payload["previous_response_id"] = previous_response_id

                    response = await self._client.responses.create(**request_payload)
                    text = self._extract_output_text(response)
                    if not text:
                        raise OpenAIServiceError("OpenAI returned an empty response.")

                    response_id = getattr(response, "id", None)
                    if response_id:
                        self._previous_response_ids[conversation_key] = response_id

                    return text
                except Exception as exc:
                    if attempt > self._settings.openai_max_retries or not self._is_retryable(exc):
                        logger.exception("OpenAI request failed permanently on attempt %s", attempt)
                        raise OpenAIServiceError(self._format_error_message(exc)) from exc

                    delay = self._settings.openai_retry_base_delay * (2 ** (attempt - 1))
                    logger.warning(
                        "OpenAI request failed on attempt %s, retrying in %.2fs: %s",
                        attempt,
                        delay,
                        self._format_error_message(exc),
                    )
                    await asyncio.sleep(delay)

        raise OpenAIServiceError("OpenAI request failed after retries.")

    async def reset_conversation(self, conversation_key: str) -> None:
        self._previous_response_ids.pop(conversation_key, None)

    async def reset_business_connection(self, business_connection_id: str) -> None:
        prefix = f"business:{business_connection_id}:"
        keys_to_delete = [key for key in self._previous_response_ids if key.startswith(prefix)]
        for key in keys_to_delete:
            self._previous_response_ids.pop(key, None)

    async def close(self) -> None:
        close_method = getattr(self._client, "close", None)
        if close_method is not None:
            await close_method()

    def _is_retryable(self, exc: Exception) -> bool:
        exception_name = type(exc).__name__
        if exception_name in {"APITimeoutError", "APIConnectionError"}:
            return True

        status_code = getattr(exc, "status_code", None)
        if status_code in {408, 409, 429}:
            return True
        if isinstance(status_code, int) and status_code >= 500:
            return True

        return False

    def _format_error_message(self, exc: Exception) -> str:
        status_code = getattr(exc, "status_code", None)
        if status_code:
            return f"OpenAI error {status_code}: {exc}"
        return str(exc)

    def _extract_output_text(self, response: object) -> str:
        output_text = getattr(response, "output_text", None)
        if isinstance(output_text, str) and output_text.strip():
            return output_text.strip()

        output = getattr(response, "output", None)
        if not output:
            return ""

        parts: list[str] = []
        for item in output:
            content_items = getattr(item, "content", None)
            if not content_items:
                continue
            parts.extend(self._extract_content_text(content_items))

        return "\n".join(part for part in parts if part).strip()

    def _extract_content_text(self, content_items: Iterable[object]) -> list[str]:
        parts: list[str] = []
        for content in content_items:
            content_type = getattr(content, "type", None)
            if content_type != "output_text":
                continue
            text = getattr(content, "text", None)
            if isinstance(text, str) and text.strip():
                parts.append(text.strip())
        return parts
