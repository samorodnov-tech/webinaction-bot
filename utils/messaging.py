"""Мелкие помощники для отправки сообщений."""
from __future__ import annotations

from contextlib import suppress
from typing import Optional

from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, LinkPreviewOptions


def image_preview(url: str) -> LinkPreviewOptions:
    """Большая картинка по ссылке над текстом сообщения.

    Так у текстового сообщения появляется обложка, а лимит текста остаётся 4096
    символов (у подписи к фото — всего 1024), и сообщение по-прежнему можно редактировать.
    """
    return LinkPreviewOptions(url=url, prefer_large_media=True, show_above_text=True)


async def edit_or_send(
    callback: CallbackQuery,
    text: str,
    markup: Optional[InlineKeyboardMarkup] = None,
    preview: Optional[LinkPreviewOptions] = None,
) -> None:
    """Меняет текст сообщения с кнопками, а если не получается — отправляет новое.

    Редактирование держит чат чистым: меню «перелистывается» на месте.
    preview — обложка-картинка над текстом (см. image_preview); без неё превью ссылок выключено.
    """
    options = {"reply_markup": markup}
    if preview is not None:
        options["link_preview_options"] = preview
    if callback.message.photo:
        # У фото нет текста для редактирования: убираем карточку и шлём новое сообщение
        with suppress(TelegramBadRequest):
            await callback.message.delete()
        await callback.message.answer(text, **options)
        return
    try:
        await callback.message.edit_text(text, **options)
    except TelegramBadRequest as e:
        if "message is not modified" in str(e):
            return  # нажали ту же кнопку ещё раз — ничего не делаем
        await callback.message.answer(text, **options)


async def remove_keyboard(callback: CallbackQuery) -> None:
    """Убирает кнопки у сообщения, чтобы по ним нельзя было нажать повторно."""
    with suppress(TelegramBadRequest):
        await callback.message.edit_reply_markup(reply_markup=None)
