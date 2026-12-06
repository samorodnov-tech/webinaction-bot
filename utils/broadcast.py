"""Рассылка, устойчивая к ошибкам: один «плохой» пользователь не останавливает остальных."""
from __future__ import annotations

import asyncio
import logging
from typing import Dict

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramForbiddenError, TelegramRetryAfter

from database import Database

logger = logging.getLogger(__name__)

# Telegram разрешает ~30 сообщений в секунду; 0.05 с между отправками — с запасом.
DEFAULT_DELAY = 0.05


async def broadcast(
    bot: Bot, db: Database, from_chat_id: int, message_id: int, delay: float = DEFAULT_DELAY
) -> Dict[str, int]:
    """Копирует сообщение админа всем активным пользователям. Возвращает счётчики."""
    result = {"sent": 0, "blocked": 0, "failed": 0}

    for user_id in await db.get_active_user_ids():
        for attempt in range(2):  # вторая попытка — только после RetryAfter
            try:
                await bot.copy_message(
                    chat_id=user_id, from_chat_id=from_chat_id, message_id=message_id
                )
                result["sent"] += 1
            except TelegramRetryAfter as e:
                # Telegram просит подождать: ждём и пробуем ещё раз
                logger.warning("RetryAfter %s с для %s", e.retry_after, user_id)
                await asyncio.sleep(e.retry_after)
                if attempt == 0:
                    continue
                result["failed"] += 1
            except TelegramForbiddenError:
                # Пользователь заблокировал бота — помечаем и больше ему не пишем
                result["blocked"] += 1
                await db.set_blocked(user_id)
            except TelegramAPIError as e:
                result["failed"] += 1
                logger.warning("Не удалось отправить рассылку %s: %s", user_id, e)
            except Exception:  # noqa: BLE001 — рассылка не должна падать целиком
                result["failed"] += 1
                logger.exception("Неожиданная ошибка рассылки для %s", user_id)
            break
        await asyncio.sleep(delay)

    logger.info("Рассылка завершена: %s", result)
    return result
