import asyncio
import json
import logging
import re
import time
from typing import Any

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

RETRY_STATUSES = {429, 500, 502, 503, 504}


class LLMUnavailable(RuntimeError):
    """
    No usable model output: no key is configured, the call failed, or the reply was not JSON.

    Agents catch this and build their output from the account's own data, marking the result
    "offline". Nothing in the system answers a failed call with invented content.
    """


class BaseLLMProvider:
    name = "none"
    model: str | None = None
    is_live = False

    async def generate_json(self, prompt: str, schema: dict[str, Any] | None = None) -> dict[str, Any]:
        raise NotImplementedError


class OfflineLLMProvider(BaseLLMProvider):
    """Used when no API key is configured."""

    name = "offline"

    async def generate_json(self, prompt: str, schema: dict[str, Any] | None = None) -> dict[str, Any]:
        raise LLMUnavailable("No language model is configured")


class ChatCompletionsProvider(BaseLLMProvider):
    """Client for any OpenAI-compatible chat completions API."""

    is_live = True

    def __init__(self, name: str, endpoint: str, api_key: str, model: str, max_retries: int = 2):
        self.name = name
        self.endpoint = endpoint
        self.api_key = api_key
        self.model = model
        self.max_retries = max_retries

    async def _post(self, body: dict[str, Any]) -> httpx.Response:
        async with httpx.AsyncClient(timeout=30.0) as client:
            return await client.post(
                self.endpoint,
                headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                json=body,
            )

    async def generate_json(self, prompt: str, schema: dict[str, Any] | None = None) -> dict[str, Any]:
        body = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are the Marigate pursuit assistant. Reply with one JSON object and nothing else. "
                        "Use only facts given to you. If something is not given, leave it out."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            "response_format": {"type": "json_object"},
        }
        start = time.monotonic()
        problem = "no attempt was made"
        for attempt in range(self.max_retries + 1):
            if attempt:
                await asyncio.sleep(0.5 * 2 ** (attempt - 1))
            try:
                response = await self._post(body)
            except httpx.HTTPError as exc:
                problem = f"request failed ({type(exc).__name__})"
                logger.warning(f"{self.name} {problem}, attempt {attempt + 1}/{self.max_retries + 1}")
                continue

            if response.status_code == 200:
                output = _parse_json_reply(response)
                logger.info(f"{self.name} ({self.model}) replied in {(time.monotonic() - start) * 1000:.0f}ms")
                return output

            problem = f"HTTP {response.status_code}"
            logger.warning(f"{self.name} returned {problem}, attempt {attempt + 1}/{self.max_retries + 1}")
            if response.status_code not in RETRY_STATUSES:
                break  # a bad key or a retired model will not fix itself
        raise LLMUnavailable(f"{self.name} ({self.model}) gave no usable reply: {problem}")


def _parse_json_reply(response: httpx.Response) -> dict[str, Any]:
    try:
        content = response.json()["choices"][0]["message"]["content"]
        fenced = re.fullmatch(r"\s*```(?:json)?\s*(.*?)\s*```\s*", content, flags=re.DOTALL)
        output = json.loads(fenced.group(1) if fenced else content)
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise LLMUnavailable("The model's reply was not valid JSON") from exc
    if not isinstance(output, dict):
        raise LLMUnavailable("The model's reply was not a JSON object")
    return output


def _groq(key: str) -> ChatCompletionsProvider:
    return ChatCompletionsProvider(
        "groq", "https://api.groq.com/openai/v1/chat/completions", key, settings.LLM_MODEL or "openai/gpt-oss-120b"
    )


def _xai(key: str) -> ChatCompletionsProvider:
    return ChatCompletionsProvider(
        "grok", "https://api.x.ai/v1/chat/completions", key, settings.LLM_MODEL or "grok-4.7"
    )


def _openai(key: str) -> ChatCompletionsProvider:
    return ChatCompletionsProvider(
        "openai", "https://api.openai.com/v1/chat/completions", key, settings.LLM_MODEL or "gpt-6-luna"
    )


def get_llm_provider() -> BaseLLMProvider:
    choice = settings.LLM_PROVIDER
    if choice == "offline":
        return OfflineLLMProvider()

    # GROK_API_KEY has always accepted a Groq key too; the two are told apart by prefix.
    grok_key = settings.GROK_API_KEY or ""
    groq_key = settings.GROQ_API_KEY or (grok_key if grok_key.startswith("gsk_") else "")
    xai_key = "" if grok_key.startswith("gsk_") else grok_key

    if choice in ("auto", "grok", "groq"):
        # "grok" and "groq" are easily confused, so either name uses whichever key is present.
        if groq_key and (choice != "grok" or not xai_key):
            return _groq(groq_key)
        if xai_key:
            return _xai(xai_key)
    if choice in ("auto", "openai") and settings.OPENAI_API_KEY:
        return _openai(settings.OPENAI_API_KEY)

    if choice != "auto":
        logger.warning(f"LLM_PROVIDER is '{choice}' but its API key is not set. Running offline.")
    return OfflineLLMProvider()


def llm_status() -> dict[str, Any]:
    provider = get_llm_provider()
    return {
        "mode": "live" if provider.is_live else "offline",
        "provider": provider.name,
        "model": provider.model,
    }
