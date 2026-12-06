"""Фото для бота: локальный файл загружается в Telegram один раз, дальше шлём file_id."""
from __future__ import annotations

import logging
from typing import Dict, Optional, Union

from aiogram.types import FSInputFile, Message

from config import BASE_DIR

logger = logging.getLogger(__name__)

# path → file_id. После первой отправки Telegram хранит файл у себя,
# и повторно гонять байты по сети не нужно. Кэш живёт до перезапуска.
_file_ids: Dict[str, str] = {}


def get_photo(path: Optional[str]) -> Optional[Union[str, FSInputFile]]:
    """file_id из кэша, иначе файл с диска. None — если фото не задано или файла нет."""
    if not path:
        return None
    if path in _file_ids:
        return _file_ids[path]
    file = BASE_DIR / path
    if not file.is_file():
        logger.warning("Фото не найдено: %s", file)
        return None
    return FSInputFile(file)


def remember(path: Optional[str], message: object) -> None:
    """Запоминает file_id из отправленного сообщения с фото."""
    if path and isinstance(message, Message) and message.photo:
        _file_ids[path] = message.photo[-1].file_id
