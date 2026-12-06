"""Последний роутер: всё, что не обработали другие, и глобальный обработчик ошибок."""
from __future__ import annotations

import logging
from contextlib import suppress

from aiogram import Router
from aiogram.exceptions import TelegramAPIError
from aiogram.types import CallbackQuery, ErrorEvent, Message

import texts
from keyboards import inline as kb

logger = logging.getLogger(__name__)
router = Router(name="fallback")


@router.message()
async def unknown_message(message: Message) -> None:
    await message.answer(texts.UNKNOWN_MESSAGE, reply_markup=kb.menu_only())


@router.callback_query()
async def unknown_callback(callback: CallbackQuery) -> None:
    # Например, кнопка из старого сообщения, а бот уже перезапущен и забыл состояние формы
    await callback.answer(texts.STALE_BUTTON, show_alert=True)


@router.errors()
async def on_error(event: ErrorEvent) -> bool:
    """Любое необработанное исключение: пишем в лог и вежливо отвечаем пользователю."""
    logger.exception("Ошибка при обработке update %s", event.update.update_id,
                     exc_info=event.exception)
    update = event.update
    with suppress(TelegramAPIError):
        if update.message:
            await update.message.answer(texts.ERROR_GENERIC)
        elif update.callback_query:
            await update.callback_query.answer(texts.ERROR_GENERIC, show_alert=True)
    return True  # ошибка обработана, бот продолжает работу
