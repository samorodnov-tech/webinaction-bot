"""Сборщики inline-клавиатур."""
from __future__ import annotations

from typing import Optional

from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

import texts
from content import BUDGETS, FAQ, PORTFOLIO, PROJECT_TYPES
from keyboards.callbacks import BroadcastCb, CaseCb, FaqCb, GalleryCb, LeadCb, MenuCb


def main_menu() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=texts.BTN_SERVICES, callback_data=MenuCb(action="services"))
    b.button(text=texts.BTN_PORTFOLIO, callback_data=MenuCb(action="portfolio"))
    b.button(text=texts.BTN_LEAD, callback_data=MenuCb(action="lead"))
    b.button(text=texts.BTN_FAQ, callback_data=MenuCb(action="faq"))
    b.button(text=texts.BTN_CONTACTS, callback_data=MenuCb(action="contacts"))
    b.adjust(2, 1, 2)
    return b.as_markup()


def menu_only() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=texts.BTN_MENU, callback_data=MenuCb(action="home"))
    return b.as_markup()


def lead_and_menu() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=texts.BTN_LEAD, callback_data=MenuCb(action="lead"))
    b.button(text=texts.BTN_MENU, callback_data=MenuCb(action="home"))
    b.adjust(1)
    return b.as_markup()


def portfolio_kb(index: int) -> InlineKeyboardMarkup:
    total = len(PORTFOLIO)
    b = InlineKeyboardBuilder()
    # Листаем по кругу: после последнего кейса — снова первый
    b.button(text="◀️", callback_data=CaseCb(index=(index - 1) % total))
    b.button(text=f"{index + 1}/{total}", callback_data=MenuCb(action="noop"))
    b.button(text="▶️", callback_data=CaseCb(index=(index + 1) % total))
    sizes = [3]
    if PORTFOLIO[index].get("gallery"):
        label = PORTFOLIO[index].get("gallery_label") or texts.BTN_GALLERY
        b.button(text=label, callback_data=GalleryCb(index=index))
        sizes.append(1)
    url = PORTFOLIO[index].get("url")
    if url:
        b.button(text=texts.BTN_OPEN_PROJECT, url=url)
        sizes.append(1)
    b.button(text=texts.BTN_WANT_SAME, callback_data=MenuCb(action="lead"))
    b.button(text=texts.BTN_MENU, callback_data=MenuCb(action="home"))
    sizes += [1, 1]
    b.adjust(*sizes)
    return b.as_markup()


def faq_kb(open_index: Optional[int] = None) -> InlineKeyboardMarkup:
    """Аккордеон: у раскрытого вопроса стрелка ▾ и нажатие его сворачивает."""
    b = InlineKeyboardBuilder()
    for i, item in enumerate(FAQ):
        if i == open_index:
            b.button(text=f"▾ {item['question']}", callback_data=FaqCb(index=-1))
        else:
            b.button(text=f"▸ {item['question']}", callback_data=FaqCb(index=i))
    b.button(text=texts.BTN_MENU, callback_data=MenuCb(action="home"))
    b.adjust(1)
    return b.as_markup()


# ── Форма заявки ────────────────────────────────────────────────────────
def _add_nav(b: InlineKeyboardBuilder, back: bool) -> None:
    if back:
        b.button(text=texts.BTN_BACK, callback_data=LeadCb(action="back"))
    b.button(text=texts.BTN_CANCEL, callback_data=LeadCb(action="cancel"))


def lead_nav(back: bool = True) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    _add_nav(b, back)
    b.adjust(2)
    return b.as_markup()


def project_types_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for key, label in PROJECT_TYPES.items():
        b.button(text=label, callback_data=LeadCb(action="type", value=key))
    _add_nav(b, back=True)
    b.adjust(*([2] * ((len(PROJECT_TYPES) + 1) // 2)), 2)
    return b.as_markup()


def budget_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    for key, label in BUDGETS.items():
        b.button(text=label, callback_data=LeadCb(action="budget", value=key))
    _add_nav(b, back=True)
    b.adjust(2, 2, 1, 2)
    return b.as_markup()


def contact_kb(username: Optional[str]) -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    if username:
        b.button(
            text=texts.BTN_USE_USERNAME.format(username=username),
            callback_data=LeadCb(action="use_username"),
        )
    _add_nav(b, back=True)
    b.adjust(*([1] if username else []), 2)
    return b.as_markup()


def confirm_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=texts.BTN_SEND, callback_data=LeadCb(action="send"))
    _add_nav(b, back=True)
    b.adjust(1, 2)
    return b.as_markup()


# ── Админка ─────────────────────────────────────────────────────────────
def broadcast_confirm_kb() -> InlineKeyboardMarkup:
    b = InlineKeyboardBuilder()
    b.button(text=texts.BTN_BROADCAST_SEND, callback_data=BroadcastCb(action="send"))
    b.button(text=texts.BTN_CANCEL, callback_data=BroadcastCb(action="cancel"))
    b.adjust(2)
    return b.as_markup()
