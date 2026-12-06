"""Сборка текстов сообщений из данных. Пользовательский ввод всегда экранируем (HTML)."""
from __future__ import annotations

from datetime import datetime
from html import escape
from typing import Any, Dict, List, Mapping, Optional

import texts
from content import BUDGETS, CONTACTS, OLD_BUDGETS, PORTFOLIO, PROJECT_TYPES, SERVICES

TELEGRAM_LIMIT = 4000  # реальный лимит 4096, оставляем запас


def services_text() -> str:
    blocks = [texts.SERVICES_TITLE]
    for s in SERVICES:
        block = f"{s['emoji']} <b>{s['title']}</b>\n{s['description']}\n💰 {s['price']}"
        if s.get("term"):  # срок необязателен
            block += f"\n⏱ {s['term']}"
        blocks.append(block)
    return "\n\n".join(blocks)


def portfolio_card(index: int) -> str:
    case = PORTFOLIO[index]
    parts = [f"<b>{case['title']}</b>\n<i>{case['category']}</i>", case["description"]]
    if case.get("features"):
        parts.append("<b>Что внутри:</b>\n" + "\n".join(f"• {f}" for f in case["features"]))
    extra = []
    if case.get("result"):
        extra.append(f"📈 <b>Результат:</b> {case['result']}")
    if case.get("stack"):
        extra.append(f"🧰 <b>Стек:</b> {case['stack']}")
    if extra:
        parts.append("\n".join(extra))
    return "\n\n".join(parts)


def faq_text(open_index: Optional[int], faq: List[Dict[str, str]]) -> str:
    if open_index is None or not 0 <= open_index < len(faq):
        return texts.FAQ_TITLE
    item = faq[open_index]
    return f"{texts.FAQ_TITLE}\n\n<b>{item['question']}</b>\n{item['answer']}"


def contacts_text() -> str:
    lines = [
        f"{texts.CONTACT_LABELS.get(key, key)}: {value}"
        for key, value in CONTACTS.items()
        if value  # пустые контакты не показываем
    ]
    return "\n\n".join([texts.CONTACTS_TITLE, "\n".join(lines), texts.CONTACTS_FOOTER])


def project_type_label(key: Optional[str]) -> str:
    return PROJECT_TYPES.get(key or "", key or "—")


def budget_label(key: Optional[str]) -> str:
    key = key or ""
    return BUDGETS.get(key) or OLD_BUDGETS.get(key) or key or "—"


def lead_summary(data: Mapping[str, Any]) -> str:
    """Сводка для пользователя перед отправкой."""
    return (
        f"{texts.CONFIRM_TITLE}\n\n"
        f"👤 <b>Имя:</b> {escape(data.get('name', ''))}\n"
        f"📂 <b>Тип:</b> {project_type_label(data.get('project_type'))}\n"
        f"📝 <b>Описание:</b> {escape(data.get('description', ''))}\n"
        f"💰 <b>Бюджет:</b> {budget_label(data.get('budget'))}\n"
        f"📞 <b>Контакт:</b> {escape(data.get('contact', ''))}"
    )


def user_link(user_id: int, username: Optional[str]) -> str:
    if username:
        return f"@{escape(username)}"
    return f'<a href="tg://user?id={user_id}">профиль</a>'


def admin_lead_message(lead_id: int, data: Mapping[str, Any], user_id: int,
                       username: Optional[str]) -> str:
    """Уведомление администратору о новой заявке."""
    return (
        f"🔔 <b>Новая заявка #{lead_id}</b>\n\n"
        f"👤 <b>Имя:</b> {escape(data['name'])}\n"
        f"📂 <b>Тип:</b> {project_type_label(data['project_type'])}\n"
        f"📝 <b>Описание:</b> {escape(data['description'])}\n"
        f"💰 <b>Бюджет:</b> {budget_label(data.get('budget'))}\n"
        f"📞 <b>Контакт:</b> {escape(data['contact'])}\n\n"
        f"Telegram: {user_link(user_id, username)} (id <code>{user_id}</code>)"
    )


def stats_message(s: Mapping[str, int]) -> str:
    return (
        "<b>📊 Статистика</b>\n\n"
        "<b>Пользователи</b>\n"
        f"Сегодня: {s['users_today']}\n"
        f"За 7 дней: {s['users_week']}\n"
        f"Всего: {s['users_total']} (активных: {s['users_active']})\n\n"
        "<b>Заявки</b>\n"
        f"Сегодня: {s['leads_today']}\n"
        f"За 7 дней: {s['leads_week']}\n"
        f"Всего: {s['leads_total']}"
    )


def leads_messages(leads: List[Dict[str, Any]]) -> List[str]:
    """Список заявок, разбитый на сообщения так, чтобы не превысить лимит Telegram."""
    if not leads:
        return [texts.LEADS_EMPTY]

    entries = []
    for lead in leads:
        created = datetime.fromtimestamp(lead["created_at"]).strftime("%d.%m %H:%M")
        description = lead["description"]
        if len(description) > 200:
            description = description[:200] + "…"
        entries.append(
            f"<b>#{lead['id']}</b> · {created} · {project_type_label(lead['project_type'])}\n"
            f"👤 {escape(lead['name'])} · 💰 {budget_label(lead.get('budget'))} · "
            f"📞 {escape(lead['contact'])} · "
            f"{user_link(lead['user_id'], lead['username'])}\n"
            f"{escape(description)}"
        )

    messages, current = [], "<b>🗂 Последние заявки</b>"
    for entry in entries:
        if len(current) + len(entry) + 2 > TELEGRAM_LIMIT:
            messages.append(current)
            current = entry
        else:
            current += "\n\n" + entry
    messages.append(current)
    return messages
