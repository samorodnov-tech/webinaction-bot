"""Форма заявки на FSM: имя → тип проекта → описание → контакт → подтверждение.

Как это устроено:
* STEPS — упорядоченный список (состояние, функция-вопрос). Это единственное место,
  где задан порядок шагов. «Далее» и «Назад» просто сдвигаются по этому списку.
* Хендлер шага срабатывает только в «своём» состоянии (фильтр LeadForm.xxx),
  проверяет ввод, кладёт значение в state (update_data) и вызывает go_next().
* Ответы копятся в хранилище FSM и читаются на шаге подтверждения.
"""
from __future__ import annotations

import logging
from contextlib import suppress
from typing import Awaitable, Callable, List, Optional, Tuple

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.filters import StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

import texts
from config import Config
from content import BUDGETS, PROJECT_TYPES
from database import Database
from keyboards import inline as kb
from keyboards.callbacks import LeadCb, MenuCb
from states import LeadForm
from utils.crm import CrmClient, build_lead_payload
from utils.formatting import admin_lead_message, lead_summary, project_type_label
from utils.messaging import remove_keyboard
from utils.validators import (
    ValidationError,
    validate_contact,
    validate_description,
    validate_name,
)

logger = logging.getLogger(__name__)
router = Router(name="lead_form")

# Обычный текст, но не команда: «/start» не должен попасть в поле «Имя»
TEXT_INPUT = F.text & ~F.text.startswith("/")


async def send_prompt(
    message: Message, state: FSMContext, text: str, markup: InlineKeyboardMarkup
) -> None:
    """Отправляет вопрос шага и убирает кнопки у предыдущего вопроса.

    Так у пользователя в чате всегда «живые» кнопки только у последнего сообщения.
    """
    data = await state.get_data()
    old_id = data.get("prompt_msg_id")
    if old_id:
        with suppress(TelegramBadRequest):
            await message.bot.edit_message_reply_markup(
                chat_id=message.chat.id, message_id=old_id, reply_markup=None
            )
    sent = await message.answer(text, reply_markup=markup)
    await state.update_data(prompt_msg_id=sent.message_id)


# ── Вопросы шагов ───────────────────────────────────────────────────────
async def step_header(state: FSMContext) -> str:
    """«Шаг 3/5.» — номер и общее число считаются из STEPS (подтверждение не считаем)."""
    current = step_index(await state.get_state()) + 1
    return texts.STEP_HEADER.format(current=current, total=len(STEPS) - 1)


async def ask_name(message: Message, state: FSMContext) -> None:
    text = await step_header(state) + texts.ASK_NAME
    await send_prompt(message, state, text, kb.lead_nav(back=False))


async def ask_project_type(message: Message, state: FSMContext) -> None:
    text = await step_header(state) + texts.ASK_PROJECT_TYPE
    await send_prompt(message, state, text, kb.project_types_kb())


