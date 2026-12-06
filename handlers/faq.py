"""FAQ в виде аккордеона: нажали вопрос — ответ раскрылся в том же сообщении."""
from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery

from content import FAQ
from keyboards import inline as kb
from keyboards.callbacks import FaqCb, MenuCb
from utils.formatting import faq_text
from utils.messaging import edit_or_send

router = Router(name="faq")


@router.callback_query(MenuCb.filter(F.action == "faq"))
async def show_faq(callback: CallbackQuery) -> None:
    await callback.answer()
    await edit_or_send(callback, faq_text(None, FAQ), kb.faq_kb(None))


@router.callback_query(FaqCb.filter())
async def toggle_question(callback: CallbackQuery, callback_data: FaqCb) -> None:
    await callback.answer()
    # index = -1 или устаревший номер → все вопросы свёрнуты
    open_index = callback_data.index if 0 <= callback_data.index < len(FAQ) else None
    await edit_or_send(callback, faq_text(open_index, FAQ), kb.faq_kb(open_index))
