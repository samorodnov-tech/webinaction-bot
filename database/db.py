"""Работа с SQLite через aiosqlite (асинхронно, чтобы не блокировать бота)."""
from __future__ import annotations

import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import aiosqlite

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id     INTEGER PRIMARY KEY,
    username    TEXT,
    first_name  TEXT,
    created_at  REAL    NOT NULL,
    is_blocked  INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS leads (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL,
    username      TEXT,
    name          TEXT    NOT NULL,
    project_type  TEXT    NOT NULL,
    description   TEXT    NOT NULL,
    budget        TEXT    NOT NULL DEFAULT '',
    contact       TEXT    NOT NULL,
    created_at    REAL    NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_leads_created_at ON leads(created_at);
CREATE INDEX IF NOT EXISTS idx_users_created_at ON users(created_at);
"""


def period_starts(now: datetime) -> Tuple[float, float]:
    """Начало сегодняшнего дня и начало 7-дневного окна (включая сегодня), в unix-времени.

    Время храним как unix timestamp: так сравнение периодов — простое «больше или равно».
    """
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week = today - timedelta(days=6)
    return today.timestamp(), week.timestamp()


class Database:
    def __init__(self, path: Union[str, Path]) -> None:
        self.path = str(path)

    def _connect(self) -> aiosqlite.Connection:
        # Короткое соединение на каждую операцию: для бота-визитки это просто и надёжно.
        return aiosqlite.connect(self.path)

    async def init(self) -> None:
        async with self._connect() as db:
            await db.executescript(SCHEMA)
            await self._migrate(db)
            await db.commit()

    @staticmethod
    async def _migrate(db: aiosqlite.Connection) -> None:
        """Догоняет старую базу до текущей схемы.

        CREATE TABLE IF NOT EXISTS не трогает уже существующую таблицу,
        поэтому новые колонки добавляем вручную, если их ещё нет.
        """
        cursor = await db.execute("PRAGMA table_info(leads)")
        columns = {row[1] for row in await cursor.fetchall()}
        if "budget" not in columns:
            await db.execute("ALTER TABLE leads ADD COLUMN budget TEXT NOT NULL DEFAULT ''")

    # ── Пользователи ────────────────────────────────────────────────────
    async def add_user(
        self,
        user_id: int,
        username: Optional[str],
        first_name: Optional[str],
        created_at: Optional[float] = None,
    ) -> bool:
        """Добавляет пользователя или обновляет его данные. Возвращает True, если он новый.

        Если пользователь раньше заблокировал бота и снова нажал /start, снимаем флаг.
        """
        async with self._connect() as db:
            cursor = await db.execute("SELECT 1 FROM users WHERE user_id = ?", (user_id,))
            exists = await cursor.fetchone() is not None
            if exists:
                await db.execute(
                    "UPDATE users SET username = ?, first_name = ?, is_blocked = 0 "
                    "WHERE user_id = ?",
                    (username, first_name, user_id),
                )
            else:
                await db.execute(
                    "INSERT INTO users (user_id, username, first_name, created_at) "
                    "VALUES (?, ?, ?, ?)",
                    (user_id, username, first_name, created_at or time.time()),
                )
            await db.commit()
        return not exists

    async def set_blocked(self, user_id: int, blocked: bool = True) -> None:
        async with self._connect() as db:
            await db.execute(
                "UPDATE users SET is_blocked = ? WHERE user_id = ?", (int(blocked), user_id)
            )
            await db.commit()

    async def get_active_user_ids(self) -> List[int]:
        async with self._connect() as db:
            cursor = await db.execute("SELECT user_id FROM users WHERE is_blocked = 0")
            return [row[0] for row in await cursor.fetchall()]

    # ── Заявки ──────────────────────────────────────────────────────────
    async def add_lead(
        self,
        user_id: int,
        username: Optional[str],
        name: str,
        project_type: str,
        description: str,
        contact: str,
        created_at: Optional[float] = None,
        budget: str = "",
    ) -> int:
        """Сохраняет заявку и возвращает её номер."""
        async with self._connect() as db:
            cursor = await db.execute(
                "INSERT INTO leads (user_id, username, name, project_type, description, "
                "budget, contact, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    user_id,
                    username,
                    name,
                    project_type,
                    description,
                    budget,
                    contact,
                    created_at or time.time(),
                ),
            )
            await db.commit()
            return cursor.lastrowid

    async def get_last_leads(self, limit: int = 10) -> List[Dict[str, Any]]:
        async with self._connect() as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute(
                "SELECT * FROM leads ORDER BY created_at DESC, id DESC LIMIT ?", (limit,)
            )
            return [dict(row) for row in await cursor.fetchall()]

    # ── Статистика ──────────────────────────────────────────────────────
    async def get_stats(self, now: Optional[datetime] = None) -> Dict[str, int]:
        today, week = period_starts(now or datetime.now())
        async with self._connect() as db:

            async def count(sql: str, *params: Any) -> int:
                cursor = await db.execute(sql, params)
                row = await cursor.fetchone()
                return int(row[0])

            return {
                "users_total": await count("SELECT COUNT(*) FROM users"),
                "users_active": await count("SELECT COUNT(*) FROM users WHERE is_blocked = 0"),
                "users_today": await count(
                    "SELECT COUNT(*) FROM users WHERE created_at >= ?", today
                ),
                "users_week": await count("SELECT COUNT(*) FROM users WHERE created_at >= ?", week),
                "leads_total": await count("SELECT COUNT(*) FROM leads"),
                "leads_today": await count(
                    "SELECT COUNT(*) FROM leads WHERE created_at >= ?", today
                ),
                "leads_week": await count("SELECT COUNT(*) FROM leads WHERE created_at >= ?", week),
            }
