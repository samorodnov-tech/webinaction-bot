"""«Примеры работ»: карточки из content.PORTFOLIO с фото и листанием."""
from __future__ import annotations

from contextlib import suppress

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InputMediaPhoto

import texts
from content import PORTFOLIO
from keyboards import inline as kb
from keyboards.callbacks import CaseCb, GalleryCb, MenuCb
from utils.formatting import portfolio_card
from utils.media import get_photo, remember
from utils.messaging import edit_or_send

router = Router(name="portfolio")


async def _show_case(callback: CallbackQuery, index: int) -> None:
    await callback.answer()
    if not PORTFOLIO:
        await edit_or_send(callback, texts.PORTFOLIO_EMPTY, kb.lead_and_menu())
        return
    index %= len(PORTFOLIO)  # защита от устаревшей кнопки после удаления кейса
    case = PORTFOLIO[index]
    caption, markup = portfolio_card(index), kb.portfolio_kb(index)
    photo = get_photo(case.get("photo"))

    if photo is None:  # у кейса нет картинки — обычная текстовая карточка
        await edit_or_send(callback, caption, markup)
        return

    message = callback.message
    if message.photo:
        # Листаем: меняем фото и подпись в том же сообщении
        try:
            result = await message.edit_media(
                InputMediaPhoto(media=photo, caption=caption), reply_markup=markup
            )
            remember(case.get("photo"), result)
            return
        except TelegramBadRequest as e:
            if "message is not modified" in str(e):
                return
    # Текстовое сообщение нельзя превратить в фото: удаляем его и шлём новое
    with suppress(TelegramBadRequest):
        await message.delete()
    sent = await message.answer_photo(photo, caption=caption, reply_markup=markup)
    remember(case.get("photo"), sent)


@router.callback_query(MenuCb.filter(F.action == "portfolio"))
async def show_portfolio(callback: CallbackQuery) -> None:
    await _show_case(callback, 0)


@router.callback_query(CaseCb.filter())
async def show_case(callback: CallbackQuery, callback_data: CaseCb) -> None:
    await _show_case(callback, callback_data.index)


@router.callback_query(GalleryCb.filter())
async def show_gallery(callback: CallbackQuery, callback_data: GalleryCb) -> None:
    """Доп. скриншоты кейса отдельными сообщениями под карточкой (карточка остаётся)."""
    await callback.answer()
    if not 0 <= callback_data.index < len(PORTFOLIO):
        return
    case = PORTFOLIO[callback_data.index]
    for path in case.get("gallery", []):
        photo = get_photo(path)
        if photo is None:
            continue
        sent = await callback.message.answer_photo(photo, caption=f"<b>{case['title']}</b>")
        remember(path, sent)
