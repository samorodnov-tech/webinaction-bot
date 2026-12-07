"""Настройки бота. Секреты (токен, ADMIN_ID) читаются только из .env, в коде их нет."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent


class ConfigError(RuntimeError):
    """Понятная ошибка, если .env не заполнен."""


@dataclass(frozen=True)
class Config:
    bot_token: str
    admin_id: int
    db_path: Path
    webapp_url: str = ""  # https-адрес Mini App; пусто — кнопки калькулятора нет
    crm_url: str = ""  # адрес API CRM студии; пусто — заявки в CRM не отправляются
    crm_api_key: str = ""  # ключ приёма заявок CRM (LEADS_API_KEY на стороне CRM)
    anthropic_api_key: str = ""  # ключ Claude API; пусто — ИИ-помощник выключен
    ai_daily_limit: int = 20  # вопросов к помощнику на пользователя в сутки


def load_config() -> Config:
    load_dotenv(BASE_DIR / ".env")

    token = os.getenv("BOT_TOKEN", "").strip()
    admin_raw = os.getenv("ADMIN_ID", "").strip()

    if not token or token == "your-token-here":
        raise ConfigError(
            "BOT_TOKEN не задан. Скопируйте .env.example в .env и впишите токен от @BotFather."
        )
    if not admin_raw.isdigit():
        raise ConfigError("ADMIN_ID должен быть числом (ваш Telegram ID, узнать у @userinfobot).")

    db_path = Path(os.getenv("DB_PATH", "bot.db"))
    if not db_path.is_absolute():
        db_path = BASE_DIR / db_path

    webapp_url = os.getenv("WEBAPP_URL", "").strip()
    if webapp_url and not webapp_url.startswith("https://"):
        raise ConfigError("WEBAPP_URL должен начинаться с https:// — Telegram не открывает http.")

    crm_url = os.getenv("CRM_URL", "").strip()
    crm_api_key = os.getenv("CRM_API_KEY", "").strip()
    if crm_url and not crm_url.startswith(("https://", "http://localhost", "http://127.0.0.1")):
        raise ConfigError("CRM_URL должен начинаться с https:// (http — только для localhost).")
    if bool(crm_url) != bool(crm_api_key):
        raise ConfigError("Для отправки заявок в CRM нужны оба значения: CRM_URL и CRM_API_KEY.")

    anthropic_api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    limit_raw = os.getenv("AI_DAILY_LIMIT", "20").strip()
    if not limit_raw.isdigit() or int(limit_raw) < 1:
        raise ConfigError("AI_DAILY_LIMIT должен быть целым числом от 1.")

    return Config(
        bot_token=token,
        admin_id=int(admin_raw),
        db_path=db_path,
        webapp_url=webapp_url,
        crm_url=crm_url,
        crm_api_key=crm_api_key,
        anthropic_api_key=anthropic_api_key,
        ai_daily_limit=int(limit_raw),
    )
