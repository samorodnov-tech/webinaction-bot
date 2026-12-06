"""Типизированные callback_data для inline-кнопок.

CallbackData сама упаковывает поля в строку вида "lead:type:bot" и распаковывает обратно,
а в хендлерах можно фильтровать так: LeadCb.filter(F.action == "back").
"""
from aiogram.filters.callback_data import CallbackData


class MenuCb(CallbackData, prefix="m"):
    # home | services | portfolio | lead | faq | contacts | noop
    action: str


class CaseCb(CallbackData, prefix="case"):
    index: int


class GalleryCb(CallbackData, prefix="gal"):
    index: int  # номер кейса в PORTFOLIO


class FaqCb(CallbackData, prefix="faq"):
    index: int  # -1 — свернуть все ответы


class LeadCb(CallbackData, prefix="lead"):
    # type | budget | back | cancel | use_username | send
    action: str
    value: str = ""


class BroadcastCb(CallbackData, prefix="bc"):
    action: str  # send | cancel
