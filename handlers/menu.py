"""/start, главное меню, «Услуги», «Связаться» и общие команды."""
from __future__ import annotations

from html import escape

from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

import texts
from config import Config
from content import WELCOME_PHOTO
from database import Database
from keyboards import inline as kb
from keyboards.callbacks import MenuCb
from keyboards.reply import calculator_kb
from utils.assistant import AiAssistant
from utils.formatting import contacts_text, services_text
from utils.media import get_photo, remember
from utils.messaging import edit_or_send, image_preview

router = Router(name="menu")


@router.message(CommandStart())
async def cmd_start(
    message: Message, state: FSMContext, db: Database, config: Config, assistant: AiAssistant
) -> None:
    await state.clear()
    assistant.forget(message.from_user.id)
    user = message.from_user
    await db.add_user(user.id, user.username, user.first_name)
    text = texts.WELCOME.format(name=escape(user.first_name or "друг"))
    # Нижняя клавиатура с кнопкой калькулятора (если WEBAPP_URL задан).
    # У сообщения может быть только одна клавиатура, поэтому reply-кнопку вешаем на
    # приветствие, а inline-меню — на следующее сообщение.
    calc_kb = calculator_kb(config.webapp_url)
    if calc_kb:
        text += "\n\n" + texts.CALC_HINT
    if assistant.enabled:
        text += "\n\n" + texts.ASSISTANT_HINT
    photo = get_photo(WELCOME_PHOTO)
    if photo is None:
        await message.answer(text, reply_markup=calc_kb)
    else:
        sent = await message.answer_photo(photo, caption=text, reply_markup=calc_kb)
        remember(WELCOME_PHOTO, sent)
    await message.answer(texts.START_PROMPT, reply_markup=kb.main_menu())


@router.message(Command("menu"))
async def cmd_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(texts.MAIN_MENU, reply_markup=kb.main_menu())


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext) -> None:
    """Общая отмена: сбрасывает любую форму (заявку или рассылку)."""
    had_state = await state.get_state() is not None
    await state.clear()
    await message.answer(
        texts.CANCELLED if had_state else texts.NOTHING_TO_CANCEL, reply_markup=kb.main_menu()
    )


@router.callback_query(MenuCb.filter(F.action == "home"))
async def show_home(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer()
    await edit_or_send(callback, texts.MAIN_MENU, kb.main_menu())


@router.callback_query(MenuCb.filter(F.action == "services"))
async def show_services(callback: CallbackQuery, config: Config) -> None:
    await callback.answer()
    # Обложка «Услуги и цены» лежит рядом с Mini App (webapp/services.jpg).
    # Её исходник и инструкция — scripts/services_card/. Без WEBAPP_URL — просто текст.
    preview = None
    if config.webapp_url:
        preview = image_preview(config.webapp_url.rstrip("/") + "/services.jpg")
    await edit_or_send(callback, services_text(), kb.lead_and_menu(), preview)


@router.callback_query(MenuCb.filter(F.action == "contacts"))
async def show_contacts(callback: CallbackQuery) -> None:
    await callback.answer()
    await edit_or_send(callback, contacts_text(), kb.lead_and_menu())


@router.callback_query(MenuCb.filter(F.action == "noop"))
async def noop(callback: CallbackQuery) -> None:
    # Кнопка-счётчик «2/3» в портфолио: просто гасим «часики» на кнопке
    await callback.answer()
