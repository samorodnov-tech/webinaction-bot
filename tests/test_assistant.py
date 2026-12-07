"""ИИ-помощник без сети: вместо Claude API — фейковый клиент, который запоминает запросы."""
from types import SimpleNamespace

import anthropic
import httpx2
import pytest

from utils.assistant import (
    LIMIT_REACHED,
    MODEL,
    REFUSED,
    UNAVAILABLE,
    AiAssistant,
    build_system_prompt,
)


def reply(text="Лендинг стоит 25–45 тыс. ₽.", stop_reason="end_turn"):
    content = [SimpleNamespace(type="thinking", thinking="")]
    if text:
        content.append(SimpleNamespace(type="text", text=text))
    usage = SimpleNamespace(input_tokens=10, cache_read_input_tokens=0, output_tokens=5)
    return SimpleNamespace(content=content, stop_reason=stop_reason, usage=usage)


class FakeClient:
    def __init__(self, *replies):
        self.calls = []
        self.replies = list(replies) or [reply()]
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    async def _create(self, **kwargs):
        self.calls.append(kwargs)
        result = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]
        if isinstance(result, Exception):
            raise result
        return result


def api_error(cls, status):
    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    response = httpx2.Response(status, request=request)
    return cls("boom", response=response, body=None)


def test_system_prompt_built_from_content():
    prompt = build_system_prompt()
    assert "Telegram-боты" in prompt and "15–30 тыс. ₽" in prompt  # услуги и цены
    assert "Нужно ли готовое техническое задание?" in prompt  # FAQ
    assert "Flowboard" in prompt  # кейсы
    assert "<b>" not in prompt  # HTML из content.py вычищен
    assert prompt == build_system_prompt()  # детерминированный, иначе кэш не сработает


async def test_disabled_without_key():
    assistant = AiAssistant("")
    assert not assistant.enabled
    assert await assistant.ask(1, "Сколько стоит сайт?") == UNAVAILABLE


async def test_ask_sends_request_and_returns_text():
    client = FakeClient()
    assistant = AiAssistant(client=client)
    answer = await assistant.ask(1, "  Сколько стоит лендинг?  ")
    assert answer == "Лендинг стоит 25–45 тыс. ₽."
    call = client.calls[0]
    assert call["model"] == MODEL
    assert call["messages"] == [{"role": "user", "content": "Сколько стоит лендинг?"}]
    assert call["system"][0]["cache_control"] == {"type": "ephemeral"}
    assert call["output_config"] == {"effort": "low"}
    assert call["fallbacks"] == "default"


async def test_history_is_short_and_per_user():
    client = FakeClient()
    assistant = AiAssistant(client=client)
    for i in range(5):
        await assistant.ask(1, f"вопрос {i}")
    await assistant.ask(2, "другой человек")
    last_for_1 = client.calls[4]["messages"]
    assert len(last_for_1) == 7  # 3 прошлые пары + новый вопрос
    assert last_for_1[0] == {"role": "user", "content": "вопрос 1"}
    assert client.calls[5]["messages"] == [{"role": "user", "content": "другой человек"}]

    assistant.forget(1)
    await assistant.ask(1, "заново")
    assert client.calls[6]["messages"] == [{"role": "user", "content": "заново"}]


async def test_long_question_is_trimmed():
    client = FakeClient()
    await AiAssistant(client=client).ask(1, "а" * 5000)
    assert len(client.calls[0]["messages"][0]["content"]) == 1000


async def test_daily_limit():
    client = FakeClient()
    assistant = AiAssistant(client=client, daily_limit=2)
    await assistant.ask(1, "раз")
    await assistant.ask(1, "два")
    assert await assistant.ask(1, "три") == LIMIT_REACHED
    assert len(client.calls) == 2  # лишний вопрос в API не ушёл
    assert await assistant.ask(2, "у другого свой лимит") != LIMIT_REACHED


@pytest.mark.parametrize(
    "error",
    [
        api_error(anthropic.RateLimitError, 429),
        api_error(anthropic.InternalServerError, 500),
        api_error(anthropic.AuthenticationError, 401),
        anthropic.APIConnectionError(
            request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
        ),
    ],
)
async def test_api_errors_give_friendly_answer(error):
    assistant = AiAssistant(client=FakeClient(error))
    assert await assistant.ask(1, "Сколько стоит бот?") == UNAVAILABLE


async def test_refusal_and_empty_answer_not_saved_to_history():
    client = FakeClient(reply(stop_reason="refusal"), reply(text=""), reply())
    assistant = AiAssistant(client=client)
    assert await assistant.ask(1, "плохой вопрос") == REFUSED
    assert await assistant.ask(1, "пустой ответ") == UNAVAILABLE
    await assistant.ask(1, "нормальный вопрос")
    assert client.calls[2]["messages"] == [{"role": "user", "content": "нормальный вопрос"}]
