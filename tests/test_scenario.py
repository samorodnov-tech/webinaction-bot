"""Сквозной сценарий без интернета: подменяем сетевую сессию бота «фейковой».

Апдейты подаём прямо в Dispatcher, а все запросы бота к Telegram записываются в список.
Так проверяем всю цепочку /start → заявка → сообщение админу без настоящего токена.
"""
import itertools
import logging
from datetime import datetime

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.exceptions import TelegramForbiddenError
from aiogram.methods import CopyMessage, EditMessageMedia, SendMessage, SendPhoto
from aiogram.types import Chat, Message, MessageId, PhotoSize, Update

from bot import create_dispatcher
from config import Config
from handlers import get_routers
from handlers.lead_form import STEP_STATES, next_index, previous_index
from keyboards.callbacks import LeadCb, MenuCb
from states import LeadForm
from utils.broadcast import broadcast
from utils.crm import CrmClient

ADMIN_ID = 999


def env_dp_bot(session):
    return session.dp, session.bot
USER = {"id": 100, "is_bot": False, "first_name": "Никита", "username": "nikita_dev"}


class RecordingCrm(CrmClient):
    """CRM без сети: просто запоминает, что бот попытался отправить."""

    def __init__(self):
        super().__init__("https://crm.test", "key")
        self.sent = []

    def submit(self, payload):
        self.sent.append(payload)


class FakeSession(BaseSession):
    def __init__(self):
        super().__init__()
        self.requests = []
        self.blocked_chats = set()
        self._ids = itertools.count(1000)

    async def make_request(self, bot, method, timeout=None):
        self.requests.append(method)
        chat_id = getattr(method, "chat_id", None)
        if chat_id in self.blocked_chats:
            raise TelegramForbiddenError(method=method, message="Forbidden: bot was blocked")
        if isinstance(method, SendMessage):
            return Message(
                message_id=next(self._ids), date=datetime.now(),
                chat=Chat(id=method.chat_id, type="private"), text=method.text,
            )
        if isinstance(method, (SendPhoto, EditMessageMedia)):
            chat = Chat(id=method.chat_id or 0, type="private")
            caption = method.caption if isinstance(method, SendPhoto) else method.media.caption
            return Message(
                message_id=next(self._ids), date=datetime.now(), chat=chat, caption=caption,
                photo=[PhotoSize(file_id="FILE_ID", file_unique_id="u", width=1, height=1)],
            )
        if isinstance(method, CopyMessage):
            return MessageId(message_id=next(self._ids))
        return True

    async def close(self):
        pass

    async def stream_content(self, *args, **kwargs):  # pragma: no cover
        yield b""

    def sent_texts(self, chat_id=None):
        out = []
        for r in self.requests:
            if isinstance(r, (SendMessage, SendPhoto)) and chat_id in (None, r.chat_id):
                out.append(r.text if isinstance(r, SendMessage) else r.caption)
        return out


@pytest.fixture
async def env(db):
    session = FakeSession()
    bot = Bot("42:TEST", session=session)
    session.crm = RecordingCrm()
    config = Config(bot_token="42:TEST", admin_id=ADMIN_ID, db_path=db.path)
    dp = create_dispatcher(db, config, session.crm)
    session.dp, session.bot = dp, bot
    counter = itertools.count(1)

    async def send_text(text, user=USER):
        upd = {"update_id": next(counter), "message": {
            "message_id": next(counter), "date": 1, "chat": {"id": user["id"], "type": "private"},
            "from": user, "text": text}}
        await dp.feed_update(bot, Update.model_validate(upd, context={"bot": bot}))

    async def press(data, user=USER):
        upd = {"update_id": next(counter), "callback_query": {
            "id": str(next(counter)), "from": user, "chat_instance": "x", "data": data.pack(),
            "message": {"message_id": 1, "date": 1, "chat": {"id": user["id"], "type": "private"},
                        "from": {"id": 42, "is_bot": True, "first_name": "Bot"}, "text": "..."}}}
        await dp.feed_update(bot, Update.model_validate(upd, context={"bot": bot}))

    async def state_of(user_id=USER["id"]):
        return await dp.fsm.get_context(bot, user_id, user_id).get_state()

    yield session, send_text, press, state_of
    # Роутер можно подключить только к одному Dispatcher — отцепляем после теста
    for router in get_routers():
        router._parent_router = None


def test_step_navigation_order():
    assert STEP_STATES[0] == LeadForm.name.state
    assert previous_index(LeadForm.name.state) == 0  # с первого шага назад некуда
    assert previous_index(LeadForm.confirm.state) == STEP_STATES.index(LeadForm.contact.state)
    assert next_index(LeadForm.confirm.state) == len(STEP_STATES) - 1


