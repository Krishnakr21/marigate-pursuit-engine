"""A provider returns the model's answer or raises LLMUnavailable. It never makes one up."""
import json

import httpx
import pytest
from pydantic import ValidationError

from app.core.config import Settings, settings
from app.integrations.llm import provider as llm
from app.integrations.llm.provider import ChatCompletionsProvider, LLMUnavailable, get_llm_provider, llm_status

URL = "https://llm.example/v1/chat/completions"


def _reply(content: str, status: int = 200) -> httpx.Response:
    return httpx.Response(status, json={"choices": [{"message": {"content": content}}]})


def _provider(monkeypatch, *responses):
    """A provider whose HTTP calls return the given responses in order. Records request bodies."""
    provider = ChatCompletionsProvider("test", URL, "key", "test-model")
    queue, sent = list(responses), []

    async def post(body):
        sent.append(body)
        item = queue.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    async def no_wait(_):
        return None

    monkeypatch.setattr(provider, "_post", post)
    monkeypatch.setattr(llm.asyncio, "sleep", no_wait)
    return provider, sent


@pytest.mark.asyncio
async def test_returns_the_models_json(monkeypatch):
    provider, sent = _provider(monkeypatch, _reply('{"answer": 1}'))
    assert await provider.generate_json("Question") == {"answer": 1}
    assert sent[0]["model"] == "test-model"


@pytest.mark.asyncio
async def test_accepts_json_in_a_code_fence(monkeypatch):
    provider, _ = _provider(monkeypatch, _reply('```json\n{"answer": 1}\n```'))
    assert await provider.generate_json("Question") == {"answer": 1}


@pytest.mark.asyncio
@pytest.mark.parametrize("content", ["not json", "[1, 2]", "", None])
async def test_unusable_reply_is_an_error(monkeypatch, content):
    provider, _ = _provider(monkeypatch, _reply(content))
    with pytest.raises(LLMUnavailable):
        await provider.generate_json("Question")


@pytest.mark.asyncio
async def test_retries_temporary_failures(monkeypatch):
    provider, sent = _provider(
        monkeypatch, httpx.Response(503), httpx.ConnectTimeout("slow"), _reply('{"answer": 1}')
    )
    assert await provider.generate_json("Question") == {"answer": 1}
    assert len(sent) == 3


@pytest.mark.asyncio
@pytest.mark.parametrize("status", [400, 401, 404])
async def test_bad_key_or_retired_model_fails_at_once(monkeypatch, status):
    provider, sent = _provider(monkeypatch, httpx.Response(status))
    with pytest.raises(LLMUnavailable, match=f"HTTP {status}"):
        await provider.generate_json("Question")
    assert len(sent) == 1


@pytest.fixture
def configure(monkeypatch):
    def apply(**values):
        base = {
            "LLM_PROVIDER": "auto", "LLM_MODEL": None,
            "GROK_API_KEY": None, "GROQ_API_KEY": None, "OPENAI_API_KEY": None,
        }
        for name, value in {**base, **values}.items():
            monkeypatch.setattr(settings, name, value)
    return apply


@pytest.mark.parametrize("config,expected", [
    ({}, "offline"),
    ({"GROK_API_KEY": "xai-1"}, "grok"),
    ({"GROK_API_KEY": "gsk_1"}, "groq"),
    ({"GROQ_API_KEY": "gsk_1"}, "groq"),
    ({"OPENAI_API_KEY": "sk-1"}, "openai"),
    ({"LLM_PROVIDER": "openai", "OPENAI_API_KEY": "sk-1", "GROK_API_KEY": "xai-1"}, "openai"),
    ({"LLM_PROVIDER": "grok", "GROK_API_KEY": "xai-1", "GROQ_API_KEY": "gsk_1"}, "grok"),
    ({"LLM_PROVIDER": "openai"}, "offline"),
    ({"LLM_PROVIDER": "offline", "GROK_API_KEY": "xai-1"}, "offline"),
])
def test_provider_choice(configure, config, expected):
    configure(**config)
    assert get_llm_provider().name == expected
    assert llm_status()["mode"] == ("offline" if expected == "offline" else "live")


def test_model_can_be_overridden(configure):
    configure(GROQ_API_KEY="gsk_1", LLM_MODEL="some/other-model")
    assert get_llm_provider().model == "some/other-model"


def test_unsupported_provider_is_refused_at_startup():
    """It used to be accepted and silently answered with canned data."""
    with pytest.raises(ValidationError, match="not supported"):
        Settings(LLM_PROVIDER="claude")
    assert Settings(LLM_PROVIDER="mock").LLM_PROVIDER == "offline"


@pytest.mark.asyncio
async def test_request_carries_key_and_model(monkeypatch):
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(auth=request.headers["Authorization"], body=json.loads(request.content), url=str(request.url))
        return _reply('{"ok": true}')

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        llm.httpx, "AsyncClient", lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs)
    )
    await ChatCompletionsProvider("test", URL, "secret-key", "test-model").generate_json("Question")
    assert seen["url"] == URL and seen["auth"] == "Bearer secret-key"
    assert seen["body"]["messages"][1]["content"] == "Question"
