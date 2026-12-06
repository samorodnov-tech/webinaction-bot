"""Нижняя (reply) клавиатура с кнопкой Mini App.

Почему не inline-кнопка: Telegram.WebApp.sendData() работает только у Mini App,
открытого кнопкой reply-клавиатуры. Из inline-кнопки данные в бот так не передать.
"""
from typing import Optional

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup, WebAppInfo

import texts


def calculator_kb(webapp_url: str) -> Optional[ReplyKeyboardMarkup]:
    if not webapp_url:
        return None  # адрес не задан в .env — кнопку не показываем
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=texts.BTN_CALCULATOR, web_app=WebAppInfo(url=webapp_url))]],
        resize_keyboard=True,
        is_persistent=True,
    )
