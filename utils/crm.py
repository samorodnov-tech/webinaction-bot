"""Отправка заявок в CRM студии (POST /leads).

Заявка сначала сохраняется в SQLite бота и уходит админу в личку, а в CRM летит
в фоне: клиент получает ответ сразу, даже если CRM на бесплатном сервере
просыпается минуту. Если CRM недоступна, заявка не теряется — она уже в базе бота.
"""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, Optional, Set

import aiohttp

from content import BUDGETS, OLD_BUDGETS, PROJECT_TYPES

logger = logging.getLogger(__name__)

# Ограничения полей на стороне CRM
MAX_NAME = 100
MAX_DESCRIPTION = 2000
MAX_CONTACT = 100


def build_lead_payload(
    *,
    user_id: int,
    username: Optional[str],
    name: str,
    project_type: str,
    description: str,
    contact: str,
    budget: Optional[str] = None,
) -> Dict[str, Any]:
    """Заявка бота → формат CRM: тип проекта → ServiceType, ключ бюджета → подпись."""
    payload: Dict[str, Any] = {
        "telegramUserId": str(user_id),
        "name": name[:MAX_NAME],
        "service": project_type.upper() if project_type in PROJECT_TYPES else "OTHER",
        "description": description[:MAX_DESCRIPTION],
        "contact": contact[:MAX_CONTACT],
    }
    if username:
        payload["username"] = username
    budget_text = BUDGETS.get(budget or "") or OLD_BUDGETS.get(budget or "")
    if budget_text:
        payload["budget"] = budget_text
    return payload


class CrmClient:
    """Фоновая отправка заявок. Без адреса или ключа выключена и ничего не делает."""

    def __init__(
        self,
        base_url: str = "",
        api_key: str = "",
        *,
        timeout: float = 90,  # бесплатный сервер CRM просыпается до минуты
        retry_delay: float = 30,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.enabled = bool(self.base_url and self.api_key)
        self.timeout = timeout
        self.retry_delay = retry_delay
        # Держим ссылки на задачи: иначе сборщик мусора может прибить их на полпути
        self._tasks: Set[asyncio.Task] = set()

    def submit(self, payload: Dict[str, Any]) -> None:
        """Поставить заявку в отправку и сразу вернуться."""
        if not self.enabled:
            return
        task = asyncio.create_task(self.send(payload))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def send(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Две попытки: сеть и сон сервера — повод повторить, ошибка в данных (4xx) — нет."""
        for attempt in (1, 2):
            try:
                timeout = aiohttp.ClientTimeout(total=self.timeout)
                async with aiohttp.ClientSession(timeout=timeout) as session:
                    async with session.post(
                        f"{self.base_url}/leads",
                        json=payload,
                        headers={"X-Api-Key": self.api_key},
                    ) as response:
                        if response.status == 201:
                            result = await response.json()
                            logger.info(
                                "Заявка в CRM: клиент #%s, заказ #%s",
                                result.get("clientId"),
                                result.get("orderId"),
                            )
                            return result
                        body = (await response.text())[:300]
                        if response.status < 500:
                            logger.error("CRM отклонила заявку: %s %s", response.status, body)
                            return None
                        logger.warning("CRM ответила %s (попытка %s)", response.status, attempt)
            except (aiohttp.ClientError, asyncio.TimeoutError) as e:
                logger.warning("CRM недоступна (попытка %s): %r", attempt, e)
            if attempt == 1:
                await asyncio.sleep(self.retry_delay)
        logger.error("Заявка не дошла до CRM, она сохранена только в базе бота")
        return None

    async def close(self) -> None:
        """При остановке бота дождаться заявок, которые ещё летят в CRM."""
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