async def test_full_lead_scenario(env, db, caplog):
    session, send_text, press, state_of = env
    caplog.set_level(logging.ERROR)

    await send_text("/start")
    assert any("WEB IN ACTION" in t for t in session.sent_texts(100))
    assert await db.get_active_user_ids() == [100]

    await press(MenuCb(action="lead"))
    assert await state_of() == LeadForm.name.state

    await send_text("Н1")  # невалидное имя — остаёмся на шаге
    assert await state_of() == LeadForm.name.state
    await send_text("Никита")
    assert await state_of() == LeadForm.project_type.state

    await send_text("сайт")  # текст вместо кнопки
    assert await state_of() == LeadForm.project_type.state
    await press(LeadCb(action="type", value="bot"))
    assert await state_of() == LeadForm.description.state

    await press(LeadCb(action="back"))  # шаг назад
    assert await state_of() == LeadForm.project_type.state
    await press(LeadCb(action="type", value="bot"))

    await send_text("Нужен бот для записи клиентов в салон")
    assert await state_of() == LeadForm.budget.state
    assert "Шаг 4/5" in session.sent_texts(100)[-1]  # номер считается из STEPS

    await send_text("тысяч сто")  # текст вместо кнопки — остаёмся на шаге
    assert await state_of() == LeadForm.budget.state
    await press(LeadCb(action="budget", value="hack"))  # поддельный ключ не принимаем
    assert await state_of() == LeadForm.budget.state
    await press(LeadCb(action="budget", value="30_80"))
    assert await state_of() == LeadForm.contact.state
    await send_text("8 (900) 123-45-67")
    assert await state_of() == LeadForm.confirm.state
    assert "+79001234567" in session.sent_texts(100)[-1]

    await press(LeadCb(action="send"))
    assert await state_of() is None

    leads = await db.get_last_leads()
    assert len(leads) == 1 and leads[0]["contact"] == "+79001234567"
    assert leads[0]["budget"] == "30_80"
    admin_msgs = session.sent_texts(ADMIN_ID)
    assert len(admin_msgs) == 1
    assert "Новая заявка #1" in admin_msgs[0] and "Никита" in admin_msgs[0]
    assert "30–80 тыс. ₽" in admin_msgs[0]
    assert "Спасибо" in session.sent_texts(100)[-1]
    assert session.crm.sent == [
        {
            "telegramUserId": "100",
            "username": "nikita_dev",
            "name": "Никита",
            "service": "BOT",
            "description": "Нужен бот для записи клиентов в салон",
            "contact": "+79001234567",
            "budget": "30–80 тыс. ₽",
        }
    ]

    await press(LeadCb(action="send"))  # повторное нажатие — дубля нет
    assert len(await db.get_last_leads()) == 1
    assert len(session.crm.sent) == 1
    assert not [r for r in caplog.records if r.levelno >= logging.ERROR]


async def test_cancel_and_start_inside_form(env, db):
    session, send_text, press, state_of = env
    await press(MenuCb(action="lead"))
    await send_text("/start")  # команда не должна стать «именем»
    assert await state_of() is None
    await press(MenuCb(action="lead"))
    await send_text("Никита")
    await press(LeadCb(action="cancel"))
    assert await state_of() is None
    assert await db.get_last_leads() == []


async def test_admin_commands_only_for_admin(env, db):
    session, send_text, press, state_of = env
    await send_text("/stats")
    assert "Статистика" not in session.sent_texts(100)[-1]  # обычный пользователь

    admin = {"id": ADMIN_ID, "is_bot": False, "first_name": "Admin"}
    await send_text("/stats", user=admin)
    assert "Статистика" in session.sent_texts(ADMIN_ID)[-1]
    await send_text("/leads", user=admin)
    assert "Заявок пока нет" in session.sent_texts(ADMIN_ID)[-1]


async def test_unknown_message_gets_menu_button(env):
    session, send_text, press, state_of = env
    await send_text("привет как дела")
    last = [r for r in session.requests if isinstance(r, SendMessage)][-1]
    assert "не понимаю" in last.text
    assert last.reply_markup.inline_keyboard[0][0].callback_data == MenuCb(action="home").pack()


