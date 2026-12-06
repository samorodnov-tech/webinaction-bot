"""Собственные фильтры aiogram."""
from __future__ import annotations

from typing import Union

from aiogram.filters import Filter
from aiogram.types import CallbackQuery, Message

from config import Config


class IsAdmin(Filter):
    """Пропускает только администратора. config приходит из Dispatcher (см. bot.py)."""

    async def __call__(self, event: Union[Message, CallbackQuery], config: Config) -> bool:
        user = event.from_user
        return user is not None and user.id == config.admin_id
