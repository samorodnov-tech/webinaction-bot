"""Приём расчёта из Mini App «Калькулятор».

Когда пользователь жмёт «Отправить расчёт», Telegram.WebApp.sendData() присылает боту
обычное сообщение, у которого заполнено поле web_app_data. Ловим его фильтром F.web_app_data.
"""
from __future__ import annotations

import logging
from html import escape

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.context import FSMContext
from aiogram.types import Message

import texts
from config import Config
from database import Database
from keyboards import inline as kb
from utils.calculator import describe, estimate, format_rub, load_pricing, parse_request
from utils.crm import CrmClient, build_lead_payload
from utils.formatting import admin_lead_message
from utils.validators import ValidationError

logger = logging.getLogger(__name__)
router = Router(name="webapp")


@router.message(F.web_app_data)
async def on_calculator(
    message: Message,
    state: FSMContext,
    db: Database,
    bot: Bot,
    config: Config,
    crm: CrmClient,
) -> None:
    try:
        req = parse_request(message.web_app_data.data)
    except ValidationError as e:
        await message.answer(texts.CALC_INVALID.format(error=escape(str(e))))
        return

    await state.clear()  # если пользователь был посреди формы заявки — сбрасываем её
    pricing = load_pricing()
    est = estimate(req.type, req.options, req.urgency)
    description = describe(req, est)

    user = message.from_user
    lead = {
        "name": req.name,
        "project_type": pricing["types"][req.type]["lead_type"],
        "description": description,
        "contact": req.contact,
    }
    lead_id = await db.add_lead(user_id=user.id, username=user.username, **lead)
    logger.info("Заявка #%s из калькулятора от %s", lead_id, user.id)
    crm.submit(build_lead_payload(user_id=user.id, username=user.username, **lead))

    try:
        await bot.send_message(
            config.admin_id,
            "🧮 " + admin_lead_message(lead_id, lead, user.id, user.username),
        )
    except TelegramAPIError:
        logger.exception("Не удалось уведомить админа о заявке #%s", lead_id)

    await message.answer(
        texts.CALC_SENT.format(
            name=escape(req.name),
            price=f"{format_rub(est.price_min)} – {format_rub(est.price_max)}",
            weeks=f"{est.weeks_min}–{est.weeks_max}",
        ),
        reply_markup=kb.main_menu(),
    )