async def test_free_text_goes_to_ai_assistant_when_enabled(env):
    from tests.test_assistant import FakeClient
    from utils.assistant import AiAssistant

    session, send_text, press, state_of = env
    client = FakeClient()
    session.dp["assistant"] = AiAssistant(client=client)

    await send_text("/start")
    assert any("ИИ-помощник" in (t or "") for t in session.sent_texts(100))

    await send_text("Сколько стоит лендинг?")
    last = [r for r in session.requests if isinstance(r, SendMessage)][-1]
    assert last.text == "Лендинг стоит 25–45 тыс. ₽."
    assert last.parse_mode is None  # ответ модели не парсится как HTML
    assert last.reply_markup.inline_keyboard[0][0].callback_data == MenuCb(action="lead").pack()

    await press(MenuCb(action="lead"))
    await send_text("Никита")  # внутри формы заявки текст — это ответ на шаг, а не вопрос
    assert await state_of() == LeadForm.project_type.state
    assert len(client.calls) == 1


async def test_broadcast_survives_blocked_user(env, db):
    session, *_ = env
    for uid in (1, 2, 3):
        await db.add_user(uid, None, "U")
    session.blocked_chats = {2}
    bot = Bot("42:TEST", session=session)

    result = await broadcast(bot, db, from_chat_id=ADMIN_ID, message_id=5, delay=0)

    assert result == {"sent": 2, "blocked": 1, "failed": 0}
    assert sorted(await db.get_active_user_ids()) == [1, 3]


async def test_start_sends_photo(env):
    session, send_text, press, state_of = env
    await send_text("/start")
    photos = [r for r in session.requests if isinstance(r, SendPhoto)]
    assert photos and "WEB IN ACTION" in photos[-1].caption


async def test_portfolio_cards_with_photos(env, caplog):
    from content import PORTFOLIO
    from keyboards.callbacks import CaseCb

    session, send_text, press, state_of = env
    caplog.set_level(logging.WARNING)
    await press(MenuCb(action="portfolio"))  # из текстового меню — новое фото
    first = [r for r in session.requests if isinstance(r, SendPhoto)][-1]
    assert PORTFOLIO[0]["title"] in first.caption
    await press(CaseCb(index=len(PORTFOLIO)))  # индекс по кругу → снова первый кейс
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


async def test_gallery_button_sends_extra_photos(env, caplog):
    from content import PORTFOLIO
    from keyboards.callbacks import GalleryCb

    session, send_text, press, state_of = env
    caplog.set_level(logging.WARNING)
    index = next(i for i, c in enumerate(PORTFOLIO) if c.get("gallery"))
    before = len([r for r in session.requests if isinstance(r, SendPhoto)])
    await press(GalleryCb(index=index))
    after = len([r for r in session.requests if isinstance(r, SendPhoto)])
    assert after - before == len(PORTFOLIO[index]["gallery"])
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


async def test_calculator_webapp_data_creates_lead(env, db):
    """Mini App прислала расчёт → заявка в базе, админ получил уведомление с оценкой."""
    import json as _json

    session, send_text, press, state_of = env
    data = _json.dumps({"v": 1, "type": "bot", "options": ["payments"], "urgency": "normal",
                        "name": "Никита", "contact": "@nikita_dev", "comment": "срочно",
                        "price_min": 1}, ensure_ascii=False)
    upd = {"update_id": 777, "message": {
        "message_id": 777, "date": 1, "chat": {"id": 100, "type": "private"}, "from": USER,
        "web_app_data": {"data": data, "button_text": "🧮 Рассчитать стоимость"}}}
    dp, bot = env_dp_bot(session)
    await dp.feed_update(bot, Update.model_validate(upd, context={"bot": bot}))

    leads = await db.get_last_leads()
    assert len(leads) == 1 and leads[0]["project_type"] == "bot"
    assert "25 000 ₽" in leads[0]["description"]  # цену посчитал бот, а не клиент
    assert any("Новая заявка #1" in t for t in session.sent_texts(ADMIN_ID))
    [crm_lead] = session.crm.sent
    assert crm_lead["service"] == "BOT" and crm_lead["contact"] == "@nikita_dev"
    assert "budget" not in crm_lead  # в калькуляторе бюджета нет, есть расчёт в описании
    assert "Расчёт у нас" in session.sent_texts(100)[-1]


async def test_services_cover_only_with_webapp_url(env):
    """Без WEBAPP_URL раздел «Услуги» — обычный текст, обложка-превью не подставляется."""
    from aiogram.methods import EditMessageText

    session, send_text, press, state_of = env
    await press(MenuCb(action="services"))
    edits = [r for r in session.requests if isinstance(r, EditMessageText)]
    assert edits and "Сайты и лендинги" in edits[-1].text
    from aiogram.types import LinkPreviewOptions

    assert not isinstance(edits[-1].link_preview_options, LinkPreviewOptions)


def test_image_preview_shows_large_picture_above_text():
    from utils.messaging import image_preview

    p = image_preview("https://example.netlify.app/services.jpg")
    assert p.url.endswith("/services.jpg")
    assert p.prefer_large_media and p.show_above_text
