"""Свободный текст вне формы заявки — вопрос ИИ-помощнику.

Стоит перед fallback. Если помощник выключен (нет ANTHROPIC_API_KEY),
сообщение уходит дальше, в fallback, и бот отвечает как раньше.
"""
from __future__ import annotations

from aiogram import F, Router
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.enums import ChatAction
from aiogram.filters import StateFilter
from aiogram.types import Message

from keyboards import inline as kb
from utils.assistant import AiAssistant

router = Router(name="assistant")


@router.message(StateFilter(None), F.text, ~F.text.startswith("/"))
async def ask_assistant(message: Message, assistant: AiAssistant) -> None:
    if not assistant.enabled:
        raise SkipHandler
    await message.bot.send_chat_action(message.chat.id, ChatAction.TYPING)
    answer = await assistant.ask(message.from_user.id, message.text)
    # Ответ модели — обычный текст: без parse_mode, чтобы символы < > & не ломали разметку
    await message.answer(answer, parse_mode=None, reply_markup=kb.lead_and_menu())
