"""Состояния конечных автоматов (FSM).

Каждый State — это «шаг», на котором бот ждёт от пользователя определённый ответ.
Порядок шагов формы задаётся списком STEPS в handlers/lead_form.py.
"""
from aiogram.fsm.state import State, StatesGroup


class LeadForm(StatesGroup):
    name = State()
    project_type = State()
    description = State()
    budget = State()
    contact = State()
    confirm = State()


class BroadcastForm(StatesGroup):
    waiting_message = State()
    confirm = State()