async def ask_description(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    label = project_type_label(data.get("project_type"))
    text = await step_header(state) + texts.ASK_DESCRIPTION.format(project_type=label)
    await send_prompt(message, state, text, kb.lead_nav())


async def ask_budget(message: Message, state: FSMContext) -> None:
    text = await step_header(state) + texts.ASK_BUDGET
    await send_prompt(message, state, text, kb.budget_kb())


async def ask_contact(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    text = await step_header(state) + texts.ASK_CONTACT
    await send_prompt(message, state, text, kb.contact_kb(data.get("tg_username")))


async def ask_confirm(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await send_prompt(message, state, lead_summary(data), kb.confirm_kb())


AskFunc = Callable[[Message, FSMContext], Awaitable[None]]

# Порядок шагов формы. Чтобы добавить шаг — вставьте сюда пару (состояние, вопрос).
STEPS: List[Tuple[State, AskFunc]] = [
    (LeadForm.name, ask_name),
    (LeadForm.project_type, ask_project_type),
    (LeadForm.description, ask_description),
    (LeadForm.budget, ask_budget),  # ← новый шаг: достаточно вставить строку сюда
    (LeadForm.contact, ask_contact),
    (LeadForm.confirm, ask_confirm),
]
STEP_STATES = [step_state.state for step_state, _ in STEPS]


def step_index(state_name: Optional[str]) -> int:
    return STEP_STATES.index(state_name) if state_name in STEP_STATES else 0


def previous_index(state_name: Optional[str]) -> int:
    return max(step_index(state_name) - 1, 0)


def next_index(state_name: Optional[str]) -> int:
    return min(step_index(state_name) + 1, len(STEPS) - 1)


async def go_to(index: int, message: Message, state: FSMContext) -> None:
    step_state, ask = STEPS[index]
    await state.set_state(step_state)
    await ask(message, state)


async def go_next(message: Message, state: FSMContext) -> None:
    await go_to(next_index(await state.get_state()), message, state)


# ── Старт, отмена, назад ────────────────────────────────────────────────
@router.callback_query(MenuCb.filter(F.action == "lead"))
async def start_form(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    # username берём сейчас: в шагах callback.message.from_user — это уже сам бот
    await state.update_data(tg_username=callback.from_user.username)
    await callback.answer()
    await remove_keyboard(callback)
    await callback.message.answer(texts.LEAD_INTRO)
    await go_to(0, callback.message, state)


@router.callback_query(LeadCb.filter(F.action == "cancel"))
async def cancel_form(callback: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback.answer()
    await remove_keyboard(callback)
    await callback.message.answer(texts.LEAD_CANCELLED, reply_markup=kb.main_menu())


@router.callback_query(LeadCb.filter(F.action == "back"), StateFilter(LeadForm))
async def step_back(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    await go_to(previous_index(await state.get_state()), callback.message, state)


# ── Шаг: имя ──────────────────────────────────────────────────────────
@router.message(LeadForm.name, TEXT_INPUT)
async def process_name(message: Message, state: FSMContext) -> None:
    try:
        name = validate_name(message.text)
    except ValidationError as e:
        await send_prompt(message, state, str(e), kb.lead_nav(back=False))
        return
    await state.update_data(name=name)
    await go_next(message, state)


# ── Шаг: тип проекта (только кнопки) ──────────────────────────────────
@router.callback_query(LeadForm.project_type, LeadCb.filter(F.action == "type"))
async def process_project_type(
    callback: CallbackQuery, callback_data: LeadCb, state: FSMContext
) -> None:
    if callback_data.value not in PROJECT_TYPES:
        await callback.answer(texts.ERR_USE_BUTTONS, show_alert=True)
        return
    await callback.answer()
    await state.update_data(project_type=callback_data.value)
    await go_next(callback.message, state)


@router.message(LeadForm.project_type)
async def project_type_not_button(message: Message, state: FSMContext) -> None:
    await send_prompt(message, state, texts.ERR_USE_BUTTONS, kb.project_types_kb())


# ── Шаг: описание ─────────────────────────────────────────────────────
@router.message(LeadForm.description, TEXT_INPUT)
async def process_description(message: Message, state: FSMContext) -> None:
    try:
        description = validate_description(message.text)
    except ValidationError as e:
        await send_prompt(message, state, str(e), kb.lead_nav())
        return
    await state.update_data(description=description)
    await go_next(message, state)


# ── Шаг: бюджет (только кнопки) ─────────────────────────────────────────
@router.callback_query(LeadForm.budget, LeadCb.filter(F.action == "budget"))
async def process_budget(callback: CallbackQuery, callback_data: LeadCb, state: FSMContext) -> None:
    # Проверяем ключ: callback_data можно подделать, доверять ей вслепую нельзя
    if callback_data.value not in BUDGETS:
        await callback.answer(texts.ERR_USE_BUTTONS, show_alert=True)
        return
    await callback.answer()
    await state.update_data(budget=callback_data.value)
    await go_next(callback.message, state)


@router.message(LeadForm.budget)
async def budget_not_button(message: Message, state: FSMContext) -> None:
    await send_prompt(message, state, texts.ERR_USE_BUTTONS, kb.budget_kb())


# ── Шаг: контакт ──────────────────────────────────────────────────────
@router.message(LeadForm.contact, TEXT_INPUT)
async def process_contact(message: Message, state: FSMContext) -> None:
    try:
        contact = validate_contact(message.text)
    except ValidationError as e:
        data = await state.get_data()
        await send_prompt(message, state, str(e), kb.contact_kb(data.get("tg_username")))
        return
    await state.update_data(contact=contact)
    await go_next(message, state)


@router.callback_query(LeadForm.contact, LeadCb.filter(F.action == "use_username"))
async def use_username(callback: CallbackQuery, state: FSMContext) -> None:
    await callback.answer()
    username = (await state.get_data()).get("tg_username") or callback.from_user.username
    if not username:
        return
    await state.update_data(contact=f"@{username}")
    await go_next(callback.message, state)


# ── Подтверждение и отправка ─────────────────────────────────────
@router.callback_query(LeadForm.confirm, LeadCb.filter(F.action == "send"))
async def send_lead(
    callback: CallbackQuery,
    state: FSMContext,
    db: Database,
    bot: Bot,
    config: Config,
    crm: CrmClient,
) -> None:
    data = await state.get_data()
    # Сбрасываем состояние сразу: повторное нажатие «Отправить» не создаст дубль
    await state.clear()
    await callback.answer()
    await remove_keyboard(callback)

    user = callback.from_user
    lead_id = await db.add_lead(
        user_id=user.id,
        username=user.username,
        name=data["name"],
        project_type=data["project_type"],
        description=data["description"],
        budget=data.get("budget", ""),
        contact=data["contact"],
    )
    logger.info("Новая заявка #%s от %s", lead_id, user.id)
    crm.submit(
        build_lead_payload(
            user_id=user.id,
            username=user.username,
            name=data["name"],
            project_type=data["project_type"],
            description=data["description"],
            contact=data["contact"],
            budget=data.get("budget"),
        )
    )

    try:
        await bot.send_message(
            config.admin_id, admin_lead_message(lead_id, data, user.id, user.username)
        )
    except TelegramAPIError:
        # Заявка уже в базе, клиенту всё равно отвечаем успехом; админ увидит её в /leads
        logger.exception("Не удалось уведомить админа о заявке #%s", lead_id)

    await callback.message.answer(
        texts.LEAD_SENT.format(name=data["name"]), reply_markup=kb.main_menu()
    )


@router.message(LeadForm.confirm)
async def confirm_not_button(message: Message, state: FSMContext) -> None:
    await send_prompt(message, state, texts.ERR_CONFIRM_BUTTONS, kb.confirm_kb())


# ── Не текст (стикер, фото…) на текстовых шагах ─────────────────────────
@router.message(StateFilter(LeadForm.name, LeadForm.description, LeadForm.contact))
async def wrong_content(message: Message, state: FSMContext) -> None:
    back = await state.get_state() != LeadForm.name.state
    await send_prompt(message, state, texts.ERR_TEXT_ONLY, kb.lead_nav(back=back))
