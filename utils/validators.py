"""Валидация полей формы. Чистые функции без Telegram — их легко тестировать.

Каждая функция либо возвращает очищенное значение, либо бросает ValidationError
с текстом, который можно сразу показать пользователю.
"""
from __future__ import annotations

import re

import texts


class ValidationError(ValueError):
    pass


# [^\W\d_] — «любая буква» в любом алфавите (кириллица, латиница и т.д.)
NAME_RE = re.compile(r"^[^\W\d_]+(?:[ '\-][^\W\d_]+)*$")
USERNAME_RE = re.compile(r"^@[A-Za-z][A-Za-z0-9_]{4,31}$")
TME_RE = re.compile(r"^(?:https?://)?t\.me/([A-Za-z][A-Za-z0-9_]{4,31})/?$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
PHONE_RE = re.compile(r"^\+?\d{10,15}$")


def validate_name(raw: str) -> str:
    name = " ".join(raw.split())  # убираем лишние пробелы
    if not 2 <= len(name) <= 50:
        raise ValidationError(texts.ERR_NAME_LENGTH)
    if not NAME_RE.match(name):
        raise ValidationError(texts.ERR_NAME_CHARS)
    return name


def validate_description(raw: str) -> str:
    text = raw.strip()
    if len(text) < 10:
        raise ValidationError(texts.ERR_DESCRIPTION_SHORT)
    if len(text) > 1000:
        raise ValidationError(texts.ERR_DESCRIPTION_LONG)
    return text


def validate_contact(raw: str) -> str:
    """Принимает @username, ссылку t.me/..., email или телефон. Возвращает в едином виде."""
    value = raw.strip()

    if USERNAME_RE.match(value):
        return value

    tme = TME_RE.match(value)
    if tme:
        return "@" + tme.group(1)

    if EMAIL_RE.match(value):
        return value.lower()

    phone = re.sub(r"[\s\-()]", "", value)
    if PHONE_RE.match(phone):
        digits = phone.lstrip("+")
        # Российский формат «8XXXXXXXXXX» приводим к «+7XXXXXXXXXX»
        if len(digits) == 11 and digits.startswith("8") and not phone.startswith("+"):
            digits = "7" + digits[1:]
        return "+" + digits

    raise ValidationError(texts.ERR_CONTACT)
