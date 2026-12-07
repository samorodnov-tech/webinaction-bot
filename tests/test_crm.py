"""Отправка заявок в CRM: формат данных и поведение при ошибках, без интернета.

Вместо настоящей CRM поднимаем крошечный aiohttp-сервер на localhost.
"""
import logging
import socket

import pytest
from aiohttp import web

from utils.crm import CrmClient, build_lead_payload


def unused_port() -> int:
    """Свободный порт на localhost: ОС выдаёт его на сокет с портом 0."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def test_payload_maps_bot_keys_to_crm():
    payload = build_lead_payload(
        user_id=100, username="nikita_dev", name="Никита", project_type="automation",
        description="x" * 3000, contact="@nikita_dev", budget="lt30",
    )
    assert payload["service"] == "AUTOMATION"
    assert payload["budget"] == "до 30 тыс. ₽"
    assert payload["telegramUserId"] == "100"
    assert len(payload["description"]) == 2000  # лимит CRM


def test_payload_unknown_type_old_budget_and_no_username():
    payload = build_lead_payload(
        user_id=1, username=None, name="А", project_type="weird",
        description="d", contact="c", budget="lt50",
    )
    assert payload["service"] == "OTHER"
    assert payload["budget"] == "до 50 тыс. ₽"  # старые варианты бюджета тоже понимаем
    assert "username" not in payload


def test_disabled_without_url_or_key():
    assert not CrmClient("", "key").enabled
    assert not CrmClient("https://crm.test", "").enabled
    CrmClient().submit({"x": 1})  # выключенный клиент ничего не делает и не падает


@pytest.fixture
async def fake_crm():
    """CRM-заглушка: отвечает по очереди кодами из списка replies и запоминает запросы."""
    calls, replies = [], []

    async def leads(request):
        calls.append((request.headers.get("X-Api-Key"), await request.json()))
        status = replies.pop(0) if replies else 201
        return web.json_response({"clientId": 1, "orderId": 2}, status=status)

    app = web.Application()
    app.router.add_post("/leads", leads)
    runner = web.AppRunner(app)
    await runner.setup()
    port = unused_port()
    await web.TCPSite(runner, "127.0.0.1", port).start()
    yield f"http://127.0.0.1:{port}/", calls, replies
    await runner.cleanup()


async def test_send_ok_with_key(fake_crm):
    url, calls, _ = fake_crm
    crm = CrmClient(url, "secret", retry_delay=0)
    assert await crm.send({"name": "Никита"}) == {"clientId": 1, "orderId": 2}
    assert calls == [("secret", {"name": "Никита"})]


async def test_server_error_is_retried(fake_crm):
    url, calls, replies = fake_crm
    replies.append(503)  # сервер ещё просыпается
    result = await CrmClient(url, "secret", retry_delay=0).send({"a": 1})
    assert result is not None and len(calls) == 2


async def test_bad_request_is_not_retried(fake_crm, caplog):
    url, calls, replies = fake_crm
    replies.append(400)
    caplog.set_level(logging.ERROR)
    assert await CrmClient(url, "secret", retry_delay=0).send({"a": 1}) is None
    assert len(calls) == 1
    assert "CRM отклонила" in caplog.text


async def test_unreachable_crm_does_not_raise(caplog):
    caplog.set_level(logging.ERROR)
    crm = CrmClient(f"http://127.0.0.1:{unused_port()}", "k", timeout=2, retry_delay=0)
    assert await crm.send({"a": 1}) is None
    assert "сохранена только в базе бота" in caplog.text


async def test_submit_runs_in_background_and_close_waits(fake_crm):
    url, calls, _ = fake_crm
    crm = CrmClient(url, "secret", retry_delay=0)
    crm.submit({"n": 1})
    assert calls == []  # submit вернулся сразу, не дожидаясь CRM
    await crm.close()
    assert len(calls) == 1
