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

    return Config(
        bot_token=token, admin_id=int(admin_raw), db_path=db_path, webapp_url=webapp_url
    )
