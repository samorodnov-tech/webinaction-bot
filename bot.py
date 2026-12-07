"""Точка входа: python bot.py"""
from __future__ import annotations

import asyncio
import logging
import sys
from logging.handlers import RotatingFileHandler
from typing import Optional

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError, TelegramUnauthorizedError
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand, BotCommandScopeChat, BotCommandScopeDefault

from config import BASE_DIR, Config, ConfigError, load_config
from database import Database
from handlers import get_routers
from utils.assistant import AiAssistant
from utils.crm import CrmClient

logger = logging.getLogger(__name__)


def setup_logging() -> None:
    log_dir = BASE_DIR / "logs"
    log_dir.mkdir(exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s")
    file_handler = RotatingFileHandler(
        log_dir / "bot.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(fmt)
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    logging.basicConfig(level=logging.INFO, handlers=[file_handler, console])


def create_dispatcher(
    db: Database,
    config: Config,
    crm: Optional[CrmClient] = None,
    assistant: Optional[AiAssistant] = None,
) -> Dispatcher:
    # db, config, crm и assistant aiogram подставит в любой хендлер с такими аргументами
    crm = crm or CrmClient(config.crm_url, config.crm_api_key)
    assistant = assistant or AiAssistant(
        config.anthropic_api_key, daily_limit=config.ai_daily_limit
    )
    dp = Dispatcher(storage=MemoryStorage(), db=db, config=config, crm=crm, assistant=assistant)
    dp.include_routers(*get_routers())
    return dp


def create_bot(config: Config) -> Bot:
    return Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML, link_preview_is_disabled=True),
    )


async def set_commands(bot: Bot, config: Config) -> None:
    user_commands = [
        BotCommand(command="start", description="Запустить бота"),
        BotCommand(command="menu", description="Главное меню"),
        BotCommand(command="cancel", description="Отменить текущее действие"),
    ]
    await bot.set_my_commands(user_commands, scope=BotCommandScopeDefault())
    admin_commands = user_commands + [
        BotCommand(command="stats", description="Статистика"),
        BotCommand(command="leads", description="Последние 10 заявок"),
        BotCommand(command="broadcast", description="Рассылка"),
    ]
    try:
        await bot.set_my_commands(
            admin_commands, scope=BotCommandScopeChat(chat_id=config.admin_id)
        )
    except TelegramAPIError:
        # Админ ещё ни разу не писал боту — Telegram не знает этот чат. Не критично.
        logger.warning("Не удалось задать меню команд админа: напишите боту /start")


async def main() -> None:
    setup_logging()
    try:
        config = load_config()
    except ConfigError as e:
        logger.error(e)
        sys.exit(1)

    db = Database(config.db_path)
    await db.init()

    bot = create_bot(config)
    crm = CrmClient(config.crm_url, config.crm_api_key)
    assistant = AiAssistant(config.anthropic_api_key, daily_limit=config.ai_daily_limit)
    dp = create_dispatcher(db, config, crm, assistant)
    try:
        me = await bot.get_me()  # заодно проверяем, что токен рабочий
        await set_commands(bot, config)
        logger.info("Бот @%s запущен", me.username)
        if crm.enabled:
            logger.info("Заявки дублируются в CRM: %s", crm.base_url)
        if assistant.enabled:
            logger.info("ИИ-помощник включён")
        await dp.start_polling(bot)
    except TelegramUnauthorizedError:
        logger.error(
            "Telegram не принял BOT_TOKEN: токен неверный или отозван. "
            "Возьмите актуальный токен в @BotFather и впишите его в .env."
        )
        sys.exit(1)
    finally:
        await crm.close()
        await assistant.close()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Бот остановлен")
