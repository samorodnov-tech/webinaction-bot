"""Админ-команды: /stats, /leads, /broadcast. Доступны только ADMIN_ID."""
from __future__ import annotations

from aiogram import Bot, F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import texts
from database import Database
from keyboards import inline as kb
from keyboards.callbacks import BroadcastCb
from states import BroadcastForm
from utils.broadcast import broadcast
from utils.filters import IsAdmin
from utils.formatting import leads_messages, stats_message
from utils.messaging import remove_keyboard

router = Router(name="admin")
# Фильтр на весь роутер: не-админ сюда просто не попадёт и получит обычный ответ
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


@router.message(Command("stats"))
async def cmd_stats(message: Message, db: Database) -> None:
    await message.answer(stats_message(await db.get_stats()))


@router.message(Command("leads"))
async def cmd_leads(message: Message, db: Database) -> None:
    for text in leads_messages(await db.get_last_leads(10)):
        await message.answer(text)


@router.message(Command("broadcast"))
async def cmd_broadcast(message: Message, state: FSMContext) -> None:
    await state.set_state(BroadcastForm.waiting_message)
    await message.answer(texts.BROADCAST_ASK)


@router.message(BroadcastForm.waiting_message, ~F.text.startswith("/"))
async def broadcast_preview(message: Message, state: FSMContext, db: Database) -> None:
    count = len(await db.get_active_user_ids())
    if count == 0:
        await state.clear()
        await message.answer(texts.BROADCAST_NO_USERS)
        return
    # Запоминаем само сообщение: при отправке скопируем его как есть (с фото, форматированием)
    await state.update_data(from_chat_id=message.chat.id, message_id=message.message_id)
    await state.set_state(BroadcastForm.confirm)
    await message.reply(
        texts.BROADCAST_CONFIRM.format(count=count), reply_markup=kb.broadcast_confirm_kb()
    )


@router.callback_query(BroadcastForm.confirm, BroadcastCb.filter(F.action == "send"))
async def broadcast_send(
    callback: CallbackQuery, state: FSMContext, bot: Bot, db: Database
) -> None:
    data = await state.get_data()
    await state.clear()
    await callback.answer()
    await remove_keyboard(callback)
    await callback.message.answer(texts.BROADCAST_STARTED)
    result = await broadcast(bot, db, data["from_chat_id"], data["message_id"])
    await callback.message.answer(texts.BROADCAST_DONE.format(**result))


@router.callback_query(BroadcastCb.filter(F.action == "cancel"))
async def broadcast_cancel(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer()
    await remove_keyboard(callback)
    await callback.message.answer(texts.BROADCAST_CANCELLED)
