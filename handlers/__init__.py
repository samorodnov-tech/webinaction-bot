"""Подключение роутеров. ПОРЯДОК ВАЖЕН: апдейт идёт по роутерам сверху вниз
и попадает в первый подходящий хендлер.

1. menu      — команды /start /menu /cancel должны работать из любого состояния
   webapp    — данные из Mini App (до admin/lead_form, иначе их перехватят состояния)
2. admin     — админ-команды (роутер сам отсекает не-админов)
3. lead_form — шаги формы заявки
4. portfolio, faq
5. assistant — свободный текст вне формы → ИИ-помощник (если он включён)
6. fallback  — всё остальное + обработчик ошибок (обязательно последним)
"""
from typing import List

from aiogram import Router

from handlers import admin, assistant, fallback, faq, lead_form, menu, portfolio, webapp


def get_routers() -> List[Router]:
    return [
        menu.router,
        webapp.router,
        admin.router,
        lead_form.router,
        portfolio.router,
        faq.router,
        assistant.router,
        fallback.router,
    ]
