"""Калькулятор стоимости: та же формула, что в webapp/calc.js, плюс проверка данных из Mini App.

Цену, пришедшую от клиента, мы не используем: из Mini App приходят только ключи выбора,
а сумму бот пересчитывает сам. Иначе любой мог бы прислать «лендинг за 1 ₽».
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Dict, List, Optional

from config import BASE_DIR
from utils.validators import ValidationError, validate_contact, validate_name

PRICING_PATH = BASE_DIR / "webapp" / "pricing.json"
MAX_COMMENT = 500


@dataclass(frozen=True)
class Estimate:
    price_min: int
    price_max: int
    weeks_min: int
    weeks_max: int


@dataclass(frozen=True)
class CalculatorRequest:
    type: str
    options: List[str]
    urgency: str
    name: str
    contact: str
    comment: str


@lru_cache(maxsize=1)
def load_pricing() -> Dict[str, Any]:
    with open(PRICING_PATH, encoding="utf-8") as f:
        return json.load(f)


def _round_price(value: float, step: int) -> int:
    # floor(x + 0.5), как в JS. Встроенный round() в Python округляет 2.5 до 2 — не подходит
    return int(math.floor(value / step + 0.5)) * step


def _round_weeks(value: float) -> int:
    return max(1, int(math.floor(value + 0.5)))


def estimate(
    type_key: str, options: List[str], urgency: str, pricing: Optional[Dict[str, Any]] = None
) -> Estimate:
    p = pricing or load_pricing()
    t, u = p["types"][type_key], p["urgency"][urgency]
    price_min, price_max = t["price"]
    weeks_min, weeks_max = t["weeks"]
    for key in options:
        o = p["options"][key]
        price_min += o["price"][0]
        price_max += o["price"][1]
        weeks_min += o["weeks"]
        weeks_max += o["weeks"]
    return Estimate(
        price_min=_round_price(price_min * u["multiplier"], p["round_to"]),
        price_max=_round_price(price_max * u["multiplier"], p["round_to"]),
        weeks_min=_round_weeks(weeks_min * u["weeks_factor"]),
        weeks_max=_round_weeks(weeks_max * u["weeks_factor"]),
    )


def parse_request(raw: str, pricing: Optional[Dict[str, Any]] = None) -> CalculatorRequest:
    """Разбирает строку из Telegram.WebApp.sendData и проверяет каждое поле.

    Данные пришли с устройства клиента, их можно подделать — поэтому проверяем всё.
    """
    p = pricing or load_pricing()
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        raise ValidationError("Не удалось прочитать данные калькулятора.") from None
    if not isinstance(data, dict) or data.get("v") != 1:
        raise ValidationError("Устаревшая версия калькулятора. Откройте его заново.")

    type_key = data.get("type")
    if type_key not in p["types"]:
        raise ValidationError("Неизвестный тип проекта.")

    options = data.get("options", [])
    allowed = set(p["types"][type_key]["options"])
    if not isinstance(options, list) or not all(o in allowed for o in options):
        raise ValidationError("В расчёте есть недоступные дополнения.")
    options = list(dict.fromkeys(options))  # убираем дубли, сохраняя порядок

    urgency = data.get("urgency", "normal")
    if urgency not in p["urgency"]:
        raise ValidationError("Неизвестный вариант сроков.")

    comment = str(data.get("comment") or "").strip()
    if len(comment) > MAX_COMMENT:
        raise ValidationError(f"Комментарий длиннее {MAX_COMMENT} символов.")

    return CalculatorRequest(
        type=type_key,
        options=options,
        urgency=urgency,
        name=validate_name(str(data.get("name") or "")),
        contact=validate_contact(str(data.get("contact") or "")),
        comment=comment,
    )


def format_rub(value: int) -> str:
    return f"{value:,}".replace(",", " ") + " ₽"


def describe(
    req: CalculatorRequest, est: Estimate, pricing: Optional[Dict[str, Any]] = None
) -> str:
    """Текст расчёта (без HTML) — он же попадает в описание заявки."""
    p = pricing or load_pricing()
    t = p["types"][req.type]
    lines = [f"Калькулятор: {t['label']}"]
    if req.options:
        lines.append("Дополнения: " + ", ".join(p["options"][o]["label"] for o in req.options))
    lines.append(f"Сроки: {p['urgency'][req.urgency]['label']}")
    lines.append(
        f"Оценка: {format_rub(est.price_min)} – {format_rub(est.price_max)}, "
        f"{est.weeks_min}–{est.weeks_max} нед."
    )
    if req.comment:
        lines.append(f"Комментарий: {req.comment}")
    return "\n".join(lines)
